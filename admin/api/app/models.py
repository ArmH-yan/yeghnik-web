"""Data model, following docs/ADMIN.md section 8.

Conventions: every business table has created_at / updated_at / deleted_at (soft delete); money is integer minor
units (cents); translatable text lives in *I18n tables keyed by lang in {en, hy, ru}.
"""

from datetime import datetime

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base, UTCDateTime, utcnow

LANGS = ("en", "hy", "ru")
ROLES = ("owner", "sales", "delivery")

LEAD_STATUSES = ("new", "contacted", "call_booked", "proposal_sent", "won", "lost", "not_a_fit")
LEAD_OPEN = ("new", "contacted", "call_booked", "proposal_sent")
LEAD_SOURCES = ("website-form", "booking", "referral", "phone", "telegram", "event", "other")
LOST_REASONS = ("price", "timing", "chose_competitor", "no_reply", "not_a_fit", "other")
BUDGET_RANGES = ("lt_500", "500_2k", "2k_8k", "8k_plus", "unknown")
# Floor of each budget range in cents: used for pipeline totals when a lead has no estimated value.
BUDGET_FLOOR_CENTS = {"lt_500": 0, "500_2k": 50_000, "2k_8k": 200_000, "8k_plus": 800_000, "unknown": 0}
ACTIVITY_TYPES = ("note", "call", "email", "message", "status")
REPLY_ACTIVITY_TYPES = ("call", "email", "message")
COMPANY_TYPES = (
    "retail", "wholesale", "manufacturing", "construction", "logistics", "hospitality", "healthcare", "education",
    "professional_services", "other",
)  # fmt: skip
CLIENT_STATUSES = ("active", "past", "paused")


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)


# --- Platform -------------------------------------------------------------------------------------------------------


class User(Timestamps, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    role: Mapped[str] = mapped_column(String(16))
    password_hash: Mapped[str] = mapped_column(String(255))
    totp_secret_enc: Mapped[str | None] = mapped_column(String(255))  # confirmed secret, encrypted
    totp_pending_enc: Mapped[str | None] = mapped_column(String(255))  # during setup, before first valid code
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_lead_assigned_at: Mapped[datetime | None] = mapped_column(UTCDateTime)  # round-robin bookkeeping


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    mfa_passed: Mapped[bool] = mapped_column(Boolean, default=False)
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    user: Mapped[User] = relationship()


class AuditLog(Base):
    """Append-only: the API never updates or deletes rows here."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String(64))
    entity: Mapped[str] = mapped_column(String(64), index=True)
    entity_id: Mapped[str | None] = mapped_column(String(64), index=True)
    before: Mapped[dict | None] = mapped_column(JSON)
    after: Mapped[dict | None] = mapped_column(JSON)
    ip: Mapped[str | None] = mapped_column(String(64))
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)


class AppSetting(Base):
    """Internal settings such as working hours. Website settings live in SiteSetting."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict | list | str | int | None] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class SiteSetting(Base):
    __tablename__ = "site_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict | list | str | int | None] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


# --- Clients --------------------------------------------------------------------------------------------------------


class Client(Timestamps, Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    legal_name: Mapped[str | None] = mapped_column(String(200))
    tax_id: Mapped[str | None] = mapped_column(String(64))
    country: Mapped[str | None] = mapped_column(String(64))
    city: Mapped[str | None] = mapped_column(String(64))
    lang: Mapped[str] = mapped_column(String(2), default="en")
    status: Mapped[str] = mapped_column(String(16), default="active")
    tags: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[str | None] = mapped_column(Text)

    contacts: Mapped[list["Contact"]] = relationship(back_populates="client", order_by="Contact.id")


class Contact(Timestamps, Base):
    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str | None] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(254), index=True)
    phone: Mapped[str | None] = mapped_column(String(40), index=True)
    is_main: Mapped[bool] = mapped_column(Boolean, default=False)

    client: Mapped[Client] = relationship(back_populates="contacts")


# --- Leads ----------------------------------------------------------------------------------------------------------


