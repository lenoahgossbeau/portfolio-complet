"""Types de jetons, statut des comptes, et données publiques des chercheurs."""
from datetime import timedelta

from auth.jwt import create_access_token, create_refresh_token, create_activation_token
from models.profile import Profile
from models.user import User


def _user(db, email="u@example.com", status="active", is_active=True, role="researcher", slug=None):
    u = User(email=email, password="x", role=role, status=status, is_active=is_active, is_published=True, slug=slug or email.split("@")[0])
    db.add(u)
    db.commit()
    db.refresh(u)
    db.add(Profile(user_id=u.id, first_name="Ada", last_name="Lovelace", grade="MC"))
    db.commit()
    return u


def _h(token):
    return {"Authorization": f"Bearer {token}"}


def test_refresh_token_cannot_be_used_as_access_token(client, db):
    u = _user(db)
    r = client.get("/profiles/me", headers=_h(create_refresh_token(u.id, u.role)))
    assert r.status_code == 401


def test_activation_token_cannot_be_used_as_access_token(client, db):
    u = _user(db)
    r = client.get("/profiles/me", headers=_h(create_activation_token(u.email)))
    assert r.status_code == 401


def test_access_token_still_works(client, db):
    u = _user(db)
    r = client.get("/profiles/me", headers=_h(create_access_token(u.id, u.role)))
    assert r.status_code == 200, r.text


def test_deactivated_account_loses_access_immediately(client, db):
    u = _user(db)
    token = create_access_token(u.id, u.role)
    assert client.get("/profiles/me", headers=_h(token)).status_code == 200
    u.status = "inactive"
    db.commit()
    assert client.get("/profiles/me", headers=_h(token)).status_code == 401


def test_unactivated_account_has_no_access(client, db):
    u = _user(db, status="active", is_active=False)
    assert client.get("/profiles/me", headers=_h(create_access_token(u.id, u.role))).status_code == 401


def test_refresh_refused_for_deactivated_account(client, db):
    from datetime import datetime, timezone
    from models.refresh_token import RefreshToken
    u = _user(db)
    rt = create_refresh_token(u.id, u.role)
    db.add(RefreshToken(user_id=u.id, token=rt, expires_at=datetime.now(timezone.utc) + timedelta(days=1), revoked=False))
    u.status = "suspended"
    db.commit()
    client.cookies.set("refresh_token", rt)
    assert client.post("/auth/refresh").status_code == 403


def test_access_token_cannot_be_used_to_refresh(client, db):
    u = _user(db)
    client.cookies.set("refresh_token", create_access_token(u.id, u.role))
    assert client.post("/auth/refresh").status_code == 401


def test_public_researcher_pages_do_not_expose_email(client, db):
    u = _user(db, email="ada@example.com", slug="ada")
    for url in (f"/researcher/public/slug/ada", f"/researcher/public/id/{u.id}"):
        r = client.get(url)
        assert r.status_code == 200, (url, r.text)
        assert "ada@example.com" not in r.text, url
        assert "email" not in r.json() or r.json()["email"] is None


def test_contact_by_recipient_id_works(client, db):
    u = _user(db)
    r = client.post("/contact/send", json={"name": "Bob", "email": "bob@example.org", "message": "Bonjour", "recipient_id": u.id})
    assert r.status_code == 201, r.text


def test_contact_requires_a_recipient(client, db):
    r = client.post("/contact/send", json={"name": "Bob", "email": "bob@example.org", "message": "Bonjour"})
    assert r.status_code == 422


def test_contact_message_length_is_limited(client, db):
    u = _user(db)
    r = client.post("/contact/send", json={"name": "Bob", "email": "bob@example.org", "message": "x" * 5001, "recipient_id": u.id})
    assert r.status_code == 422


def test_contact_does_not_deliver_to_inactive_researcher(client, db):
    u = _user(db, status="inactive", is_active=False)
    r = client.post("/contact/send", json={"name": "Bob", "email": "bob@example.org", "message": "Bonjour", "recipient_id": u.id})
    assert r.status_code == 404


def test_refresh_works_for_active_account(client, db):
    from datetime import datetime, timezone
    from models.refresh_token import RefreshToken
    u = _user(db)
    rt = create_refresh_token(u.id, u.role)
    db.add(RefreshToken(user_id=u.id, token=rt, expires_at=datetime.now(timezone.utc) + timedelta(days=1), revoked=False))
    db.commit()
    client.cookies.set("refresh_token", rt)
    r = client.post("/auth/refresh")
    assert r.status_code == 200, r.text
    assert "access_token" in r.json()


def test_refresh_refused_when_expired(client, db):
    from datetime import datetime, timezone
    from models.refresh_token import RefreshToken
    u = _user(db)
    rt = create_refresh_token(u.id, u.role)
    db.add(RefreshToken(user_id=u.id, token=rt, expires_at=datetime.now(timezone.utc) - timedelta(days=1), revoked=False))
    db.commit()
    client.cookies.set("refresh_token", rt)
    assert client.post("/auth/refresh").status_code == 401
