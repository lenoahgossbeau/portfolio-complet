"""Cours : lecture publique, écriture réservée au propriétaire du profil (ou à un administrateur)."""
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
    return p, {"Authorization": f"Bearer {create_access_token(user_id=u.id, role=u.role)}"}


@pytest.fixture
def people(db):
    return {
        "alice": _user(db, "alice-cours@example.com"),
        "bob": _user(db, "bob-cours@example.com"),
        "admin": _user(db, "admin-cours@example.com", role="admin"),
    }


def cours(pid, title="Développement Web"):
    return {"profile_id": pid, "title": title, "description": "FastAPI", "curricula": "Backend"}


def test_anonymous_cannot_write(client, people):
    alice_p, alice_h = people["alice"]
    created = client.post("/cours/", json=cours(alice_p.id), headers=alice_h).json()
    assert client.post("/cours/", json=cours(alice_p.id)).status_code == 401
    assert client.put(f"/cours/{created['id']}", json=cours(alice_p.id, "X")).status_code == 401
    assert client.delete(f"/cours/{created['id']}").status_code == 401


def test_owner_can_create_read_update_delete(client, people):
    p, h = people["alice"]
    r = client.post("/cours/", json=cours(p.id), headers=h)
    assert r.status_code == 200, r.text
    cid = r.json()["id"]
    # Lecture publique
    assert any(c["id"] == cid for c in client.get("/cours/").json())
    assert client.get(f"/cours/{cid}").status_code == 200
    r = client.put(f"/cours/{cid}", json=cours(p.id, "Avancé"), headers=h)
    assert r.status_code == 200 and r.json()["title"] == "Avancé"
    assert client.delete(f"/cours/{cid}", headers=h).json()["message"] == "Cours supprimé"
    assert client.get(f"/cours/{cid}").status_code == 404


def test_other_researcher_cannot_touch_my_courses(client, people):
    alice_p, alice_h = people["alice"]
    bob_p, bob_h = people["bob"]
    cid = client.post("/cours/", json=cours(alice_p.id), headers=alice_h).json()["id"]
    assert client.post("/cours/", json=cours(alice_p.id), headers=bob_h).status_code == 403
    assert client.put(f"/cours/{cid}", json=cours(alice_p.id, "Piraté"), headers=bob_h).status_code == 403
    assert client.delete(f"/cours/{cid}", headers=bob_h).status_code == 403
    assert client.get(f"/cours/{cid}").json()["title"] == "Développement Web"


def test_cannot_move_course_to_someone_elses_profile(client, people):
    alice_p, alice_h = people["alice"]
    bob_p, _ = people["bob"]
    cid = client.post("/cours/", json=cours(alice_p.id), headers=alice_h).json()["id"]
    assert client.put(f"/cours/{cid}", json=cours(bob_p.id), headers=alice_h).status_code == 403


def test_admin_can_manage_any_course(client, people):
    alice_p, alice_h = people["alice"]
    _, admin_h = people["admin"]
    cid = client.post("/cours/", json=cours(alice_p.id), headers=alice_h).json()["id"]
    assert client.put(f"/cours/{cid}", json=cours(alice_p.id, "Admin"), headers=admin_h).status_code == 200
    assert client.delete(f"/cours/{cid}", headers=admin_h).status_code == 200
