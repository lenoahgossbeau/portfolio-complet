"""Contrôle des fichiers envoyés : on regarde le contenu réel, pas ce que le client déclare.

Le type MIME et l'extension viennent du navigateur : un attaquant peut envoyer un fichier
HTML ou SVG en le déclarant « image/png ». On lit donc les premiers octets du fichier
(« signature ») et c'est le serveur qui choisit l'extension.
"""
from typing import Optional

from fastapi import HTTPException, UploadFile

IMAGE_MAX_BYTES = 5 * 1024 * 1024
PHOTO_MAX_BYTES = 2 * 1024 * 1024
PDF_MAX_BYTES = 5 * 1024 * 1024


def detect_image_extension(head: bytes) -> Optional[str]:
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def _size(file: UploadFile) -> int:
    file.file.seek(0, 2)
    size = file.file.tell()
    file.file.seek(0)
    return size


def validated_image_extension(file: UploadFile, max_bytes: int = IMAGE_MAX_BYTES) -> str:
    """Retourne l'extension sûre (jpg, png, gif, webp) ou lève une erreur 400."""
    if _size(file) > max_bytes:
        raise HTTPException(status_code=400, detail=f"Image trop volumineuse (maximum {max_bytes // (1024 * 1024)} Mo).")
    head = file.file.read(16)
    file.file.seek(0)
    ext = detect_image_extension(head)
    if ext is None:
        raise HTTPException(status_code=400, detail="Format non accepté : JPEG, PNG, GIF ou WebP uniquement.")
    return ext


def validate_pdf(file: UploadFile, max_bytes: int = PDF_MAX_BYTES) -> None:
    """Vérifie qu'il s'agit bien d'un PDF (signature %PDF-) de taille raisonnable."""
    if _size(file) > max_bytes:
        raise HTTPException(status_code=400, detail=f"Le fichier ne doit pas dépasser {max_bytes // (1024 * 1024)} Mo.")
    head = file.file.read(5)
    file.file.seek(0)
    if head != b"%PDF-":
        raise HTTPException(status_code=400, detail="Seuls les fichiers PDF sont acceptés.")
