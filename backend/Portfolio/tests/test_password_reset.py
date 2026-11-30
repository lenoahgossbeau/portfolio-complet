"""Mot de passe oublié."""
from datetime import datetime, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import pytest

from auth.jwt import create_access_token, create_refresh_token
from auth.security import pwd_context
from models.password_reset_token import PasswordResetToken
from models.profile import Profile
from models.refresh_token import RefreshToken
from models.user import User

SEND = "routes.password_reset.send_password_reset_email_brevo"


@pytest.fixture
def user(db):
    u = User(email="ada@example.com", password=pwd_context.hash("AncienMotDePasse1"), role="researcher",
             status="active", is_active=True)
    db.add(u)
    db.commit()
    db.refresh(u)
    db.add(Profile(user_id=u.id, first_name="Ada", last_name="L", grade="MC"))
    db.commit()
    return u


def _ask(client, email="ada@example.com"):
    """Demande un lien et renvoie (réponse, jeton reçu par e-mail ou None)."""
    with patch(SEND, return_value=True) as send:
        r = client.post("/auth/forgot-password", json={"email": email})
    token = None
    if send.called:
        link = send.call_args[0][1]
        token = parse_qs(urlparse(link).query)["token"][0]
    return r, token


def test_known_and_unknown_email_get_identical_response(client, user):
    r1, t1 = _ask(client, "ada@example.com")
    r2, t2 = _ask(client, "inconnu@example.com")
    assert r1.status_code == r2.status_code == 200
    assert r1.json() == r2.json()
    assert t1 is not None and t2 is None


def test_inactive_account_gets_no_email(client, db, user):
    user.status = "inactive"
    db.commit()
    _, token = _ask(client)
    assert token is None


def test_token_is_stored_hashed_only(client, db, user):
    _, token = _ask(client)
    rows = db.query(PasswordResetToken).all()
    assert len(rows) == 1
    assert token not in rows[0].token_hash and len(rows[0].token_hash) == 64


def test_reset_changes_password_and_token_is_single_use(client, db, user):
    _, token = _ask(client)
    r = client.post("/auth/reset-password", json={"token": token, "new_password": "NouveauMotDePasse2"})
    assert r.status_code == 200, r.text
    db.refresh(user)
    assert pwd_context.verify("NouveauMotDePasse2", user.password)
    assert not pwd_context.verify("AncienMotDePasse1", user.password)
    again = client.post("/auth/reset-password", json={"token": token, "new_password": "EncoreUnAutre3"})
    assert again.status_code == 400


def test_new_request_invalidates_previous_link(client, user):
    _, old = _ask(client)
    _, new = _ask(client)
    assert client.post("/auth/reset-password", json={"token": old, "new_password": "NouveauMotDePasse2"}).status_code == 400
    assert client.post("/auth/reset-password", json={"token": new, "new_password": "NouveauMotDePasse2"}).status_code == 200


def test_expired_token_is_refused(client, db, user):
    _, token = _ask(client)
    row = db.query(PasswordResetToken).first()
    row.expires_at = datetime.utcnow() - timedelta(minutes=1)
    db.commit()
    assert client.post("/auth/reset-password", json={"token": token, "new_password": "NouveauMotDePasse2"}).status_code == 400


def test_garbage_token_is_refused(client, user):
    r = client.post("/auth/reset-password", json={"token": "x" * 43, "new_password": "NouveauMotDePasse2"})
    assert r.status_code == 400


@pytest.mark.parametrize("pw", ["court", "a" * 80])
def test_weak_or_oversized_password_is_refused_and_link_survives(client, user, pw):
    _, token = _ask(client)
    assert client.post("/auth/reset-password", json={"token": token, "new_password": pw}).status_code == 422
    assert client.post("/auth/reset-password", json={"token": token, "new_password": "NouveauMotDePasse2"}).status_code == 200


def test_reset_revokes_all_sessions(client, db, user):
    rt = create_refresh_token(user.id, user.role)
    db.add(RefreshToken(user_id=user.id, token=rt, expires_at=datetime.utcnow() + timedelta(days=1), revoked=False))
    db.commit()
    _, token = _ask(client)
    client.post("/auth/reset-password", json={"token": token, "new_password": "NouveauMotDePasse2"})
    assert db.query(RefreshToken).filter(RefreshToken.user_id == user.id, RefreshToken.revoked == False).count() == 0  # noqa: E712


def test_requests_are_rate_limited_per_account(client, user):
    sent = [(_ask(client)[1] is not None) for _ in range(5)]
    assert sent == [True, True, True, False, False]


def test_change_password_revokes_other_sessions_and_checks_length(client, db, user):
    rt = create_refresh_token(user.id, user.role)
    db.add(RefreshToken(user_id=user.id, token=rt, expires_at=datetime.utcnow() + timedelta(days=1), revoked=False))
    db.commit()
    h = {"Authorization": f"Bearer {create_access_token(user.id, user.role)}"}
    import auth.router as ar
    from unittest.mock import patch as p
    with p.object(ar, "verify_password", return_value=True):
        assert client.put("/auth/change-password", headers=h, json={"current_password": "x", "new_password": "court"}).status_code == 422
        r = client.put("/auth/change-password", headers=h, json={"current_password": "x", "new_password": "NouveauMotDePasse2"})
    assert r.status_code == 200, r.text
    assert db.query(RefreshToken).filter(RefreshToken.user_id == user.id, RefreshToken.revoked == False).count() == 0  # noqa: E712
