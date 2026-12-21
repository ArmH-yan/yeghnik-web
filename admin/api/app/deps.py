"""Request dependencies: the signed-in user, and permission checks."""

from collections.abc import Callable
from datetime import timedelta

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db, utcnow
from .models import AuthSession, User
from .permissions import has_permission
from .security import hash_token

CSRF_HEADER = "x-requested-with"
CSRF_VALUE = "yeghnik-admin"


def _load_session(request: Request, db: Session) -> AuthSession | None:
    token = request.cookies.get(get_settings().session_cookie)
    if not token:
        return None
    sess = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(token)))
    if sess is None or sess.revoked_at is not None:
        return None
    now = utcnow()
    if now - sess.last_seen_at > timedelta(hours=get_settings().session_idle_hours):
        sess.revoked_at = now
        db.commit()
        return None
    if not sess.user.active or sess.user.deleted_at is not None:
        return None
    if now - sess.last_seen_at > timedelta(minutes=1):  # don't write on every request
        sess.last_seen_at = now
        db.commit()
    return sess


def check_csrf(request: Request) -> None:
    """Unsafe methods must carry a custom header, which a cross-site form or image cannot send."""
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get(CSRF_HEADER) != CSRF_VALUE:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Missing X-Requested-With header")


def pending_session(request: Request, db: Session = Depends(get_db)) -> AuthSession:
    """A session that passed the password step; 2FA may still be pending."""
    check_csrf(request)
    sess = _load_session(request, db)
    if sess is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    return sess


def current_user(sess: AuthSession = Depends(pending_session)) -> User:
    if not sess.mfa_passed:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Two-factor verification required")
    return sess.user


def require(permission: str) -> Callable[..., User]:
    def dep(user: User = Depends(current_user)) -> User:
        if not has_permission(user.role, permission):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Missing permission: {permission}")
        return user

    dep.__name__ = f"require_{permission.replace(':', '_')}"
    return dep
