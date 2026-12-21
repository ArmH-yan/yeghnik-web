from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app import notify
from app.db import SessionLocal
from app.leads import check_unanswered
from app.models import AuditLog, Lead
from app.workhours import DEFAULT_WORKING_HOURS, Schedule, working_seconds_between

from .conftest import make_user

FORM = {
    "name": "Narek",
    "company": "Ararat Foods",
    "email": "narek@ararat.example",
    "message": "We need a WMS",
    "lang": "ru",
    "page_url": "https://yeghnik.com/ru/?utm_source=fb",
    "utm_source": "fb",
    "utm_medium": "cpc",
    "utm_campaign": "launch",
}


# --- Public form (spec 12: "A lead submitted on /ru/ appears in the inbox … with lang=ru and the UTM data") ---------


def test_public_lead_lands_in_inbox_with_lang_and_utm(anon, owner):
    assert anon.post("/api/public/leads", json=FORM).status_code == 201
    items = owner.get("/api/leads").json()["items"]
    assert len(items) == 1
    lead = items[0]
    assert (lead["lang"], lead["utm_source"], lead["utm_campaign"], lead["source"]) == ("ru", "fb", "launch",
                                                                                       "website-form")  # fmt: skip
    assert lead["owner"]["id"] == owner.user_id  # no sales users yet → the Owner
    assert lead["flags"]["is_new"]
    assert any("New lead" in a for a in notify.sent)


def test_honeypot_stores_nothing(anon, owner):
    assert anon.post("/api/public/leads", json={**FORM, "website": "http://spam"}).status_code == 201
    assert owner.get("/api/leads").json()["total"] == 0


def test_public_lead_needs_email_or_phone(anon):
    body = {k: v for k, v in FORM.items() if k != "email"}
    assert anon.post("/api/public/leads", json=body).status_code == 422
    assert anon.post("/api/public/leads", json={**body, "phone": "+374 91 000000"}).status_code == 201


def test_public_lead_rate_limit(anon):
    codes = [anon.post("/api/public/leads", json=FORM).status_code for _ in range(6)]
    assert codes[:5] == [201] * 5 and codes[5] == 429


def test_round_robin_between_sales_users(anon, owner):
    a, _ = make_user("sales", "a@example.com")
    b, _ = make_user("sales", "b@example.com")
    for _ in range(4):
        anon.post("/api/public/leads", json=FORM)
    owners = [x["owner"]["id"] for x in owner.get("/api/leads").json()["items"]]
    assert sorted(owners) == sorted([a.id, a.id, b.id, b.id])


# --- Rules --------------------------------------------------------------------------------------------------------


def _new(client, **extra):
    return client.post("/api/leads", json={"name": "Ani", "email": "ani@example.com", **extra}).json()


def test_open_status_requires_next_action(sales):
    lead = _new(sales)
    r = sales.patch(f"/api/leads/{lead['id']}", json={"status": "contacted"})
    assert r.status_code == 422
    due = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    r = sales.patch(f"/api/leads/{lead['id']}", json={"status": "contacted", "next_action": "Call", "next_action_due": due})
    assert r.status_code == 200
    body = r.json()
    assert body["first_reply_at"] is not None  # moving to "contacted" counts as a reply
    assert body["activities"][0]["type"] == "status" and body["activities"][0]["body"] == "new → contacted"


def test_lost_requires_reason(sales):
    lead = _new(sales)
    assert sales.patch(f"/api/leads/{lead['id']}", json={"status": "lost"}).status_code == 422
    r = sales.patch(f"/api/leads/{lead['id']}", json={"status": "lost", "lost_reason": "price"})
    assert r.status_code == 200 and r.json()["lost_reason"] == "price"


def test_logged_call_sets_first_reply(sales):
    lead = _new(sales)
    r = sales.post(f"/api/leads/{lead['id']}/activities", json={"type": "note", "body": "internal"})
    assert r.json()["first_reply_at"] is None
    r = sales.post(f"/api/leads/{lead['id']}/activities", json={"type": "call", "body": "Talked 10 min"})
    assert r.json()["first_reply_at"] is not None


