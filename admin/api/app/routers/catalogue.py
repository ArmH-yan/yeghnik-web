"""Package catalogue: packages, care plans, add-ons and form services (docs/ADMIN.md 4.2). Prices are USD cents."""

import re

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .. import audit
from ..db import get_db, utcnow
from ..deps import require
from ..models import LANGS, AddOn, CarePlan, CarePlanI18n, Package, PackageI18n, PackageMilestoneTemplate, Service, User

router = APIRouter(prefix="/api/catalogue", tags=["catalogue"])


class PackageText(BaseModel):
    name: str = ""
    short: str = ""
    features: list[str] = []


class MilestoneTpl(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    pct_of_price: int = Field(ge=0, le=100)


class PackageOut(BaseModel):
    id: int
    slug: str
    price_from_cents: int
    is_published: bool
    is_highlighted: bool
    sort: int
    text: dict[str, PackageText]
    milestones: list[MilestoneTpl]
    missing: list[str]


class PackagePatch(BaseModel):
    price_from_cents: int | None = Field(default=None, ge=0)
    is_published: bool | None = None
    is_highlighted: bool | None = None
    sort: int | None = None
    text: dict[str, PackageText] | None = None
    milestones: list[MilestoneTpl] | None = None


class CareText(BaseModel):
    name: str = ""
    body: str = ""


class CarePlanOut(BaseModel):
    id: int
    slug: str
    price_month_cents: int
    response_target_h: int
    included_dev_h: int
    is_published: bool
    sort: int
    text: dict[str, CareText]
    missing: list[str]


class CarePlanPatch(BaseModel):
    price_month_cents: int | None = Field(default=None, ge=0)
    response_target_h: int | None = Field(default=None, ge=1)
    included_dev_h: int | None = Field(default=None, ge=0)
    is_published: bool | None = None
    sort: int | None = None
    text: dict[str, CareText] | None = None


class AddOnIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    unit_price_cents: int = Field(ge=0)
    unit: str = "item"


class AddOnOut(AddOnIn):
    id: int


class ServiceName(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    en: str = Field(min_length=1, max_length=80)  # required: the admin panel and the slug use it
    hy: str = Field(default="", max_length=80)
    ru: str = Field(default="", max_length=80)


class ServiceIn(BaseModel):
    name: ServiceName
    is_published: bool = True


class ServiceOut(ServiceIn):
    id: int
    slug: str


def _missing(texts: dict[str, BaseModel], required: tuple[str, ...]) -> list[str]:
    """Languages with an empty required field: publishing is blocked for these (spec 4.5)."""
    out = []
    for lang in LANGS:
        t = texts.get(lang)
        if t is None or any(not getattr(t, f) for f in required):
            out.append(lang)
    return out


def _package_out(p: Package) -> PackageOut:
    text = {t.lang: PackageText(name=t.name, short=t.short, features=t.features or []) for t in p.i18n}
    return PackageOut(
        id=p.id, slug=p.slug, price_from_cents=p.price_from_cents, is_published=p.is_published,
        is_highlighted=p.is_highlighted, sort=p.sort, text=text,
        milestones=[MilestoneTpl(title=m.title, pct_of_price=m.pct_of_price) for m in p.milestones],
        missing=_missing(text, ("name", "short", "features")),
    )  # fmt: skip


def _care_out(c: CarePlan) -> CarePlanOut:
    text = {t.lang: CareText(name=t.name, body=t.body) for t in c.i18n}
    return CarePlanOut(
        id=c.id, slug=c.slug, price_month_cents=c.price_month_cents, response_target_h=c.response_target_h,
        included_dev_h=c.included_dev_h, is_published=c.is_published, sort=c.sort, text=text,
        missing=_missing(text, ("name", "body")),
    )  # fmt: skip


def _block_incomplete_publish(missing: list[str], publishing: bool) -> None:
    if publishing and missing:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"Fill in every language before publishing. Missing: {', '.join(m.upper() for m in missing)}",
        )


@router.get("/packages", response_model=list[PackageOut])
def list_packages(db: Session = Depends(get_db), _: User = Depends(require("catalogue:read"))):
    stmt = (
        select(Package)
        .options(selectinload(Package.i18n), selectinload(Package.milestones))
        .where(Package.deleted_at.is_(None))
        .order_by(Package.sort)
    )
    return [_package_out(p) for p in db.scalars(stmt)]


@router.patch("/packages/{package_id}", response_model=PackageOut)
def update_package(package_id: int, body: PackagePatch, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(require("catalogue:write"))):  # fmt: skip
    p = db.get(Package, package_id)
    if p is None or p.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Package not found")
    before = _package_out(p).model_dump(exclude={"id", "missing"})
    changes = body.model_dump(exclude_unset=True, exclude={"text", "milestones"})
    for k, v in changes.items():
        setattr(p, k, v)
    if body.text is not None:
        existing = {t.lang: t for t in p.i18n}
        for lang, t in body.text.items():
            if lang not in LANGS:
                continue
            row = existing.get(lang) or PackageI18n(lang=lang)
            row.name, row.short, row.features = t.name, t.short, [f for f in t.features if f.strip()]
            if lang not in existing:
                p.i18n.append(row)
    if body.milestones is not None:
        if body.milestones and sum(m.pct_of_price for m in body.milestones) != 100:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Milestone percentages must add up to 100")
        p.milestones.clear()
        db.flush()
        for i, m in enumerate(body.milestones):
            p.milestones.append(PackageMilestoneTemplate(title=m.title, pct_of_price=m.pct_of_price, sort=i))
    db.flush()
    db.refresh(p)
    out = _package_out(p)
    _block_incomplete_publish(out.missing, p.is_published)
    b, a = audit.diff(before, out.model_dump(exclude={"id", "missing"}))
    if a:
        audit.record(db, request=request, user=user, action="package.update", entity="package", entity_id=p.id,
                     before=b, after=a)  # fmt: skip
    db.commit()
    return out


@router.get("/care-plans", response_model=list[CarePlanOut])
def list_care_plans(db: Session = Depends(get_db), _: User = Depends(require("catalogue:read"))):
    stmt = select(CarePlan).options(selectinload(CarePlan.i18n)).where(CarePlan.deleted_at.is_(None))
    return [_care_out(c) for c in db.scalars(stmt.order_by(CarePlan.sort))]


@router.patch("/care-plans/{plan_id}", response_model=CarePlanOut)
def update_care_plan(plan_id: int, body: CarePlanPatch, request: Request, db: Session = Depends(get_db),
                     user: User = Depends(require("catalogue:write"))):  # fmt: skip
    c = db.get(CarePlan, plan_id)
    if c is None or c.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Care plan not found")
    before = _care_out(c).model_dump(exclude={"id", "missing"})
    for k, v in body.model_dump(exclude_unset=True, exclude={"text"}).items():
        setattr(c, k, v)
    if body.text is not None:
        existing = {t.lang: t for t in c.i18n}
        for lang, t in body.text.items():
            if lang not in LANGS:
                continue
            row = existing.get(lang) or CarePlanI18n(lang=lang)
            row.name, row.body = t.name, t.body
            if lang not in existing:
                c.i18n.append(row)
    db.flush()
    db.refresh(c)
    out = _care_out(c)
    _block_incomplete_publish(out.missing, c.is_published)
    b, a = audit.diff(before, out.model_dump(exclude={"id", "missing"}))
    if a:
        audit.record(db, request=request, user=user, action="care_plan.update", entity="care_plan", entity_id=c.id,
                     before=b, after=a)  # fmt: skip
    db.commit()
    return out


@router.get("/add-ons", response_model=list[AddOnOut])
def list_add_ons(db: Session = Depends(get_db), _: User = Depends(require("catalogue:read"))):
    rows = db.scalars(select(AddOn).where(AddOn.deleted_at.is_(None)).order_by(AddOn.name))
    return [AddOnOut(id=a.id, name=a.name, unit_price_cents=a.unit_price_cents, unit=a.unit) for a in rows]


@router.post("/add-ons", response_model=AddOnOut, status_code=201)
def create_add_on(body: AddOnIn, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(require("catalogue:write"))):  # fmt: skip
    a = AddOn(**body.model_dump())
    db.add(a)
    db.flush()
    audit.record(db, request=request, user=user, action="add_on.create", entity="add_on", entity_id=a.id,
                 after=body.model_dump())  # fmt: skip
    db.commit()
    return AddOnOut(id=a.id, **body.model_dump())


@router.put("/add-ons/{add_on_id}", response_model=AddOnOut)
def update_add_on(add_on_id: int, body: AddOnIn, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(require("catalogue:write"))):  # fmt: skip
    a = db.get(AddOn, add_on_id)
    if a is None or a.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Add-on not found")
    before = {"name": a.name, "unit_price_cents": a.unit_price_cents, "unit": a.unit}
    for k, v in body.model_dump().items():
        setattr(a, k, v)
    b, after = audit.diff(before, body.model_dump())
    if after:
        audit.record(db, request=request, user=user, action="add_on.update", entity="add_on", entity_id=a.id,
                     before=b, after=after)  # fmt: skip
    db.commit()
    return AddOnOut(id=a.id, **body.model_dump())


@router.delete("/add-ons/{add_on_id}", status_code=204)
def delete_add_on(add_on_id: int, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(require("catalogue:write"))):  # fmt: skip
    a = db.get(AddOn, add_on_id)
    if a is None or a.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Add-on not found")
    a.deleted_at = utcnow()
    audit.record(db, request=request, user=user, action="add_on.delete", entity="add_on", entity_id=a.id)
    db.commit()


# --- Services offered on the website's contact form -----------------------------------------------------------------


def _service_out(s: Service) -> ServiceOut:
    return ServiceOut(id=s.id, slug=s.slug, name=ServiceName(**s.name), is_published=s.is_published)


def _get_service(db: Session, service_id: int) -> Service:
    s = db.get(Service, service_id)
    if s is None or s.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Service not found")
    return s


def _check_service(body: ServiceIn) -> None:
    missing = [lang for lang in LANGS if not getattr(body.name, lang)]
    _block_incomplete_publish(missing, body.is_published)


def _new_slug(db: Session, name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:56].strip("-") or "service"
    taken = set(db.scalars(select(Service.slug)))
    slug, n = base, 2
    while slug in taken:
        slug, n = f"{base}-{n}", n + 1
    return slug


@router.get("/services", response_model=list[ServiceOut])
def list_services(db: Session = Depends(get_db), _: User = Depends(require("catalogue:read"))):
    rows = db.scalars(select(Service).where(Service.deleted_at.is_(None)).order_by(Service.sort, Service.id))
    return [_service_out(s) for s in rows]


@router.post("/services", response_model=ServiceOut, status_code=201)
def create_service(body: ServiceIn, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(require("catalogue:write"))):  # fmt: skip
    _check_service(body)
    last = db.scalar(select(func.max(Service.sort)))
    s = Service(slug=_new_slug(db, body.name.en), name=body.name.model_dump(), is_published=body.is_published,
                sort=0 if last is None else last + 1)  # fmt: skip
    db.add(s)
    db.flush()
    audit.record(db, request=request, user=user, action="service.create", entity="service", entity_id=s.id,
                 after=body.model_dump())  # fmt: skip
    db.commit()
    return _service_out(s)


@router.put("/services/{service_id}", response_model=ServiceOut)
def update_service(service_id: int, body: ServiceIn, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(require("catalogue:write"))):  # fmt: skip
    s = _get_service(db, service_id)
    _check_service(body)
    b, after = audit.diff({"name": s.name, "is_published": s.is_published}, body.model_dump())
    s.name, s.is_published = body.name.model_dump(), body.is_published
    if after:
        audit.record(db, request=request, user=user, action="service.update", entity="service", entity_id=s.id,
                     before=b, after=after)  # fmt: skip
    db.commit()
    return _service_out(s)


@router.delete("/services/{service_id}", status_code=204)
def delete_service(service_id: int, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(require("catalogue:write"))):  # fmt: skip
    s = _get_service(db, service_id)
    s.deleted_at = utcnow()
    audit.record(db, request=request, user=user, action="service.delete", entity="service", entity_id=s.id)
    db.commit()