class Lead(Timestamps, Base):
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    company: Mapped[str | None] = mapped_column(String(200))
    company_type: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(254), index=True)
    phone: Mapped[str | None] = mapped_column(String(40))
    lang: Mapped[str] = mapped_column(String(2), default="en")
    source: Mapped[str] = mapped_column(String(32), default="other")
    utm_source: Mapped[str | None] = mapped_column(String(120))
    utm_medium: Mapped[str | None] = mapped_column(String(120))
    utm_campaign: Mapped[str | None] = mapped_column(String(120))
    page_url: Mapped[str | None] = mapped_column(String(500))
    message: Mapped[str | None] = mapped_column(Text)
    package_slug: Mapped[str | None] = mapped_column(String(64))
    services: Mapped[list] = mapped_column(JSON, default=list)  # Service slugs
    budget_range: Mapped[str] = mapped_column(String(16), default="unknown")
    estimated_value_cents: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="new", index=True)
    lost_reason: Mapped[str | None] = mapped_column(String(32))
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    next_action: Mapped[str | None] = mapped_column(String(300))
    next_action_due: Mapped[datetime | None] = mapped_column(UTCDateTime, index=True)
    first_reply_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    no_reply_alerted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    client_id: Mapped[int | None] = mapped_column(ForeignKey("clients.id"))
    archived_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    owner: Mapped[User | None] = relationship()
    client: Mapped[Client | None] = relationship()
    activities: Mapped[list["LeadActivity"]] = relationship(
        back_populates="lead", order_by="LeadActivity.created_at.desc()"
    )


class LeadActivity(Base):
    __tablename__ = "lead_activities"

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    type: Mapped[str] = mapped_column(String(16))
    body: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    lead: Mapped[Lead] = relationship(back_populates="activities")
    user: Mapped[User | None] = relationship()


# --- Catalogue ------------------------------------------------------------------------------------------------------


class Package(Timestamps, Base):
    __tablename__ = "packages"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True)
    price_from_cents: Mapped[int] = mapped_column(Integer)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    is_highlighted: Mapped[bool] = mapped_column(Boolean, default=False)
    sort: Mapped[int] = mapped_column(Integer, default=0)

    i18n: Mapped[list["PackageI18n"]] = relationship(cascade="all, delete-orphan", order_by="PackageI18n.lang")
    milestones: Mapped[list["PackageMilestoneTemplate"]] = relationship(
        cascade="all, delete-orphan", order_by="PackageMilestoneTemplate.sort"
    )


class PackageI18n(Base):
    __tablename__ = "package_i18n"
    __table_args__ = (UniqueConstraint("package_id", "lang"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    package_id: Mapped[int] = mapped_column(ForeignKey("packages.id", ondelete="CASCADE"))
    lang: Mapped[str] = mapped_column(String(2))
    name: Mapped[str] = mapped_column(String(120), default="")
    short: Mapped[str] = mapped_column(String(300), default="")
    features: Mapped[list] = mapped_column(JSON, default=list)


class PackageMilestoneTemplate(Base):
    __tablename__ = "package_milestone_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    package_id: Mapped[int] = mapped_column(ForeignKey("packages.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    pct_of_price: Mapped[int] = mapped_column(Integer, default=0)
    sort: Mapped[int] = mapped_column(Integer, default=0)


class CarePlan(Timestamps, Base):
    __tablename__ = "care_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True)
    price_month_cents: Mapped[int] = mapped_column(Integer)
    response_target_h: Mapped[int] = mapped_column(Integer)  # working hours
    included_dev_h: Mapped[int] = mapped_column(Integer, default=0)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    sort: Mapped[int] = mapped_column(Integer, default=0)

    i18n: Mapped[list["CarePlanI18n"]] = relationship(cascade="all, delete-orphan", order_by="CarePlanI18n.lang")


class CarePlanI18n(Base):
    __tablename__ = "care_plan_i18n"
    __table_args__ = (UniqueConstraint("care_plan_id", "lang"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    care_plan_id: Mapped[int] = mapped_column(ForeignKey("care_plans.id", ondelete="CASCADE"))
    lang: Mapped[str] = mapped_column(String(2))
    name: Mapped[str] = mapped_column(String(120), default="")
    body: Mapped[str] = mapped_column(String(500), default="")


class Service(Timestamps, Base):
    """What a visitor can pick under "What do you need?" on the website's contact form."""

    __tablename__ = "services"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True)  # stored on leads, so it never changes
    name: Mapped[dict] = mapped_column(JSON, default=dict)  # {"en": …, "hy": …, "ru": …}
    is_published: Mapped[bool] = mapped_column(Boolean, default=True)
    sort: Mapped[int] = mapped_column(Integer, default=0)


class AddOn(Timestamps, Base):
    __tablename__ = "add_ons"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    unit_price_cents: Mapped[int] = mapped_column(Integer)
    unit: Mapped[str] = mapped_column(String(32), default="item")
