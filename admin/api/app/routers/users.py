"""Team accounts (Owner only), plus a small list of active users for owner pickers."""

import secrets
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .. import audit
from ..db import get_db, utcnow
from ..deps import current_user, require
from ..models import AuthSession, User
from ..security import hash_password

router = APIRouter(prefix="/api/users", tags=["users"])

Role = Literal["owner", "sales", "delivery"]


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    active: bool
    two_factor: bool
    locked: bool
    last_login_at: datetime | None


class UserOption(BaseModel):
    id: int
    name: str
    role: str


class UserIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    role: Role


class UserPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    role: Role | None = None
    active: bool | None = None


class CreatedOut(BaseModel):
    user: UserOut
    temporary_password: str


def _out(u: User) -> UserOut:
    return UserOut(
        id=u.id, name=u.name, email=u.email, role=u.role, active=u.active, two_factor=bool(u.totp_secret_enc),
        locked=bool(u.locked_until and u.locked_until > utcnow()), last_login_at=u.last_login_at,
    )  # fmt: skip


def _revoke_sessions(db: Session, user_id: int) -> None:
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )


def _get(db: Session, user_id: int) -> User:
    u = db.get(User, user_id)
    if u is None or u.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return u


def _ensure_another_owner(db: Session, u: User) -> None:
    others = db.scalar(
        select(func.count()).where(User.role == "owner", User.active.is_(True), User.id != u.id, User.deleted_at.is_(None))
    )
    if not others:
        raise HTTPException(status.HTTP_409_CONFLICT, "Keep at least one active Owner")


@router.get("/options", response_model=list[UserOption])
def options(db: Session = Depends(get_db), _: User = Depends(current_user)):
    rows = db.scalars(select(User).where(User.active.is_(True), User.deleted_at.is_(None)).order_by(User.name))
    return [UserOption(id=u.id, name=u.name, role=u.role) for u in rows]


@router.get("", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), _: User = Depends(require("users:manage"))):
    return [_out(u) for u in db.scalars(select(User).where(User.deleted_at.is_(None)).order_by(User.name))]


@router.post("", response_model=CreatedOut, status_code=201)
def create_user(body: UserIn, request: Request, db: Session = Depends(get_db),
                actor: User = Depends(require("users:manage"))):  # fmt: skip
    if db.scalar(select(User).where(func.lower(User.email) == body.email.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "A user with this email exists")
    temp = secrets.token_urlsafe(12)
    u = User(name=body.name, email=body.email.lower(), role=body.role, password_hash=hash_password(temp))
    db.add(u)
    db.flush()
    audit.record(db, request=request, user=actor, action="user.create", entity="user", entity_id=u.id,
                 after={"email": u.email, "role": u.role})  # fmt: skip
    db.commit()
    return CreatedOut(user=_out(u), temporary_password=temp)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserPatch, request: Request, db: Session = Depends(get_db),
                actor: User = Depends(require("users:manage"))):  # fmt: skip
    u = _get(db, user_id)
    changes = body.model_dump(exclude_unset=True)
    if u.role == "owner" and (changes.get("role", "owner") != "owner" or changes.get("active") is False):
        _ensure_another_owner(db, u)
    before = audit.snapshot(u, ["name", "role", "active"])
    for k, v in changes.items():
        setattr(u, k, v)
    b, a = audit.diff(before, audit.snapshot(u, ["name", "role", "active"]))
    if a:
        audit.record(db, request=request, user=actor, action="user.update", entity="user", entity_id=u.id,
                     before=b, after=a)  # fmt: skip
    if "role" in a or a.get("active") is False:
        _revoke_sessions(db, u.id)
    db.commit()
    return _out(u)


@router.post("/{user_id}/unlock", response_model=UserOut)
def unlock(user_id: int, request: Request, db: Session = Depends(get_db),
           actor: User = Depends(require("users:manage"))):  # fmt: skip
    u = _get(db, user_id)
    u.locked_until, u.failed_logins = None, 0
    audit.record(db, request=request, user=actor, action="user.unlock", entity="user", entity_id=u.id)
    db.commit()
    return _out(u)


@router.post("/{user_id}/reset-2fa", response_model=UserOut)
def reset_2fa(user_id: int, request: Request, db: Session = Depends(get_db),
              actor: User = Depends(require("users:manage"))):  # fmt: skip
    """For a lost phone: the user sets up two-factor again at next sign-in."""
    u = _get(db, user_id)
    u.totp_secret_enc = u.totp_pending_enc = None
    _revoke_sessions(db, u.id)
    audit.record(db, request=request, user=actor, action="user.2fa_reset", entity="user", entity_id=u.id)
    db.commit()
    return _out(u)


@router.post("/{user_id}/reset-password", response_model=CreatedOut)
def reset_password(user_id: int, request: Request, db: Session = Depends(get_db),
                   actor: User = Depends(require("users:manage"))):  # fmt: skip
    u = _get(db, user_id)
    temp = secrets.token_urlsafe(12)
    u.password_hash = hash_password(temp)
    _revoke_sessions(db, u.id)
    audit.record(db, request=request, user=actor, action="user.password_reset", entity="user", entity_id=u.id)
    db.commit()
    return CreatedOut(user=_out(u), temporary_password=temp)
