"""Spec 12: "A Delivery user cannot see any proposal, invoice or budget figure, even through the API directly."
Here: every protected endpoint refuses roles the matrix does not allow, on the server."""

import pytest

LEAD = {"name": "Ani", "email": "ani@example.com"}


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/api/leads"),
        ("get", "/api/leads/board"),
        ("post", "/api/leads"),
        ("get", "/api/audit"),
        ("get", "/api/export/leads.csv"),
        ("get", "/api/users"),
        ("patch", "/api/catalogue/packages/1"),
        ("put", "/api/settings/working-hours"),
    ],
)
def test_delivery_is_refused(delivery, method, path):
    body = {"json": LEAD} if method in ("post", "patch", "put") else {}
    assert getattr(delivery, method)(path, **body).status_code == 403


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/api/audit"),
        ("get", "/api/export/leads.csv"),
        ("get", "/api/users"),
        ("patch", "/api/catalogue/packages/1"),
        ("post", "/api/catalogue/add-ons"),
        ("put", "/api/settings/working-hours"),
    ],
)
def test_sales_is_refused_owner_areas(sales, method, path):
    body = {"json": {}} if method in ("post", "patch", "put") else {}
    assert getattr(sales, method)(path, **body).status_code == 403


def test_sales_cannot_delete_but_can_archive(sales):
    lead = sales.post("/api/leads", json=LEAD).json()
    assert sales.delete(f"/api/leads/{lead['id']}").status_code == 403
    assert sales.post(f"/api/leads/{lead['id']}/archive").json()["archived_at"] is not None


def test_delivery_can_read_clients_and_catalogue_only(delivery, owner):
    owner.post("/api/clients", json={"name": "Ararat Foods"})
    assert delivery.get("/api/clients").status_code == 200
    assert delivery.get("/api/catalogue/packages").status_code == 200
    assert delivery.post("/api/clients", json={"name": "X"}).status_code == 403


def test_anonymous_is_refused(anon):
    for path in ("/api/leads", "/api/clients", "/api/catalogue/packages", "/api/dashboard", "/api/users/options"):
        assert anon.get(path).status_code == 401
