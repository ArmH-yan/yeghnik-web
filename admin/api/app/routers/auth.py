"""Sign-in: email + password, then TOTP. Two-factor is required for every internal user (spec 4.6)."""

from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import audit
from ..config import get_settings
from ..db import get_db, utcnow
from ..deps import check_csrf, current_user, pending_session
from ..models import AuthSession, User
from ..permissions import permissions_for
from ..security import (
    MIN_PASSWORD_LENGTH,
    burn_password_check,
    decrypt_secret,
    encrypt_secret,
    hash_password,
    hash_token,
    new_session_token,
    new_totp_secret,
    totp_uri,
    verify_password,
    verify_totp,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str


class TotpSetupOut(BaseModel):
    secret: str
    otpauth_uri: str


class CodeIn(BaseModel):
    code: str


class MeOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    permissions: list[str]


class LoginOut(BaseModel):
    mfa: Literal["setup", "verify", "none"]
    user: MeOut | None = None  # set when two-factor is off and the password alone signs in


class PasswordIn(BaseModel):
    current_password: str
    new_password: str


def me_out(user: User) -> MeOut:
    return MeOut(id=user.id, name=user.name, email=user.email, role=user.role, permissions=permissions_for(user.role))


def _register_failure(db: Session, user: User, request: Request) -> None:
    s = get_settings()
    user.failed_logins += 1
    if user.failed_logins >= s.lockout_attempts:
        user.locked_until = utcnow() + timedelta(minutes=s.lockout_minutes)
        user.failed_logins = 0
        audit.record(db, request=request, user=user, action="user.locked", entity="user", entity_id=user.id)
    db.commit()


def _is_locked(user: User) -> bool:
    return user.locked_until is not None and user.locked_until > utcnow()


@router.post("/login", response_model=LoginOut)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    check_csrf(request)
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.lower(), User.deleted_at.is_(None)))
    if user is None or not user.active:
        burn_password_check(body.password)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    if _is_locked(user):
        raise HTTPException(status.HTTP_423_LOCKED, "Too many attempts. Try again later or ask the Owner to unlock.")
    if not verify_password(user.password_hash, body.password):
        _register_failure(db, user, request)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")

    s = get_settings()
    token = new_session_token()
    skip_2fa = not s.require_2fa
    if skip_2fa:
        user.failed_logins = 0
        user.last_login_at = utcnow()
        audit.record(db, request=request, user=user, action="user.login", entity="user", entity_id=user.id,
                     after={"two_factor": "off"})  # fmt: skip
    db.add(
        AuthSession(
            token_hash=hash_token(token),
            user_id=user.id,
            mfa_passed=skip_2fa,
            ip=audit.client_ip(request),
            user_agent=(request.headers.get("user-agent") or "")[:255],
        )
    )
    db.commit()
    response.set_cookie(
        s.session_cookie,
        token,
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        max_age=s.session_idle_hours * 3600,
        path="/",
    )
    if skip_2fa:
        return LoginOut(mfa="none", user=me_out(user))
    return LoginOut(mfa="verify" if user.totp_secret_enc else "setup")


@router.post("/totp/setup", response_model=TotpSetupOut)
def totp_setup(sess: AuthSession = Depends(pending_session), db: Session = Depends(get_db)):
    user = sess.user
    if user.totp_secret_enc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Two-factor is already set up")
    secret = decrypt_secret(user.totp_pending_enc) if user.totp_pending_enc else None
    if secret is None:
        secret = new_totp_secret()
        user.totp_pending_enc = encrypt_secret(secret)
        db.commit()
    return TotpSetupOut(secret=secret, otpauth_uri=totp_uri(secret, user.email))


@router.post("/totp/verify", response_model=MeOut)
def totp_verify(
    body: CodeIn, request: Request, sess: AuthSession = Depends(pending_session), db: Session = Depends(get_db)
):
    user = sess.user
    if _is_locked(user):
        raise HTTPException(status.HTTP_423_LOCKED, "Too many attempts. Try again later or ask the Owner to unlock.")
    confirming = user.totp_secret_enc is None
    enc = user.totp_pending_enc if confirming else user.totp_secret_enc
    secret = decrypt_secret(enc) if enc else None
    if secret is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Start two-factor setup first")
    if not verify_totp(secret, body.code):
        _register_failure(db, user, request)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong code")
    if confirming:
        user.totp_secret_enc = user.totp_pending_enc
        user.totp_pending_enc = None
        audit.record(db, request=request, user=user, action="user.2fa_enabled", entity="user", entity_id=user.id)
    sess.mfa_passed = True
    user.failed_logins = 0
    user.last_login_at = utcnow()
    audit.record(db, request=request, user=user, action="user.login", entity="user", entity_id=user.id)
    db.commit()
    return me_out(user)


@router.post("/logout", status_code=204)
def logout(response: Response, sess: AuthSession = Depends(pending_session), db: Session = Depends(get_db)):
    sess.revoked_at = utcnow()
    db.commit()
    response.delete_cookie(get_settings().session_cookie, path="/")


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(current_user)):
    return me_out(user)


@router.post("/password", status_code=204)
def change_password(
    body: PasswordIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    if not verify_password(user.password_hash, body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is wrong")
    if len(body.new_password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Use at least {MIN_PASSWORD_LENGTH} characters")
    user.password_hash = hash_password(body.new_password)
    audit.record(db, request=request, user=user, action="user.password_changed", entity="user", entity_id=user.id)
    db.commit()
