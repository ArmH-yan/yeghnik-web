from sqlalchemy import select

from app.db import SessionLocal
from app.models import AuditLog


def _pkg(client, slug="business-automation"):
    return next(p for p in client.get("/api/catalogue/packages").json() if p["slug"] == slug)


def test_seed_matches_the_website(owner):
    pkgs = owner.get("/api/catalogue/packages").json()
    assert [p["price_from_cents"] for p in pkgs] == [500_00, 2_000_00, 8_000_00]
    assert [p["is_highlighted"] for p in pkgs] == [False, True, False]
    assert all(p["missing"] == [] for p in pkgs)
    plans = owner.get("/api/catalogue/care-plans").json()
    assert [(p["price_month_cents"], p["response_target_h"]) for p in plans] == [(75_00, 48), (150_00, 24),
                                                                                 (300_00, 8)]  # fmt: skip


def test_price_change_is_audited(owner):
    pkg = _pkg(owner)
    r = owner.patch(f"/api/catalogue/packages/{pkg['id']}", json={"price_from_cents": 2_500_00})
    assert r.status_code == 200
    with SessionLocal() as db:
        row = db.scalars(select(AuditLog).where(AuditLog.action == "package.update")).one()
    assert row.before == {"price_from_cents": 2_000_00} and row.after == {"price_from_cents": 2_500_00}


def test_publishing_with_missing_armenian_is_blocked(owner):
    pkg = _pkg(owner)
    text = pkg["text"]
    text["hy"]["short"] = ""
    r = owner.patch(f"/api/catalogue/packages/{pkg['id']}", json={"text": text})
    assert r.status_code == 422 and "HY" in r.json()["detail"]
    # unpublished drafts may be incomplete
    r = owner.patch(f"/api/catalogue/packages/{pkg['id']}", json={"text": text, "is_published": False})
    assert r.status_code == 200 and r.json()["missing"] == ["hy"]


def test_milestones_must_add_up(owner):
    pkg = _pkg(owner)
    bad = [{"title": "A", "pct_of_price": 50}, {"title": "B", "pct_of_price": 40}]
    assert owner.patch(f"/api/catalogue/packages/{pkg['id']}", json={"milestones": bad}).status_code == 422


def test_public_content_needs_token_and_returns_language(anon):
    assert anon.get("/api/public/content").status_code == 401
    r = anon.get("/api/public/content", params={"lang": "hy"}, headers={"Authorization": "Bearer dev-content-token"})
    body = r.json()
    assert body["packages"][0]["name"] == "Բիզնեսի թվայնացում"
    assert [p["price_month_usd"] for p in body["care_plans"]] == [75, 150, 300]
    assert body["settings"]["contact"]["email"] == "contact@yeghnik.com"


def test_export_escapes_formulas(owner):
    owner.post("/api/leads", json={"name": "=HYPERLINK(\"x\")", "email": "a@example.com"})
    r = owner.get("/api/export/leads.csv")
    assert r.status_code == 200 and "'=HYPERLINK" in r.text
    with SessionLocal() as db:
        assert db.scalar(select(AuditLog).where(AuditLog.action == "export"))


def test_working_hours_validation(owner):
    good = {"timezone": "Asia/Yerevan", "days": [0, 1, 2, 3, 4, 5], "start": "09:00", "end": "18:00"}
    assert owner.put("/api/settings/working-hours", json=good).status_code == 200
    assert owner.put("/api/settings/working-hours", json={**good, "timezone": "Mars/Base"}).status_code == 422
    assert owner.put("/api/settings/working-hours", json={**good, "end": "08:00"}).status_code == 422


def test_dashboard_numbers(sales):
    sales.post("/api/leads", json={"name": "A", "email": "a@example.com", "budget_range": "500_2k"})
    d = sales.get("/api/dashboard").json()
    assert d["open_pipeline"] == {"count": 1, "value_cents": 50_000}
    assert d["mrr_cents"] is None  # arrives with care subscriptions


def test_users_owner_creates_with_temp_password(owner):
    r = owner.post("/api/users", json={"name": "Lilit", "email": "lilit@example.com", "role": "sales"})
    assert r.status_code == 201 and len(r.json()["temporary_password"]) >= 12
    assert owner.post("/api/users", json={"name": "L", "email": "LILIT@example.com", "role": "sales"}).status_code == 409
