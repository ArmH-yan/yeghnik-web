import os
import tempfile

_db_dir = tempfile.mkdtemp(prefix="ygh-test-")
os.environ["YGH_DATABASE_URL"] = f"sqlite:///{_db_dir}/test.db"
os.environ["YGH_RUN_JOBS"] = "false"
os.environ["YGH_ENV"] = "test"
os.environ["YGH_REQUIRE_2FA"] = "true"  # most tests cover the two-factor flow; test_two_factor_off flips it
os.environ.pop("YGH_TELEGRAM_BOT_TOKEN", None)

import pyotp  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import notify  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.routers import public  # noqa: E402
from app.security import encrypt_secret, hash_password  # noqa: E402
from app.seed import seed_catalogue  # noqa: E402

PASSWORD = "correct-horse-battery"
HEADERS = {"X-Requested-With": "yeghnik-admin"}


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    public._hits.clear()
    notify.sent.clear()
    with SessionLocal() as db:
        seed_catalogue(db)
    yield


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


def make_user(role: str, email: str | None = None, with_2fa: bool = True) -> tuple[User, str | None]:
    secret = pyotp.random_base32() if with_2fa else None
    with SessionLocal() as s:
        u = User(name=role.title(), email=email or f"{role}@example.com", role=role,
                 password_hash=hash_password(PASSWORD), totp_secret_enc=encrypt_secret(secret) if secret else None)  # fmt: skip
        s.add(u)
        s.commit()
        s.refresh(u)
        return u, secret


def signed_in(role: str, email: str | None = None) -> TestClient:
    u, secret = make_user(role, email)
    c = TestClient(app, headers=HEADERS)
    r = c.post("/api/auth/login", json={"email": u.email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    r = c.post("/api/auth/totp/verify", json={"code": pyotp.TOTP(secret).now()})
    assert r.status_code == 200, r.text
    c.user_id = u.id  # type: ignore[attr-defined]
    return c


@pytest.fixture
def owner() -> TestClient:
    return signed_in("owner")


@pytest.fixture
def sales() -> TestClient:
    return signed_in("sales")


@pytest.fixture
def delivery() -> TestClient:
    return signed_in("delivery")


@pytest.fixture
def anon() -> TestClient:
    return TestClient(app, headers=HEADERS)
