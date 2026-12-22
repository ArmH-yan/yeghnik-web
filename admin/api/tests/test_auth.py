from datetime import timedelta

import pyotp
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import SessionLocal, utcnow
from app.main import app
from app.models import AuditLog, AuthSession, User

from .conftest import HEADERS, PASSWORD, make_user


def test_first_login_requires_totp_setup_then_works():
    make_user("owner", with_2fa=False)
    c = TestClient(app, headers=HEADERS)
    r = c.post("/api/auth/login", json={"email": "owner@example.com", "password": PASSWORD})
    assert r.json()["mfa"] == "setup"
    assert c.get("/api/auth/me").status_code == 401  # password alone is not enough
    secret = c.post("/api/auth/totp/setup").json()["secret"]
    assert c.post("/api/auth/totp/verify", json={"code": "000000"}).status_code == 401
    r = c.post("/api/auth/totp/verify", json={"code": pyotp.TOTP(secret).now()})
    assert r.status_code == 200 and r.json()["role"] == "owner"
    assert c.get("/api/auth/me").status_code == 200
    # next sign-in asks for the code, not a new setup
    c2 = TestClient(app, headers=HEADERS)
    assert c2.post("/api/auth/login", json={"email": "owner@example.com", "password": PASSWORD}).json()["mfa"] == (
        "verify"
    )


def test_wrong_password_and_unknown_email_look_the_same():
    make_user("sales")
    c = TestClient(app, headers=HEADERS)
    a = c.post("/api/auth/login", json={"email": "sales@example.com", "password": "nope-nope-nope"})
    b = c.post("/api/auth/login", json={"email": "nobody@example.com", "password": "nope-nope-nope"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_lockout_after_ten_failures():
    make_user("sales")
    c = TestClient(app, headers=HEADERS)
    for _ in range(10):
        c.post("/api/auth/login", json={"email": "sales@example.com", "password": "wrong-password!"})
    r = c.post("/api/auth/login", json={"email": "sales@example.com", "password": PASSWORD})
    assert r.status_code == 423
    with SessionLocal() as db:
        assert db.scalar(select(AuditLog).where(AuditLog.action == "user.locked"))


def test_owner_can_unlock(owner):
    u, _ = make_user("sales")
    with SessionLocal() as db:
        db.get(User, u.id).locked_until = utcnow() + timedelta(minutes=10)
        db.commit()
    assert owner.post(f"/api/users/{u.id}/unlock").json()["locked"] is False


def test_unsafe_request_without_csrf_header_is_refused():
    make_user("owner")
    c = TestClient(app)
    r = c.post("/api/auth/login", json={"email": "owner@example.com", "password": PASSWORD})
    assert r.status_code == 403


def test_session_expires_after_idle_hours(owner):
    with SessionLocal() as db:
        for s in db.scalars(select(AuthSession)):
            s.last_seen_at = utcnow() - timedelta(hours=13)
        db.commit()
    assert owner.get("/api/auth/me").status_code == 401


def test_logout_revokes_session(owner):
    assert owner.post("/api/auth/logout").status_code == 204
    assert owner.get("/api/auth/me").status_code == 401


def test_deactivating_a_user_ends_their_sessions(owner, sales):
    assert owner.patch(f"/api/users/{sales.user_id}", json={"active": False}).status_code == 200
    assert sales.get("/api/auth/me").status_code == 401


def test_last_owner_cannot_be_demoted(owner):
    r = owner.patch(f"/api/users/{owner.user_id}", json={"role": "sales"})
    assert r.status_code == 409


def test_two_factor_off_signs_in_with_password_alone(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "require_2fa", False)
    make_user("sales", with_2fa=False)
    c = TestClient(app, headers=HEADERS)
    r = c.post("/api/auth/login", json={"email": "sales@example.com", "password": PASSWORD})
    assert r.status_code == 200 and r.json()["mfa"] == "none" and r.json()["user"]["role"] == "sales"
    assert c.get("/api/auth/me").status_code == 200
    bad = TestClient(app, headers=HEADERS).post("/api/auth/login", json={"email": "sales@example.com", "password": "nope-nope-nope"})
    assert bad.status_code == 401
