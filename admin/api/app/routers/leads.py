"""Leads inbox, pipeline board and lead detail (docs/ADMIN.md 4.1)."""

from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from .. import audit
from .. import leads as rules
from ..db import get_db, utcnow
from ..deps import require
from ..models import (
    ACTIVITY_TYPES,
    BUDGET_RANGES,
    COMPANY_TYPES,
    LANGS,
    LEAD_OPEN,
    LEAD_SOURCES,
    LEAD_STATUSES,
    LOST_REASONS,
    Client,
    Contact,
    Lead,
    Service,
    User,
)
from ..permissions import has_permission
from ..workhours import load_schedule

router = APIRouter(prefix="/api/leads", tags=["leads"])

Lang = Literal["en", "hy", "ru"]


class UserRef(BaseModel):
    id: int
    name: str


class ActivityOut(BaseModel):
    id: int
    type: str
    body: str
    created_at: datetime
    user: UserRef | None


class LeadOut(BaseModel):
    id: int
    name: str
    company: str | None
    company_type: str | None
    email: str | None
    phone: str | None
    lang: str
    source: str
    utm_source: str | None
    utm_medium: str | None
    utm_campaign: str | None
    page_url: str | None
    message: str | None
    package_slug: str | None
    services: list[str]
    budget_range: str
    estimated_value_cents: int | None
    value_cents: int
    status: str
    lost_reason: str | None
    owner: UserRef | None
    next_action: str | None
    next_action_due: datetime | None
    first_reply_at: datetime | None
    client_id: int | None
    archived_at: datetime | None
    deleted_at: datetime | None
    created_at: datetime
    flags: dict[str, bool]


class LeadDetailOut(LeadOut):
    activities: list[ActivityOut]


class LeadIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    company: str | None = Field(default=None, max_length=200)
    company_type: Literal[COMPANY_TYPES] | None = None  # type: ignore[valid-type]
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    lang: Lang = "en"
    source: Literal[LEAD_SOURCES] = "other"  # type: ignore[valid-type]
    message: str | None = Field(default=None, max_length=5000)
    package_slug: str | None = None
    services: list[str] = []
    budget_range: Literal[BUDGET_RANGES] = "unknown"  # type: ignore[valid-type]
    estimated_value_cents: int | None = Field(default=None, ge=0)
    owner_id: int | None = None


class LeadPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    company: str | None = None
    company_type: Literal[COMPANY_TYPES] | None = None  # type: ignore[valid-type]
    email: EmailStr | None = None
    phone: str | None = None
    lang: Lang | None = None
    source: Literal[LEAD_SOURCES] | None = None  # type: ignore[valid-type]
    message: str | None = None
    package_slug: str | None = None
    services: list[str] | None = None
    budget_range: Literal[BUDGET_RANGES] | None = None  # type: ignore[valid-type]
    estimated_value_cents: int | None = Field(default=None, ge=0)
    status: Literal[LEAD_STATUSES] | None = None  # type: ignore[valid-type]
    lost_reason: Literal[LOST_REASONS] | None = None  # type: ignore[valid-type]
    owner_id: int | None = None
    next_action: str | None = Field(default=None, max_length=300)
    next_action_due: datetime | None = None


class ActivityIn(BaseModel):
    type: Literal["note", "call", "email", "message"]
    body: str = Field(min_length=1, max_length=5000)


class ConvertIn(BaseModel):
    client_id: int | None = None  # link to an existing client instead of creating one
    force_new: bool = False  # create a new client even when duplicates were found


class ListOut(BaseModel):
    items: list[LeadOut]
    total: int


class BoardColumn(BaseModel):
    status: str
    count: int
    value_cents: int
    items: list[LeadOut]


def _out(lead: Lead, schedule, now) -> dict:
    data = {c: getattr(lead, c) for c in LeadOut.model_fields if hasattr(lead, c) and c not in ("owner", "flags")}
    data["owner"] = UserRef(id=lead.owner.id, name=lead.owner.name) if lead.owner else None
    data["value_cents"] = rules.lead_value_cents(lead)
    data["flags"] = rules.flags(lead, schedule, now)
    return data


