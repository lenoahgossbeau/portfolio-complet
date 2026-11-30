"""Authentification par cookie HttpOnly (+ protection CSRF)."""
import pytest

from auth.security import hash_password
from models.profile import Profile
from models.user import User


@pytest.fixture
def user(db):
    u = User(email="cookie@example.com", password=hash_password("MotDePasse123"), role="researcher",
             status="active", is_active=True)
    db.add(u)
    db.commit()
    db.add(Profile(user_id=u.id, first_name="C", last_name="K", grade="MC"))
    db.commit()
    return u


def _login(client):
    r = client.post("/auth/login", json={"email": "cookie@example.com", "password": "MotDePasse123"})
    assert r.status_code == 200, r.text
    return r


def test_login_sets_httponly_cookies(client, user):
    r = _login(client)
    cookies = r.headers.get_list("set-cookie")
    access = next(c for c in cookies if c.startswith("access_token="))
    refresh = next(c for c in cookies if c.startswith("refresh_token="))
    assert "HttpOnly" in access and "HttpOnly" in refresh
    assert "Max-Age=" in access and "Path=/auth" in refresh


def test_cookie_alone_authenticates_safe_requests(client, user):
    _login(client)
    assert client.get("/profiles/me").status_code == 200


def test_cookie_write_without_csrf_header_is_refused(client, user):
    _login(client)
    r = client.put("/auth/change-password", json={"current_password": "MotDePasse123", "new_password": "AutreMotDePasse1"})
    assert r.status_code == 403


def test_cookie_write_with_csrf_header_is_accepted(client, user):
    _login(client)
    r = client.put("/auth/change-password", headers={"X-Requested-With": "portfolio"},
                   json={"current_password": "MotDePasse123", "new_password": "AutreMotDePasse1"})
    assert r.status_code == 200, r.text


def test_bearer_header_still_works_without_csrf_header(client, user):
    token = _login(client).json()["access_token"]
    client.cookies.clear()
    r = client.put("/auth/change-password", headers={"Authorization": f"Bearer {token}"},
                   json={"current_password": "MotDePasse123", "new_password": "AutreMotDePasse1"})
    assert r.status_code == 200, r.text


def test_no_credentials_is_401(client):
    client.cookies.clear()
    assert client.get("/profiles/me").status_code == 401


def test_logout_clears_cookies(client, user):
    _login(client)
    r = client.post("/auth/logout")
    cleared = r.headers.get_list("set-cookie")
    assert any(c.startswith("access_token=") and "Max-Age=0" in c for c in cleared)
    assert any(c.startswith("refresh_token=") and "Max-Age=0" in c for c in cleared)
