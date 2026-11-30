"""Tests de non-régression pour les failles critiques corrigées.

Chaque test aurait échoué avant le correctif.
"""
from unittest.mock import patch

import pytest

from models.user import User

REGISTER = "/users/users/register"


@pytest.fixture(autouse=True)
def _no_real_email():
    with patch("routes.user.send_activation_email_brevo", return_value=True, create=True):
        yield


def test_public_register_cannot_create_admin(client):
    resp = client.post(REGISTER, json={
        "email": "pirate@example.com", "password": "Motdepasse123!",
        "role": "admin", "status": "active",
    })
    assert resp.status_code == 200, resp.text
    assert resp.json()["role"] == "researcher"
    assert resp.json()["status"] == "pending"


def test_public_register_ignores_super_admin(client):
    resp = client.post(REGISTER, json={
        "email": "pirate2@example.com", "password": "Motdepasse123!",
        "role": "super_admin", "status": "active",
    })
    assert resp.status_code == 200
    assert resp.json()["role"] == "researcher"


def test_init_db_requires_authentication(client):
    assert client.post("/admin/init-db").status_code in (401, 403)


def test_init_cv_tables_requires_authentication(client):
    assert client.post("/admin/init-cv-tables").status_code in (401, 403)


def test_init_db_does_not_create_default_admin(client, db):
    client.post("/admin/init-db")
    assert db.query(User).filter(User.email == "admin@test.com").first() is None


def test_activation_link_requires_admin(client):
    resp = client.post("/admin/users/activation-link", json={"email": "x@example.com"})
    assert resp.status_code in (401, 403)


def test_activation_link_never_in_public_response(client):
    resp = client.post("/admin/users/activation-link", json={"email": "x@example.com"})
    assert "activation_link" not in resp.text


def test_secret_required_in_production(monkeypatch):
    from auth.jwt import get_required_secret
    monkeypatch.delenv("MON_SECRET_TEST", raising=False)
    monkeypatch.setenv("RENDER", "true")
    with pytest.raises(RuntimeError):
        get_required_secret("MON_SECRET_TEST")


def test_secret_random_in_dev(monkeypatch):
    from auth.jwt import get_required_secret
    monkeypatch.delenv("MON_SECRET_TEST", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setenv("ENV", "test")
    a, b = get_required_secret("MON_SECRET_TEST"), get_required_secret("MON_SECRET_TEST")
    assert a != "SUPER_SECRET_KEY" and len(a) >= 32 and a != b


def test_health_does_not_leak_errors(client):
    body = client.get("/health").text
    assert "error:" not in body


def test_known_default_secret_is_gone(client):
    from auth import jwt as jwt_module
    assert jwt_module.SECRET_KEY != "SUPER_SECRET_KEY"
