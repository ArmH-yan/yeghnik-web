"""Endpoints the public website calls (docs/ADMIN.md section 9)."""

import time
from collections import defaultdict, deque
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import audit
from .. import leads as rules
from ..config import get_settings
from ..db import get_db
from ..models import BUDGET_RANGES, COMPANY_TYPES, CarePlan, Lead, Package, Service, SiteSetting

router = APIRouter(prefix="/api/public", tags=["public"])

# Per-process sliding window. With several workers, put a shared limit in the reverse proxy as well.
_hits: dict[str, deque[float]] = defaultdict(deque)


def _rate_limited(ip: str) -> bool:
    now = time.monotonic()
    window = _hits[ip]
    while window and now - window[0] > 3600:
        window.popleft()
    if len(window) >= get_settings().lead_rate_limit_per_hour:
        return True
    window.append(now)
    return False


class PublicLeadIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    surname: str | None = Field(default=None, max_length=80)
    company: str | None = Field(default=None, max_length=200)
    company_type: Literal[COMPANY_TYPES] | None = None  # type: ignore[valid-type]
    services: list[Annotated[str, Field(max_length=64)]] = Field(default=[], max_length=30)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    message: str | None = Field(default=None, max_length=5000)
    lang: Literal["en", "hy", "ru"] = "en"
    source: Literal["website-form", "booking"] = "website-form"
    package_slug: str | None = Field(default=None, max_length=64)
    budget_range: Literal[BUDGET_RANGES] = "unknown"  # type: ignore[valid-type]
    page_url: str | None = Field(default=None, max_length=500)
    utm_source: str | None = Field(default=None, max_length=120)
    utm_medium: str | None = Field(default=None, max_length=120)
    utm_campaign: str | None = Field(default=None, max_length=120)
    website: str | None = None  # honeypot: hidden on the form, so only bots fill it

    @model_validator(mode="after")
    def contact_required(self):
        if not (self.email or self.phone):
            raise ValueError("Email or phone is required")
        if len(self.full_name) > 120:
            raise ValueError("Name is too long")
        return self

    @property
    def full_name(self) -> str:
        return f"{self.name} {self.surname or ''}".strip()


@router.post("/leads", status_code=201)
def submit_lead(body: PublicLeadIn, request: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    if body.website:  # honeypot tripped: pretend success, store nothing
        return {"ok": True}
    ip = audit.client_ip(request) or "unknown"
    if _rate_limited(ip):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many submissions. Please email us instead.")
    lead = Lead(**body.model_dump(exclude={"website", "surname", "services"}), status="new")
    lead.name = body.full_name
    known = set(db.scalars(select(Service.slug)))  # includes hidden ones: the visitor's page may be a little old
    lead.services = [s for s in dict.fromkeys(body.services) if s in known]
    owner = rules.assign_owner(db)
    lead.owner_id = owner.id if owner else None
    db.add(lead)
    db.flush()
    audit.record(db, request=request, user=None, action="lead.create", entity="lead", entity_id=lead.id,
                 after={"source": lead.source, "lang": lead.lang, "owner_id": lead.owner_id})  # fmt: skip
    db.commit()
    db.refresh(lead)
    background.add_task(rules.alert_new_lead, lead)
    return {"ok": True}


@router.get("/services")
def form_services(lang: Literal["en", "hy", "ru"] = "en", db: Session = Depends(get_db)):
    """Services offered on the contact form. Names only, so no token: the visitor's browser calls this."""
    rows = db.scalars(
        select(Service)
        .where(Service.is_published.is_(True), Service.deleted_at.is_(None))
        .order_by(Service.sort, Service.id)
    )
    return [{"slug": s.slug, "name": s.name.get(lang) or s.name.get("en")} for s in rows]


def _pick(rows, lang: str):
    by_lang = {r.lang: r for r in rows}
    return by_lang.get(lang) or by_lang.get("en")


@router.get("/content")
def content(
    response: Response,
    lang: Literal["en", "hy", "ru"] = "en",
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    """Published catalogue and site settings for the static site build. Read-only bearer token."""
    if authorization != f"Bearer {get_settings().content_token}":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Bad content token")
    response.headers["Cache-Control"] = "no-store"
    packages = db.scalars(
        select(Package)
        .options(selectinload(Package.i18n))
        .where(Package.is_published.is_(True), Package.deleted_at.is_(None))
        .order_by(Package.sort)
    ).all()
    plans = db.scalars(
        select(CarePlan)
        .options(selectinload(CarePlan.i18n))
        .where(CarePlan.is_published.is_(True), CarePlan.deleted_at.is_(None))
        .order_by(CarePlan.sort)
    ).all()
    settings = {s.key: s.value for s in db.scalars(select(SiteSetting))}
    return {
        "lang": lang,
        "packages": [
            {
                "slug": p.slug,
                "price_from_usd": p.price_from_cents / 100,
                "highlighted": p.is_highlighted,
                "name": (t := _pick(p.i18n, lang)) and t.name,
                "short": t and t.short,
                "features": t.features if t else [],
            }
            for p in packages
        ],
        "care_plans": [
            {
                "slug": c.slug,
                "price_month_usd": c.price_month_cents / 100,
                "name": (t := _pick(c.i18n, lang)) and t.name,
                "body": t and t.body,
            }
            for c in plans
        ],
        "settings": settings,
    }
