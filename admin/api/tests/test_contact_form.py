"""The website's contact form: extra fields on the public lead endpoint and the services it offers."""

from app.models import COMPANY_TYPES

FORM = {
    "name": " Անի ",
    "surname": "Սարգսյան",
    "phone": "+374 91 000000",
    "company": "Ararat Foods",
    "company_type": "wholesale",
    "services": ["wms", "crm", "wms", "made-up"],
    "lang": "hy",
}
NAME = {"en": "Mobile app", "hy": "Բջջային հավելված", "ru": "Мобильное приложение"}


def test_form_fields_reach_the_inbox(anon, owner):
    assert anon.post("/api/public/leads", json=FORM).status_code == 201
    lead = owner.get("/api/leads").json()["items"][0]
    assert lead["name"] == "Անի Սարգսյան"
    assert (lead["phone"], lead["company"], lead["company_type"]) == ("+374 91 000000", "Ararat Foods", "wholesale")
    assert lead["services"] == ["wms", "crm"]  # duplicates and unknown slugs dropped
    csv = owner.get("/api/export/leads.csv").text
    assert "wholesale" in csv and '"wms, crm"' in csv


def test_form_rejects_bad_input(anon):
    for bad in ({"company_type": "pirates"}, {"name": "   "}, {"phone": "  "}, {"name": "x" * 100, "surname": "y" * 40}):
        assert anon.post("/api/public/leads", json={**FORM, **bad}).status_code == 422, bad


def test_added_service_shows_on_the_site_at_once(anon, owner):
    before = anon.get("/api/public/services", params={"lang": "ru"}).json()
    r = owner.post("/api/catalogue/services", json={"name": NAME})
    assert r.status_code == 201 and r.json()["slug"] == "mobile-app"
    after = anon.get("/api/public/services", params={"lang": "ru"}).json()
    assert after == [*before, {"slug": "mobile-app", "name": NAME["ru"]}]
    assert owner.post("/api/catalogue/services", json={"name": NAME}).json()["slug"] == "mobile-app-2"


def test_hidden_and_removed_services_leave_the_site_but_keep_their_name(anon, owner):
    anon.post("/api/public/leads", json=FORM)
    rows = {s["slug"]: s for s in owner.get("/api/catalogue/services").json()}
    crm, wms = rows["crm"], rows["wms"]
    hidden = {"name": crm["name"], "is_published": False}
    assert owner.put(f"/api/catalogue/services/{crm['id']}", json=hidden).status_code == 200
    assert owner.delete(f"/api/catalogue/services/{wms['id']}").status_code == 204
    slugs = {s["slug"] for s in anon.get("/api/public/services").json()}
    assert not slugs & {"crm", "wms"}
    meta = owner.get("/api/leads/meta").json()
    assert meta["company_types"] == list(COMPANY_TYPES)
    named = {s["slug"]: s for s in meta["services"]}
    assert named["wms"] == {"slug": "wms", "name": "Warehouse & inventory (WMS)", "active": False}


def test_service_needs_every_language_and_the_owner(owner, sales):
    partial = {"en": "Mobile app"}
    assert owner.post("/api/catalogue/services", json={"name": partial}).status_code == 422
    assert owner.post("/api/catalogue/services", json={"name": partial, "is_published": False}).status_code == 201
    assert sales.get("/api/catalogue/services").status_code == 200
    assert sales.post("/api/catalogue/services", json={"name": NAME}).status_code == 403