def _detail(lead: Lead, db: Session) -> LeadDetailOut:
    data = _out(lead, load_schedule(db), utcnow())
    data["activities"] = [
        ActivityOut(
            id=a.id,
            type=a.type,
            body=a.body,
            created_at=a.created_at,
            user=UserRef(id=a.user.id, name=a.user.name) if a.user else None,
        )
        for a in lead.activities
    ]
    return LeadDetailOut(**data)


def _get(db: Session, lead_id: int, user: User) -> Lead:
    lead = db.get(Lead, lead_id)
    if lead is None or (lead.deleted_at is not None and user.role != "owner"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lead not found")
    return lead


def _check_owner_id(db: Session, owner_id: int | None) -> None:
    if owner_id is None:
        return
    u = db.get(User, owner_id)
    if u is None or not u.active or u.deleted_at is not None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown owner")


@router.get("/meta")
def meta(db: Session = Depends(get_db), _: User = Depends(require("leads:read"))):
    services = db.scalars(select(Service).order_by(Service.sort, Service.id)).all()
    return {
        "statuses": LEAD_STATUSES,
        "open_statuses": LEAD_OPEN,
        "sources": LEAD_SOURCES,
        "lost_reasons": LOST_REASONS,
        "budget_ranges": BUDGET_RANGES,
        "activity_types": [t for t in ACTIVITY_TYPES if t != "status"],
        "langs": LANGS,
        "company_types": COMPANY_TYPES,
        # Removed services stay listed (active: false) so older leads still show a readable name.
        "services": [
            {"slug": s.slug, "name": s.name.get("en") or s.slug, "active": s.is_published and s.deleted_at is None}
            for s in services
        ],
    }


@router.get("", response_model=ListOut)
def list_leads(
    status_: list[str] = Query(default=[], alias="status"),
    owner_id: int | None = None,
    source: str | None = None,
    lang: str | None = None,
    q: str | None = None,
    view: Literal["open", "all", "overdue", "no_reply", "archived", "deleted"] = "open",
    limit: int = Query(default=100, le=500),
    offset: int = 0,
    db: Session = Depends(get_db),
    user: User = Depends(require("leads:read")),
):
    stmt = select(Lead).options(selectinload(Lead.owner))
    if view == "deleted":
        if user.role != "owner":
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the Owner can see deleted leads")
        stmt = stmt.where(Lead.deleted_at.is_not(None), Lead.deleted_at > utcnow() - timedelta(days=30))
    else:
        stmt = stmt.where(Lead.deleted_at.is_(None))
        if view == "archived":
            stmt = stmt.where(Lead.archived_at.is_not(None))
        else:
            stmt = stmt.where(Lead.archived_at.is_(None))
        if view in ("open", "overdue", "no_reply"):
            stmt = stmt.where(Lead.status.in_(LEAD_OPEN))
        if view == "overdue":
            stmt = stmt.where(Lead.next_action_due < utcnow())
        if view == "no_reply":
            stmt = stmt.where(Lead.first_reply_at.is_(None))
    if status_:
        stmt = stmt.where(Lead.status.in_(status_))
    if owner_id is not None:
        stmt = stmt.where(Lead.owner_id == owner_id)
    if source:
        stmt = stmt.where(Lead.source == source)
    if lang:
        stmt = stmt.where(Lead.lang == lang)
    if q:
        stmt = stmt.where(rules.search_filter(q))

    schedule, now = load_schedule(db), utcnow()
    if view == "no_reply":  # needs working-hours arithmetic, so filter in Python
        rows = [lead for lead in db.scalars(stmt).all() if rules.flags(lead, schedule, now)["no_reply"]]
        total, page = len(rows), rows[offset : offset + limit]
    else:
        total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        stmt = stmt.order_by(Lead.next_action_due.is_(None), Lead.next_action_due, Lead.created_at.desc())
        page = db.scalars(stmt.limit(limit).offset(offset)).all()
    return ListOut(items=[LeadOut(**_out(lead, schedule, now)) for lead in page], total=total)


@router.get("/board", response_model=list[BoardColumn])
def board(
    owner_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require("leads:read")),
):
    """Pipeline columns. Closed columns only show the last 90 days."""
    since = utcnow() - timedelta(days=90)
    stmt = (
        select(Lead)
        .options(selectinload(Lead.owner))
        .where(Lead.deleted_at.is_(None), Lead.archived_at.is_(None))
        .where(or_(Lead.status.in_(LEAD_OPEN), Lead.updated_at >= since))
        .order_by(Lead.next_action_due.is_(None), Lead.next_action_due, Lead.created_at.desc())
    )
    if owner_id is not None:
        stmt = stmt.where(Lead.owner_id == owner_id)
    schedule, now = load_schedule(db), utcnow()
    columns = {s: BoardColumn(status=s, count=0, value_cents=0, items=[]) for s in LEAD_STATUSES}
    for lead in db.scalars(stmt):
        col = columns[lead.status]
        col.count += 1
        col.value_cents += rules.lead_value_cents(lead)
        col.items.append(LeadOut(**_out(lead, schedule, now)))
    return list(columns.values())


