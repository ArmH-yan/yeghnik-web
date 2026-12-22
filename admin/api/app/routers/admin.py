"""Audit log, CSV export, settings and the dashboard numbers that exist so far."""

import csv
import io
import statistics
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import audit
from .. import leads as rules
from ..db import get_db, utcnow
from ..deps import current_user, require
from ..models import LEAD_OPEN, AppSetting, AuditLog, Client, Contact, Lead, User
from ..permissions import has_permission
from ..workhours import DEFAULT_WORKING_HOURS, Schedule, load_schedule, working_seconds_between

router = APIRouter(prefix="/api", tags=["admin"])


# --- Audit log ------------------------------------------------------------------------------------------------------


class AuditOut(BaseModel):
    id: int
    at: datetime
    user: str | None
    action: str
    entity: str
    entity_id: str | None
    before: dict | None
    after: dict | None
    ip: str | None


@router.get("/audit", response_model=list[AuditOut])
def audit_log(
    entity: str | None = None,
    entity_id: str | None = None,
    limit: int = Query(default=200, le=1000),
    db: Session = Depends(get_db),
    _: User = Depends(require("audit:read")),
):
    stmt = select(AuditLog).order_by(AuditLog.at.desc(), AuditLog.id.desc()).limit(limit)
    if entity:
        stmt = stmt.where(AuditLog.entity == entity)
    if entity_id:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    names = {u.id: u.name for u in db.scalars(select(User))}
    return [
        AuditOut(id=r.id, at=r.at, user=names.get(r.user_id) if r.user_id else "system", action=r.action,
                 entity=r.entity, entity_id=r.entity_id, before=r.before, after=r.after, ip=r.ip)  # fmt: skip
        for r in db.scalars(stmt)
    ]


# --- Export ---------------------------------------------------------------------------------------------------------

EXPORTS = {
    "leads": (Lead, ["id", "created_at", "name", "company", "company_type", "email", "phone", "lang", "source",
                     "services", "utm_source", "utm_medium", "utm_campaign", "budget_range", "status", "lost_reason", "owner_id",
                     "next_action", "next_action_due", "first_reply_at", "client_id", "archived_at"]),
    "clients": (Client, ["id", "created_at", "name", "legal_name", "tax_id", "country", "city", "lang", "status",
                         "tags", "notes"]),
    "contacts": (Contact, ["id", "client_id", "name", "role", "email", "phone", "is_main"]),
    "audit": (AuditLog, ["id", "at", "user_id", "action", "entity", "entity_id", "before", "after", "ip"]),
}  # fmt: skip


def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat()
    text = ", ".join(map(str, value)) if isinstance(value, list) else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text  # no formula injection in spreadsheets


@router.get("/export/{name}.csv")
def export_csv(name: str, request: Request, db: Session = Depends(get_db), user: User = Depends(require("export"))):
    if name not in EXPORTS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown export")
    model, cols = EXPORTS[name]
    stmt = select(model)
    if hasattr(model, "deleted_at"):
        stmt = stmt.where(model.deleted_at.is_(None))
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(cols)
    for row in db.scalars(stmt):
        writer.writerow([_cell(getattr(row, c)) for c in cols])
    audit.record(db, request=request, user=user, action="export", entity=name)
    db.commit()
    stamp = utcnow().strftime("%Y%m%d-%H%M")
    return StreamingResponse(
        iter(["\ufeff" + buf.getvalue()]),  # BOM so Excel opens Armenian and Russian text correctly
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="yeghnik-{name}-{stamp}.csv"'},
    )


# --- Settings -------------------------------------------------------------------------------------------------------


class WorkingHours(BaseModel):
    timezone: str
    days: list[int] = Field(min_length=1)
    start: str
    end: str

    @field_validator("days")
    @classmethod
    def _days(cls, v):
        if any(d not in range(7) for d in v):
            raise ValueError("Days are 0 (Monday) to 6 (Sunday)")
        return sorted(set(v))

    def check(self) -> None:
        try:
            s = Schedule.from_dict(self.model_dump())
        except Exception as exc:  # bad timezone or time format
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Invalid working hours: {exc}") from exc
        if s.end <= s.start:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "End must be after start")


@router.get("/settings/working-hours", response_model=WorkingHours)
def get_working_hours(db: Session = Depends(get_db), _: User = Depends(current_user)):
    row = db.get(AppSetting, "working_hours")
    return WorkingHours(**(row.value if row else DEFAULT_WORKING_HOURS))


@router.put("/settings/working-hours", response_model=WorkingHours)
def put_working_hours(body: WorkingHours, request: Request, db: Session = Depends(get_db),
                      user: User = Depends(require("settings:write"))):  # fmt: skip
    body.check()
    row = db.get(AppSetting, "working_hours")
    before = row.value if row else DEFAULT_WORKING_HOURS
    if row is None:
        row = AppSetting(key="working_hours")
        db.add(row)
    row.value = body.model_dump()
    audit.record(db, request=request, user=user, action="settings.update", entity="settings",
                 entity_id="working_hours", before=before, after=row.value)  # fmt: skip
    db.commit()
    return body


# --- Dashboard (spec 5) ---------------------------------------------------------------------------------------------


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Numbers 1–3 come from leads. MRR and overdue invoices arrive with phases 2–4."""
    if not has_permission(user.role, "leads:read"):
        return {"open_pipeline": None, "win_rate": None, "median_first_reply_h": None, "mrr_cents": None,
                "overdue": None, "attention": []}  # fmt: skip
    now = utcnow()
    schedule = load_schedule(db)
    alive = (Lead.deleted_at.is_(None), Lead.archived_at.is_(None))
    open_leads = db.scalars(select(Lead).options(selectinload(Lead.owner)).where(Lead.status.in_(LEAD_OPEN), *alive)).all()

    closed = db.scalars(
        select(Lead).where(Lead.status.in_(("won", "lost")), Lead.updated_at >= now - timedelta(days=90), *alive)
    ).all()
    won = sum(1 for x in closed if x.status == "won")

    replied = db.scalars(
        select(Lead).where(Lead.first_reply_at.is_not(None), Lead.created_at >= now - timedelta(days=30),
                           Lead.deleted_at.is_(None))  # fmt: skip
    ).all()
    reply_hours = [working_seconds_between(x.created_at, x.first_reply_at, schedule) / 3600 for x in replied]

    attention = []
    for lead in open_leads:
        f = rules.flags(lead, schedule, now)
        reasons = [r for r, on in (("No reply", f["no_reply"]), ("Next action overdue", f["overdue"])) if on]
        if reasons:
            attention.append({"kind": "lead", "id": lead.id, "title": lead.company or lead.name,
                              "reasons": reasons, "owner": lead.owner.name if lead.owner else None,
                              "due": lead.next_action_due})  # fmt: skip
    return {
        "open_pipeline": {"count": len(open_leads), "value_cents": sum(rules.lead_value_cents(x) for x in open_leads)},
        "win_rate": {"won": won, "closed": len(closed), "rate": (won / len(closed)) if closed else None},
        "median_first_reply_h": statistics.median(reply_hours) if reply_hours else None,
        "first_reply_target_h": rules.get_settings().first_reply_target_hours,
        "mrr_cents": None,
        "overdue": None,
        "attention": attention,
    }
