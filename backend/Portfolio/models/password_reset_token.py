from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from database import Base


class PasswordResetToken(Base):
    """Jeton de réinitialisation de mot de passe.

    Seul le hash SHA-256 du jeton est stocké : la base ne contient jamais le jeton
    qui part par e-mail, donc une fuite de la base ne permet pas de réinitialiser un compte.
    """
    __tablename__ = "password_reset_tokens"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = Column(String(64), unique=True, nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime, nullable=True)