@router.post("", response_model=LeadDetailOut, status_code=201)
def create_lead(
    body: LeadIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(require("leads:write")),
):
    _check_owner_id(db, body.owner_id)
    lead = Lead(**body.model_dump(exclude={"owner_id"}), status="new")
    lead.owner_id = body.owner_id or user.id
    rules.validate_state(lead)
    db.add(lead)
    db.flush()
    audit.record(
        db, request=request, user=user, action="lead.create", entity="lead", entity_id=lead.id,
        after=audit.snapshot(lead, rules.AUDITED_FIELDS),
    )  # fmt: skip
    db.commit()
    db.refresh(lead)
    if lead.owner_id != user.id:
        background.add_task(rules.alert_new_lead, lead)
    return _detail(lead, db)


@router.get("/{lead_id}", response_model=LeadDetailOut)
def get_lead(lead_id: int, db: Session = Depends(get_db), user: User = Depends(require("leads:read"))):
    return _detail(_get(db, lead_id, user), db)


@router.patch("/{lead_id}", response_model=LeadDetailOut)
def update_lead(
    lead_id: int,
    body: LeadPatch,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require("leads:write")),
):
    lead = _get(db, lead_id, user)
    before = audit.snapshot(lead, rules.AUDITED_FIELDS)
    changes = body.model_dump(exclude_unset=True)
    if "owner_id" in changes:
        _check_owner_id(db, changes["owner_id"])
    new_status = changes.pop("status", None)
    for key, value in changes.items():
        setattr(lead, key, value)
    if new_status:
        rules.change_status(db, lead, user, new_status)
    rules.validate_state(lead)
    b, a = audit.diff(before, audit.snapshot(lead, rules.AUDITED_FIELDS))
    if a:
        audit.record(db, request=request, user=user, action="lead.update", entity="lead", entity_id=lead.id,
                     before=b, after=a)  # fmt: skip
    db.commit()
    db.refresh(lead)
    return _detail(lead, db)


@router.post("/{lead_id}/activities", response_model=LeadDetailOut, status_code=201)
def add_activity(
    lead_id: int,
    body: ActivityIn,
    db: Session = Depends(get_db),
    user: User = Depends(require("leads:write")),
):
    lead = _get(db, lead_id, user)
    rules.add_activity(db, lead, user, body.type, body.body)
    db.commit()
    db.refresh(lead)
    return _detail(lead, db)


def _set_flag(db, request, user, lead_id: int, field: str, value, action: str) -> LeadDetailOut:
    lead = _get(db, lead_id, user)
    before = audit.snapshot(lead, [field])
    setattr(lead, field, value)
    audit.record(db, request=request, user=user, action=action, entity="lead", entity_id=lead.id,
                 before=before, after=audit.snapshot(lead, [field]))  # fmt: skip
    db.commit()
    db.refresh(lead)
    return _detail(lead, db)


