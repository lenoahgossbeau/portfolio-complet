"""Mot de passe oublié : demande de lien, puis choix d'un nouveau mot de passe."""
import hashlib
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from auth.jwt import FRONTEND_URL, is_account_usable
from auth.security import hash_password
from database import get_db
from email_service import send_password_reset_email_brevo
from models.audit import Audit
from models.password_reset_token import PasswordResetToken
from models.refresh_token import RefreshToken
from models.user import User

router = APIRouter(prefix="/auth", tags=["Password reset"])

TOKEN_LIFETIME = timedelta(minutes=30)
MAX_REQUESTS_PER_HOUR = 3
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_BYTES = 72  # limite de bcrypt

# Même réponse que le compte existe ou non : on ne révèle pas qui est inscrit.
GENERIC_RESPONSE = {
    "message": "Si un compte correspond à cette adresse, un e-mail de réinitialisation vient d'être envoyé."
}


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _utcnow() -> datetime:
    # Les colonnes sont sans fuseau horaire : on travaille en UTC « naïf ».
    return datetime.utcnow()


def validate_new_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(status_code=422, detail=f"Le mot de passe doit contenir au moins {MIN_PASSWORD_LENGTH} caractères.")
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise HTTPException(status_code=422, detail="Mot de passe trop long (72 octets maximum).")


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=1, max_length=200)


@router.post("/forgot-password")
def forgot_password(data: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()
    if user is None or not is_account_usable(user):
        return GENERIC_RESPONSE

    now = _utcnow()
    recent = (
        db.query(PasswordResetToken)
        .filter(PasswordResetToken.user_id == user.id, PasswordResetToken.created_at > now - timedelta(hours=1))
        .count()
    )
    if recent >= MAX_REQUESTS_PER_HOUR:
        return GENERIC_RESPONSE  # trop de demandes : on ne renvoie rien, sans le dire

    # Les anciens liens non utilisés deviennent inutilisables.
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None)
    ).update({"used_at": now})

    token = secrets.token_urlsafe(32)
    db.add(PasswordResetToken(user_id=user.id, token_hash=_hash(token), created_at=now, expires_at=now + TOKEN_LIFETIME))
    db.add(Audit(user_id=user.id, user_role=user.role, action_description="Demande de réinitialisation du mot de passe"))
    db.commit()

    first_name = user.profile.first_name if getattr(user, "profile", None) else ""
    send_password_reset_email_brevo(user.email, f"{FRONTEND_URL}/auth/reset-password?token={token}", first_name or "")
    return GENERIC_RESPONSE


@router.post("/reset-password")
def reset_password(data: ResetPasswordRequest, db: Session = Depends(get_db)):
    invalid = HTTPException(status_code=400, detail="Lien invalide ou expiré. Refaites une demande.")

    record = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == _hash(data.token)).first()
    now = _utcnow()
    if record is None or record.used_at is not None or record.expires_at < now:
        raise invalid

    user = db.query(User).filter(User.id == record.user_id).first()
    if user is None or not is_account_usable(user):
        raise invalid

    validate_new_password(data.new_password)

    user.password = hash_password(data.new_password)
    record.used_at = now
    # Toutes les sessions ouvertes sont fermées : un voleur de session perd l'accès.
    db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update({"revoked": True})
    db.add(Audit(user_id=user.id, user_role=user.role, action_description="Mot de passe réinitialisé"))
    db.commit()
    return {"message": "Mot de passe mis à jour. Vous pouvez vous connecter."}
