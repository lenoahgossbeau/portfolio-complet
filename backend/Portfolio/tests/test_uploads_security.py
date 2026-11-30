"""Envoi de fichiers : on vérifie le contenu réel, pas le type annoncé par le client."""
import os

import pytest

from auth.jwt import create_access_token
from models.profile import Profile
from models.user import User

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
PDF = b"%PDF-1.4\n" + b"0" * 32
SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
HTML = b"<html><script>alert(1)</script></html>"

IMAGE_ENDPOINTS = ["/publications/upload-image", "/projects/upload-image", "/profiles/upload-photo"]


@pytest.fixture
def researcher(db, tmp_path, monkeypatch):
    u = User(email="r@example.com", password="x", role="researcher", status="active", is_active=True)
    db.add(u)
    db.commit()
    db.refresh(u)
    db.add(Profile(user_id=u.id, first_name="A", last_name="B", grade="MC"))
    db.commit()
    # Les fichiers vont dans un dossier temporaire, pas dans uploads/
    import routes.cv as cv, routes.profile as pr, routes.project as pj, routes.publication as pb
    monkeypatch.setattr(cv, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(pr, "PHOTO_UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(pj, "PROJECT_UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(pb, "PUBLICATION_UPLOAD_DIR", str(tmp_path))
    token = create_access_token(user_id=u.id, role=u.role)
    return {"Authorization": f"Bearer {token}"}, tmp_path


def _send(client, url, headers, name, content, ctype):
    return client.post(url, headers=headers, files={"file": (name, content, ctype)})


@pytest.mark.parametrize("url", IMAGE_ENDPOINTS)
def test_svg_disguised_as_png_is_rejected(client, researcher, url):
    h, _ = researcher
    assert _send(client, url, h, "x.png", SVG, "image/png").status_code == 400


@pytest.mark.parametrize("url", IMAGE_ENDPOINTS)
def test_html_disguised_as_image_is_rejected(client, researcher, url):
    h, _ = researcher
    assert _send(client, url, h, "x.jpg", HTML, "image/jpeg").status_code == 400


@pytest.mark.parametrize("url", IMAGE_ENDPOINTS)
def test_real_png_is_accepted_and_extension_is_forced(client, researcher, url):
    h, folder = researcher
    r = _send(client, url, h, "evil.html", PNG, "text/html")
    assert r.status_code == 200, r.text
    names = os.listdir(folder)
    assert len(names) == 1 and names[0].endswith(".png")


@pytest.mark.parametrize("url", IMAGE_ENDPOINTS)
def test_real_jpeg_is_accepted(client, researcher, url):
    h, folder = researcher
    assert _send(client, url, h, "photo.JPEG", JPG, "image/jpeg").status_code == 200
    assert os.listdir(folder)[0].endswith(".jpg")


@pytest.mark.parametrize("url", IMAGE_ENDPOINTS)
def test_oversized_image_is_rejected(client, researcher, url):
    h, _ = researcher
    big = PNG + b"\x00" * (6 * 1024 * 1024)
    assert _send(client, url, h, "big.png", big, "image/png").status_code == 400


@pytest.mark.parametrize("url", IMAGE_ENDPOINTS)
def test_anonymous_cannot_upload(client, url):
    assert client.post(url, files={"file": ("x.png", PNG, "image/png")}).status_code == 401


def test_cv_must_be_a_real_pdf(client, researcher):
    h, _ = researcher
    assert _send(client, "/cv/upload-cv", h, "cv.pdf", HTML, "application/pdf").status_code == 400


def test_cv_with_uppercase_extension_is_accepted(client, researcher):
    h, folder = researcher
    r = _send(client, "/cv/upload-cv", h, "CV.PDF", PDF, "application/pdf")
    assert r.status_code == 200, r.text
    assert os.listdir(folder)[0].endswith(".pdf")


def test_two_uploads_in_same_second_do_not_overwrite(client, researcher):
    h, folder = researcher
    for _ in range(2):
        assert _send(client, "/projects/upload-image", h, "a.png", PNG, "image/png").status_code == 200
    assert len(os.listdir(folder)) == 2