@router.post("/{lead_id}/archive", response_model=LeadDetailOut)
def archive(lead_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("leads:write"))):
    return _set_flag(db, request, user, lead_id, "archived_at", utcnow(), "lead.archive")


@router.post("/{lead_id}/unarchive", response_model=LeadDetailOut)
def unarchive(
    lead_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("leads:write"))
):
    return _set_flag(db, request, user, lead_id, "archived_at", None, "lead.unarchive")


@router.delete("/{lead_id}", status_code=204)
def delete(lead_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("records:restore"))):
    """Owner only: soft delete, restorable for 30 days."""
    _set_flag(db, request, user, lead_id, "deleted_at", utcnow(), "lead.delete")


@router.post("/{lead_id}/restore", response_model=LeadDetailOut)
def restore(lead_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("records:restore"))):
    lead = _get(db, lead_id, user)
    if lead.deleted_at is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Lead is not deleted")
    if lead.deleted_at < utcnow() - timedelta(days=30):
        raise HTTPException(status.HTTP_410_GONE, "Deleted more than 30 days ago")
    return _set_flag(db, request, user, lead_id, "deleted_at", None, "lead.restore")


class DuplicateOut(BaseModel):
    id: int
    name: str
    match: list[str]


def find_duplicate_clients(db: Session, lead: Lead) -> list[DuplicateOut]:
    found: dict[int, DuplicateOut] = {}

    def hit(client: Client, why: str):
        found.setdefault(client.id, DuplicateOut(id=client.id, name=client.name, match=[])).match.append(why)

    alive = Client.deleted_at.is_(None)
    if lead.company:
        for c in db.scalars(select(Client).where(alive, func.lower(Client.name) == lead.company.strip().lower())):
            hit(c, "company")
    for field, value in (("email", lead.email), ("phone", lead.phone)):
        if value:
            col = getattr(Contact, field)
            match = func.lower(col) == value.lower() if field == "email" else col == value
            stmt = select(Client).join(Contact).where(alive, Contact.deleted_at.is_(None), match)
            for c in db.scalars(stmt):
                hit(c, field)
    return list(found.values())


@router.post("/{lead_id}/convert")
def convert(
    lead_id: int,
    body: ConvertIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require("leads:write")),
):
    """Create (or link) the Client and Contact for a lead. Returns 409 with candidates when duplicates exist."""
    if not has_permission(user.role, "clients:write"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Missing permission: clients:write")
    lead = _get(db, lead_id, user)
    if lead.client_id is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, {"message": "Lead is already linked to a client"})

    if body.client_id is not None:
        client = db.get(Client, body.client_id)
        if client is None or client.deleted_at is not None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Client not found")
        created = False
    else:
        dupes = find_duplicate_clients(db, lead)
        if dupes and not body.force_new:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                {"message": "Possible duplicate clients", "duplicates": [d.model_dump() for d in dupes]},
            )
        client = Client(name=lead.company or lead.name, lang=lead.lang, status="active")
        db.add(client)
        db.flush()
        created = True

    has_contact = any(
        (lead.email and (c.email or "").lower() == lead.email.lower()) or (lead.phone and c.phone == lead.phone)
        for c in client.contacts
    )
    if not has_contact:
        db.add(Contact(client_id=client.id, name=lead.name, email=lead.email, phone=lead.phone,
                       is_main=not client.contacts))  # fmt: skip
    lead.client_id = client.id
    rules.add_activity(db, lead, user, "note", f"Linked to client #{client.id} {client.name}")
    if created:
        audit.record(db, request=request, user=user, action="client.create", entity="client", entity_id=client.id,
                     after={"name": client.name, "from_lead": lead.id})  # fmt: skip
    audit.record(db, request=request, user=user, action="lead.convert", entity="lead", entity_id=lead.id,
                 before={"client_id": None}, after={"client_id": client.id})  # fmt: skip
    db.commit()
    return {"client_id": client.id, "created": created}
