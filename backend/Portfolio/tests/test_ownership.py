"""Distinctions et médias : authentification et contrôle du propriétaire."""
import pytest

from auth.jwt import create_access_token
from models.profile import Profile
from models.user import User


def _user(db, email, role="researcher"):
    u = User(email=email, password="x", role=role, status="active", is_active=True)
    db.add(u)
    db.commit()
    db.refresh(u)
    p = Profile(user_id=u.id, first_name="A", last_name="B", grade="MC")
    db.add(p)
    db.commit()
    db.refresh(p)
    token = create_access_token(user_id=u.id, role=u.role)
    return u, p, {"Authorization": f"Bearer {token}"}


@pytest.fixture
def people(db):
    return {
        "alice": _user(db, "alice@example.com"),
        "bob": _user(db, "bob@example.com"),
        "admin": _user(db, "boss@example.com", role="admin"),
    }


DIST = lambda pid: {"profile_id": pid, "year": 2024, "title": "Prix", "description": "d"}
MEDIA = lambda pid: {"profile_id": pid, "name": "Video", "url": "https://example.com/v"}
CASES = [("/distinctions/", DIST), ("/media/", MEDIA)]


@pytest.mark.parametrize("base,make", CASES)
def test_anonymous_cannot_write(client, people, base, make):
    _, alice_profile, alice_h = people["alice"]
    created = client.post(base, json=make(alice_profile.id), headers=alice_h).json()
    assert client.post(base, json=make(alice_profile.id)).status_code == 401
    assert client.put(f"{base}{created['id']}", json={"title": "x", "name": "x"}).status_code == 401
    assert client.delete(f"{base}{created['id']}").status_code == 401


@pytest.mark.parametrize("base,make", CASES)
def test_owner_can_create_update_delete(client, people, base, make):
    _, p, h = people["alice"]
    r = client.post(base, json=make(p.id), headers=h)
    assert r.status_code == 200, r.text
    item_id = r.json()["id"]
    field = "title" if "distinction" in base else "name"
    assert client.put(f"{base}{item_id}", json={field: "Nouveau"}, headers=h).status_code == 200
    assert client.delete(f"{base}{item_id}", headers=h).status_code == 200


@pytest.mark.parametrize("base,make", CASES)
def test_other_researcher_cannot_touch_my_content(client, people, base, make):
    _, alice_p, alice_h = people["alice"]
    _, _, bob_h = people["bob"]
    item_id = client.post(base, json=make(alice_p.id), headers=alice_h).json()["id"]
    field = "title" if "distinction" in base else "name"
    assert client.post(base, json=make(alice_p.id), headers=bob_h).status_code == 403
    assert client.put(f"{base}{item_id}", json={field: "Piraté"}, headers=bob_h).status_code == 403
    assert client.delete(f"{base}{item_id}", headers=bob_h).status_code == 403
    assert client.get(f"{base}{item_id}").status_code == 200  # toujours là


@pytest.mark.parametrize("base,make", CASES)
def test_cannot_move_content_to_someone_elses_profile(client, people, base, make):
    _, alice_p, alice_h = people["alice"]
    _, bob_p, _ = people["bob"]
    item_id = client.post(base, json=make(alice_p.id), headers=alice_h).json()["id"]
    r = client.put(f"{base}{item_id}", json={"profile_id": bob_p.id}, headers=alice_h)
    assert r.status_code == 403


@pytest.mark.parametrize("base,make", CASES)
def test_admin_can_manage_any_profile(client, people, base, make):
    _, alice_p, _ = people["alice"]
    _, _, admin_h = people["admin"]
    r = client.post(base, json=make(alice_p.id), headers=admin_h)
    assert r.status_code == 200
    assert client.delete(f"{base}{r.json()['id']}", headers=admin_h).status_code == 200


@pytest.mark.parametrize("base,make", CASES)
def test_public_can_still_read(client, people, base, make):
    _, p, h = people["alice"]
    client.post(base, json=make(p.id), headers=h)
    assert client.get(base).status_code == 200


@pytest.mark.parametrize("base,make", CASES)
def test_unknown_profile_is_404(client, people, base, make):
    _, _, h = people["alice"]
    assert client.post(base, json=make(99999), headers=h).status_code == 404
