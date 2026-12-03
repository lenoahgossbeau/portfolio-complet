"""Limiteur de débit : limite générale, limite des routes d'authentification, adresse IP."""
import pytest


@pytest.fixture(autouse=True)
def _reset(client):
    client.get("/test/reset-rate-limiter")
    yield
    client.get("/test/reset-rate-limiter")


def test_blocks_after_limit_with_clear_message(client, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "20")
    for i in range(20):
        assert client.get(f"/api/test-rate-limiter-{i}").status_code != 429
    r = client.get("/api/test-rate-limiter-21")
    assert r.status_code == 429
    body = r.json()
    assert "trop de requêtes" in body["error"].lower()
    assert "20" in body["message"]
    assert r.headers["Retry-After"] == "60"
    assert r.headers["X-RateLimit-Remaining"] == "0"


def test_default_limit_is_300(client):
    r = client.get("/api/test-headers")
    assert r.headers["X-RateLimit-Limit"] == "300"
    assert int(r.headers["X-RateLimit-Remaining"]) == 299


def test_public_pages_are_never_blocked(client, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "3")
    for _ in range(30):
        assert client.get("/health").status_code != 429


def test_forged_forwarded_for_header_is_ignored_by_default(client, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "5")
    monkeypatch.delenv("TRUSTED_PROXY_HOPS", raising=False)
    codes = [
        client.get(f"/api/test-rate-limiter-{i}", headers={"X-Forwarded-For": f"10.0.0.{i}"}).status_code
        for i in range(8)
    ]
    # Changer l'en-tête à chaque requête ne permet pas de contourner la limite.
    assert codes[:5] == [200] * 5
    assert all(c == 429 for c in codes[5:])


def test_trusted_proxy_uses_address_added_by_proxy(client, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "3")
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")

    def hit(i, forwarded):
        return client.get(f"/api/test-rate-limiter-{i}", headers={"X-Forwarded-For": forwarded}).status_code

    # Le visiteur 1.1.1.1 invente une première adresse différente à chaque fois : ça ne change rien.
    assert [hit(i, f"fake{i}, 1.1.1.1") for i in range(3)] == [200, 200, 200]
    assert hit(4, "fake9, 1.1.1.1") == 429
    # Un autre visiteur a son propre compteur.
    assert hit(5, "fake0, 2.2.2.2") == 200


def test_login_and_forgot_password_have_a_stricter_limit(client, monkeypatch):
    monkeypatch.setenv("AUTH_RATE_LIMIT_PER_MINUTE", "3")
    for _ in range(3):
        r = client.post("/auth/login", json={"email": "nobody@example.com", "password": "wrong-password"})
        assert r.status_code != 429
    assert client.post("/auth/login", json={"email": "nobody@example.com", "password": "x"}).status_code == 429
    # Les autres routes ne sont pas touchées par la limite d'authentification.
    assert client.get("/api/test-headers").status_code == 200


def test_forgot_password_shares_the_auth_limit(client, monkeypatch):
    monkeypatch.setenv("AUTH_RATE_LIMIT_PER_MINUTE", "2")
    codes = [client.post("/auth/forgot-password", json={"email": "nobody@example.com"}).status_code for _ in range(4)]
    assert codes[:2] != [429, 429]
    assert codes[2:] == [429, 429]
