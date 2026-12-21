"""Clients and contacts (docs/ADMIN.md 4.3). Projects, proposals and invoices attach here in later phases."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .. import audit
from ..db import get_db, utcnow
from ..deps import require
from ..models import Client, Contact, Lead, User

router = APIRouter(prefix="/api/clients", tags=["clients"])

CLIENT_FIELDS = ["name", "legal_name", "tax_id", "country", "city", "lang", "status", "tags", "notes", "deleted_at"]
CONTACT_FIELDS = ["name", "role", "email", "phone", "is_main", "deleted_at"]


class ContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    role: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    is_main: bool = False


class ContactOut(ContactIn):
    id: int
    email: str | None = None


class ClientIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    legal_name: str | None = None
    tax_id: str | None = None
    country: str | None = None
    city: str | None = None
    lang: Literal["en", "hy", "ru"] = "en"
    status: Literal["active", "past", "paused"] = "active"
    tags: list[str] = []
    notes: str | None = None


class ClientPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    legal_name: str | None = None
    tax_id: str | None = None
    country: str | None = None
    city: str | None = None
    lang: Literal["en", "hy", "ru"] | None = None
    status: Literal["active", "past", "paused"] | None = None
    tags: list[str] | None = None
    notes: str | None = None


class LeadRef(BaseModel):
    id: int
    name: str
    status: str
    created_at: datetime


class ClientOut(ClientIn):
    id: int
    created_at: datetime
    main_contact: ContactOut | None = None


class ClientDetailOut(ClientOut):
    contacts: list[ContactOut]
    leads: list[LeadRef]


def _contact_out(c: Contact) -> ContactOut:
    return ContactOut(id=c.id, name=c.name, role=c.role, email=c.email, phone=c.phone, is_main=c.is_main)


def _client_out(c: Client) -> dict:
    alive = [x for x in c.contacts if x.deleted_at is None]
    main = next((x for x in alive if x.is_main), alive[0] if alive else None)
    data = {f: getattr(c, f) for f in ClientIn.model_fields}
    data.update(id=c.id, created_at=c.created_at, main_contact=_contact_out(main) if main else None)
    return data


def _detail(c: Client, db: Session) -> ClientDetailOut:
    leads = db.scalars(select(Lead).where(Lead.client_id == c.id, Lead.deleted_at.is_(None))).all()
    return ClientDetailOut(
        **_client_out(c),
        contacts=[_contact_out(x) for x in c.contacts if x.deleted_at is None],
        leads=[LeadRef(id=x.id, name=x.name, status=x.status, created_at=x.created_at) for x in leads],
    )


def _get(db: Session, client_id: int) -> Client:
    c = db.get(Client, client_id)
    if c is None or c.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Client not found")
    return c


@router.get("", response_model=list[ClientOut])
def list_clients(
    q: str | None = None,
    status_: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require("clients:read")),
):
    stmt = select(Client).options(selectinload(Client.contacts)).where(Client.deleted_at.is_(None))
    if q:
        stmt = stmt.where(func.lower(Client.name).like(f"%{q.lower()}%"))
    if status_:
        stmt = stmt.where(Client.status == status_)
    return [ClientOut(**_client_out(c)) for c in db.scalars(stmt.order_by(Client.name))]


@router.post("", response_model=ClientDetailOut, status_code=201)
def create_client(body: ClientIn, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(require("clients:write"))):  # fmt: skip
    c = Client(**body.model_dump())
    db.add(c)
    db.flush()
    audit.record(db, request=request, user=user, action="client.create", entity="client", entity_id=c.id,
                 after=audit.snapshot(c, CLIENT_FIELDS))  # fmt: skip
    db.commit()
    return _detail(c, db)


@router.get("/{client_id}", response_model=ClientDetailOut)
def get_client(client_id: int, db: Session = Depends(get_db), _: User = Depends(require("clients:read"))):
    return _detail(_get(db, client_id), db)


@router.patch("/{client_id}", response_model=ClientDetailOut)
def update_client(client_id: int, body: ClientPatch, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(require("clients:write"))):  # fmt: skip
    c = _get(db, client_id)
    before = audit.snapshot(c, CLIENT_FIELDS)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(c, k, v)
    b, a = audit.diff(before, audit.snapshot(c, CLIENT_FIELDS))
    if a:
        audit.record(db, request=request, user=user, action="client.update", entity="client", entity_id=c.id,
                     before=b, after=a)  # fmt: skip
    db.commit()
    return _detail(c, db)


@router.delete("/{client_id}", status_code=204)
def delete_client(client_id: int, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(require("records:restore"))):  # fmt: skip
    c = _get(db, client_id)
    c.deleted_at = utcnow()
    audit.record(db, request=request, user=user, action="client.delete", entity="client", entity_id=c.id)
    db.commit()


def _set_main(c: Client, contact: Contact) -> None:
    if contact.is_main:
        for other in c.contacts:
            if other.id != contact.id:
                other.is_main = False


@router.post("/{client_id}/contacts", response_model=ClientDetailOut, status_code=201)
def add_contact(client_id: int, body: ContactIn, request: Request, db: Session = Depends(get_db),
                user: User = Depends(require("clients:write"))):  # fmt: skip
    c = _get(db, client_id)
    contact = Contact(client_id=c.id, **body.model_dump())
    db.add(contact)
    db.flush()
    db.refresh(c)
    _set_main(c, contact)
    audit.record(db, request=request, user=user, action="contact.create", entity="contact", entity_id=contact.id,
                 after=audit.snapshot(contact, CONTACT_FIELDS))  # fmt: skip
    db.commit()
    return _detail(c, db)


@router.patch("/{client_id}/contacts/{contact_id}", response_model=ClientDetailOut)
def update_contact(client_id: int, contact_id: int, body: ContactIn, request: Request,
                   db: Session = Depends(get_db), user: User = Depends(require("clients:write"))):  # fmt: skip
    c = _get(db, client_id)
    contact = db.get(Contact, contact_id)
    if contact is None or contact.client_id != c.id or contact.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contact not found")
    before = audit.snapshot(contact, CONTACT_FIELDS)
    for k, v in body.model_dump().items():
        setattr(contact, k, v)
    _set_main(c, contact)
    b, a = audit.diff(before, audit.snapshot(contact, CONTACT_FIELDS))
    if a:
        audit.record(db, request=request, user=user, action="contact.update", entity="contact",
                     entity_id=contact.id, before=b, after=a)  # fmt: skip
    db.commit()
    return _detail(c, db)


@router.delete("/{client_id}/contacts/{contact_id}", response_model=ClientDetailOut)
def delete_contact(client_id: int, contact_id: int, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(require("clients:write"))):  # fmt: skip
    c = _get(db, client_id)
    contact = db.get(Contact, contact_id)
    if contact is None or contact.client_id != c.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contact not found")
    contact.deleted_at = utcnow()
    audit.record(db, request=request, user=user, action="contact.delete", entity="contact", entity_id=contact.id)
    db.commit()
    return _detail(c, db)
