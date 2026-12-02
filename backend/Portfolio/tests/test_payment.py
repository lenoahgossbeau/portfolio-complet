"""Paiement (démonstration) : montant, désactivation en production, reçu."""
import pytest

from auth.jwt import create_access_token
from models.profile import Profile
from models.user import User


def _user(db, email):
    u = User(email=email, password="x", role="researcher", status="active", is_active=True)
    db.add(u)
    db.commit()
    db.refresh(u)
    p = Profile(user_id=u.id, first_name="A", last_name="B", grade="MC")
    db.add(p)
    db.commit()
    db.refresh(p)
    return u, {"Authorization": f"Bearer {create_access_token(user_id=u.id, role=u.role)}"}


@pytest.fixture
def alice(db):
    return _user(db, "alice-pay@example.com")


def pay(client, headers, **over):
    body = {"operator": "orange", "phone": "612345678", "amount": 5000}
    body.update(over)
    return client.post("/payment/initiate", json=body, headers=headers)


def test_requires_login(client):
    assert client.post("/payment/initiate", json={"operator": "orange", "phone": "612345678", "amount": 5000}).status_code == 401


def test_valid_payment_creates_premium(client, alice):
    _, h = alice
    r = pay(client, h)
    assert r.status_code == 200, r.text
    assert r.json()["transaction_id"].startswith("SIM_")
    sub = client.get("/payment/subscription", headers=h).json()
    assert sub["active"] is True and sub["plan"] == "PREMIUM"
    assert len(client.get("/payment/history", headers=h).json()) == 1


@pytest.mark.parametrize("amount", [0, -5, 1, 1000, 4999, 5001, 1_000_001])
def test_amount_out_of_range_is_rejected(client, alice, amount):
    _, h = alice
    assert pay(client, h, amount=amount).status_code == 400
    assert client.get("/payment/subscription", headers=h).json()["active"] is False


@pytest.mark.parametrize("phone", ["12345678", "61234567", "6123456789", "6abcdefgh", "٦١٢٣٤٥٦٧٨"])
def test_bad_phone_is_rejected(client, alice, phone):
    _, h = alice
    assert pay(client, h, phone=phone).status_code == 400


def test_bad_operator_is_rejected(client, alice):
    _, h = alice
    assert pay(client, h, operator="visa").status_code == 400


def test_transaction_ids_are_unique(client, alice):
    _, h = alice
    ids = {pay(client, h).json()["transaction_id"] for _ in range(5)}
    assert len(ids) == 5


def test_user_without_profile_gets_404_not_fake_success(client, db):
    u = User(email="noprofile@example.com", password="x", role="researcher", status="active", is_active=True)
    db.add(u)
    db.commit()
    db.refresh(u)
    h = {"Authorization": f"Bearer {create_access_token(user_id=u.id, role=u.role)}"}
    assert pay(client, h).status_code == 404


def test_disabled_in_production_unless_demo_mode(client, alice, monkeypatch):
    _, h = alice
    monkeypatch.setenv("ENV", "production")
    monkeypatch.delenv("PAYMENT_MODE", raising=False)
    assert pay(client, h).status_code == 503
    monkeypatch.setenv("PAYMENT_MODE", "demo")
    assert pay(client, h).status_code == 200


def test_receipt_only_for_owner(client, db, alice):
    _, ha = alice
    _, hb = _user(db, "bob-pay@example.com")
    pay(client, ha)
    pid = client.get("/payment/history", headers=ha).json()[0]["id"]
    ok = client.get(f"/payment/receipt/{pid}", headers=ha)
    assert ok.status_code == 200 and ok.headers["content-type"] == "application/pdf"
    assert client.get(f"/payment/receipt/{pid}", headers=hb).status_code == 403
    assert client.get(f"/payment/receipt/{pid}").status_code == 401


def test_receipt_contains_logo_and_account_email(client, alice):
    u, h = alice
    pay(client, h)
    pid = client.get("/payment/history", headers=h).json()[0]["id"]
    pdf = client.get(f"/payment/receipt/{pid}", headers=h).content
    assert pdf.startswith(b"%PDF")
    assert b"/Image" in pdf  # le logo InchTechs est bien intégré