def test_status_change_is_audited_with_before_and_after(sales):
    lead = _new(sales)
    sales.patch(f"/api/leads/{lead['id']}", json={"status": "not_a_fit"})
    with SessionLocal() as db:
        row = db.scalars(select(AuditLog).where(AuditLog.action == "lead.update")).one()
    assert row.before == {"status": "new"} and row.after == {"status": "not_a_fit"}


def test_owner_delete_and_restore(owner):
    lead = _new(owner)
    assert owner.delete(f"/api/leads/{lead['id']}").status_code == 204
    assert owner.get("/api/leads").json()["total"] == 0
    assert owner.get("/api/leads", params={"view": "deleted"}).json()["total"] == 1
    assert owner.post(f"/api/leads/{lead['id']}/restore").status_code == 200
    assert owner.get("/api/leads").json()["total"] == 1


def test_board_groups_by_status_with_value(sales):
    _new(sales, budget_range="2k_8k")
    _new(sales, estimated_value_cents=150_000)
    cols = {c["status"]: c for c in sales.get("/api/leads/board").json()}
    assert cols["new"]["count"] == 2 and cols["new"]["value_cents"] == 200_000 + 150_000


# --- Convert to client ----------------------------------------------------------------------------------------------


def test_convert_creates_client_then_detects_duplicates(sales):
    first = _new(sales, company="Ararat Foods")
    r = sales.post(f"/api/leads/{first['id']}/convert", json={})
    assert r.status_code == 200 and r.json()["created"]
    client_id = r.json()["client_id"]

    second = _new(sales, company="ararat foods", email="other@example.com")
    r = sales.post(f"/api/leads/{second['id']}/convert", json={})
    assert r.status_code == 409
    dupes = r.json()["detail"]["duplicates"]
    assert dupes[0]["id"] == client_id and "company" in dupes[0]["match"]

    r = sales.post(f"/api/leads/{second['id']}/convert", json={"client_id": client_id})
    assert r.status_code == 200 and not r.json()["created"]
    detail = sales.get(f"/api/clients/{client_id}").json()
    assert len(detail["contacts"]) == 2 and len(detail["leads"]) == 2


# --- Unanswered leads (spec 12: "flagged and the Owner is alerted") ------------------------------------------------


def test_working_hours_skip_nights_and_weekends():
    s = Schedule.from_dict(DEFAULT_WORKING_HOURS)  # Mon–Fri 10–19 Yerevan (UTC+4)
    fri_18 = datetime(2026, 12, 18, 14, 0, tzinfo=UTC)  # Friday 18:00 local
    mon_11 = datetime(2026, 12, 21, 7, 0, tzinfo=UTC)  # Monday 11:00 local
    assert working_seconds_between(fri_18, mon_11, s) == 2 * 3600


def test_check_unanswered_flags_once(owner):
    lead = _new(owner)
    with SessionLocal() as db:
        db.get(Lead, lead["id"]).created_at = datetime(2026, 12, 18, 14, 0, tzinfo=UTC)  # Fri 18:00 local
        db.commit()
        notify.sent.clear()
        monday_1030 = datetime(2026, 12, 21, 6, 30, tzinfo=UTC)  # only 1.5 working hours later
        assert check_unanswered(db, now=monday_1030) == []
        monday_1130 = datetime(2026, 12, 21, 7, 30, tzinfo=UTC)
        assert check_unanswered(db, now=monday_1130) == [lead["id"]]
        assert check_unanswered(db, now=monday_1130 + timedelta(hours=1)) == []
    assert len([a for a in notify.sent if "No reply" in a]) == 1
    item = owner.get("/api/leads", params={"view": "no_reply"}).json()["items"][0]
    assert item["id"] == lead["id"] and item["flags"]["no_reply"]
