"""Lead rules (docs/ADMIN.md 4.1): assignment, validation, flags and the unanswered-lead check."""

from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from . import audit
from .config import get_settings
from .db import utcnow
from .models import (
    BUDGET_FLOOR_CENTS,
    LEAD_OPEN,
    LEAD_STATUSES,
    LOST_REASONS,
    REPLY_ACTIVITY_TYPES,
    Lead,
    LeadActivity,
    User,
)
from .notify import send_alert
from .workhours import Schedule, load_schedule, working_hours_since

AUDITED_FIELDS = [
    "name", "company", "company_type", "email", "phone", "lang", "source", "message", "package_slug", "services",
    "budget_range", "estimated_value_cents", "status", "lost_reason", "owner_id", "next_action", "next_action_due", "client_id",
    "archived_at", "deleted_at",
]  # fmt: skip


def assign_owner(db: Session) -> User | None:
    """Round-robin across active Sales users; the first active Owner when there are none."""
    active = (User.active.is_(True), User.deleted_at.is_(None))
    sales = db.scalars(
        select(User)
        .where(User.role == "sales", *active)
        .order_by(User.last_lead_assigned_at.is_not(None), User.last_lead_assigned_at, User.id)
    ).first()
    user = sales or db.scalars(select(User).where(User.role == "owner", *active).order_by(User.id)).first()
    if user is not None:
        user.last_lead_assigned_at = utcnow()
    return user


def lead_value_cents(lead: Lead) -> int:
    if lead.estimated_value_cents is not None:
        return lead.estimated_value_cents
    return BUDGET_FLOOR_CENTS.get(lead.budget_range, 0)


def flags(lead: Lead, schedule: Schedule, now: datetime | None = None) -> dict[str, bool]:
    now = now or utcnow()
    is_open = lead.status in LEAD_OPEN and lead.archived_at is None
    no_reply = (
        is_open
        and lead.first_reply_at is None
        and working_hours_since(lead.created_at, schedule, now) >= get_settings().first_reply_target_hours
    )
    return {
        "is_new": lead.status == "new",
        "overdue": bool(is_open and lead.next_action_due is not None and lead.next_action_due < now),
        "no_reply": bool(no_reply),
    }


def validate_state(lead: Lead) -> None:
    def bad(msg: str):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, msg)

    if lead.status not in LEAD_STATUSES:
        bad(f"Unknown status: {lead.status}")
    if not (lead.email or lead.phone):
        bad("Email or phone is required")
    if lead.status == "lost":
        if lead.lost_reason not in LOST_REASONS:
            bad("Choose a lost reason")
    else:
        lead.lost_reason = None
    if lead.status in LEAD_OPEN and lead.status != "new" and not (lead.next_action and lead.next_action_due):
        bad("Set the next action and its due date")


def mark_replied(lead: Lead) -> None:
    if lead.first_reply_at is None:
        lead.first_reply_at = utcnow()


def add_activity(db: Session, lead: Lead, user: User | None, type_: str, body: str) -> LeadActivity:
    act = LeadActivity(lead_id=lead.id, user_id=user.id if user else None, type=type_, body=body)
    db.add(act)
    if type_ in REPLY_ACTIVITY_TYPES:
        mark_replied(lead)
    return act


def change_status(db: Session, lead: Lead, user: User | None, new_status: str) -> None:
    if new_status == lead.status:
        return
    add_activity(db, lead, user, "status", f"{lead.status} → {new_status}")
    if new_status == "contacted":  # moving to "contacted" means someone has replied
        mark_replied(lead)
    lead.status = new_status


def lead_link(lead: Lead) -> str:
    who = lead.company or lead.name
    return f"#{lead.id} {who} ({lead.lang.upper()}, {lead.source})"


def alert_new_lead(lead: Lead) -> None:
    owner = lead.owner.name if lead.owner else "unassigned"
    send_alert(f"New lead {lead_link(lead)} → {owner}\n{(lead.message or '')[:300]}")


def check_unanswered(db: Session, now: datetime | None = None) -> list[int]:
    """Flag open leads with no reply after the target working hours, and alert once per lead."""
    now = now or utcnow()
    schedule = load_schedule(db)
    candidates = db.scalars(
        select(Lead).where(
            Lead.status.in_(LEAD_OPEN),
            Lead.first_reply_at.is_(None),
            Lead.no_reply_alerted_at.is_(None),
            Lead.archived_at.is_(None),
            Lead.deleted_at.is_(None),
        )
    ).all()
    alerted = []
    for lead in candidates:
        if flags(lead, schedule, now)["no_reply"]:
            lead.no_reply_alerted_at = now
            audit.record(db, request=None, user=None, action="lead.no_reply_flagged", entity="lead", entity_id=lead.id)
            alerted.append(lead.id)
            send_alert(f"No reply after {get_settings().first_reply_target_hours:g} working hours: {lead_link(lead)}")
    db.commit()
    return alerted


def search_filter(q: str):
    like = f"%{q.lower()}%"
    return or_(
        func.lower(Lead.name).like(like),
        func.lower(Lead.company).like(like),
        func.lower(Lead.email).like(like),
        Lead.phone.like(like),
    )
