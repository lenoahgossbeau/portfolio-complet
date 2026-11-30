from datetime import datetime, timedelta
from typing import Optional
import os

from jose import JWTError, jwt
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from datetime import timezone


from database import get_db
from models.user import User

# ======================
# CONFIG JWT (ENV)
# ======================
def _is_production() -> bool:
    """Vrai sur Render ou quand ENV vaut production/prod."""
    return bool(os.getenv("RENDER")) or os.getenv("ENV", "local").lower() in ("production", "prod")


def get_required_secret(name: str) -> str:
    """Lit un secret dans l'environnement.

    En production, il est obligatoire : on refuse de démarrer plutôt que d'utiliser
    une valeur connue de tous. En développement ou en test, on génère une clé
    aléatoire pour le processus (les sessions sont perdues au redémarrage).
    """
    value = os.getenv(name)
    if value:
        return value
    if _is_production():
        raise RuntimeError(f"{name} doit être défini en production.")
    import secrets
    return secrets.token_urlsafe(48)


SECRET_KEY = get_required_secret("SECRET_KEY")
# Cookies : Secure par défaut en production, désactivable explicitement pour le HTTP local.
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true" if _is_production() else "false").lower() == "true"
# URL publique du frontend, utilisée dans les liens envoyés par e-mail.
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 15))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", 7))

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# ======================
# CRÉATION ACCESS TOKEN
# ======================
def create_access_token(user_id: int, role: str, expires_delta: Optional[timedelta] = None) -> str:
    """Crée un JWT access token avec l'ID utilisateur et son rôle"""
    expire = datetime.now(timezone.utc) + (
        expires_delta if expires_delta else timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {
        "sub": str(user_id),   # ⚠️ ID utilisateur
        "role": role,          # ⚠️ rôle ajouté
        "type": "access",
        "exp": expire
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

# ======================
# CRÉATION REFRESH TOKEN
# ======================
def create_refresh_token(user_id: int, role: str, expires_delta: Optional[timedelta] = None) -> str:
    """Crée un JWT refresh token avec l'ID utilisateur et son rôle"""
    expire = datetime.now(timezone.utc) + (
        expires_delta if expires_delta else timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    )
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "refresh",
        "exp": expire
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def is_account_usable(user: User) -> bool:
    """Un compte peut s'authentifier seulement s'il est activé et actif (même règle que le login)."""
    return user.status == "active" and bool(user.is_active)


def _user_id_from_access_payload(payload: dict) -> Optional[int]:
    """Extrait l'id d'un jeton d'accès, ou None si ce n'en est pas un.

    Les jetons de renouvellement et d'activation ne donnent jamais accès à l'API.
    (Les anciens jetons sans champ « type » restent acceptés le temps qu'ils expirent.)
    """
    if payload.get("type") not in (None, "access"):
        return None
    sub = payload.get("sub")
    if sub is None:
        return None
    try:
        return int(sub)
    except (TypeError, ValueError):
        return None

# ======================
# USER OBLIGATOIRE (API protégée)
# ======================
def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:
    """Récupère l'utilisateur courant à partir du JWT"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token invalide ou expiré ❌",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise credentials_exception

    user_id = _user_id_from_access_payload(payload)
    if user_id is None:
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not is_account_usable(user):
        raise credentials_exception

    return user

# ======================
# USER OPTIONNEL (pages publiques)
# ======================
def get_current_user_optional(
    request: Request,
    db: Session = Depends(get_db)
):
    """Récupère l'utilisateur courant si un token est présent dans les cookies"""
    token = request.cookies.get("access_token")
    if not token:
        return None

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None

    user_id = _user_id_from_access_payload(payload)
    if user_id is None:
        return None

    user = db.query(User).filter(User.id == user_id).first()
    return user if user and is_account_usable(user) else None

# ======================
# DÉCODAGE SIMPLE
# ======================
def decode_access_token(token: str) -> Optional[dict]:
    """Décodage brut du JWT pour inspection"""
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None

# ======================
# TOKEN D'ACTIVATION (24h)
# ======================
def create_activation_token(email: str) -> str:
    """
    Génère un token JWT valable 24h pour activer un compte chercheur.
    """
    expire = datetime.now(timezone.utc) + timedelta(hours=24)
    to_encode = {"sub": email, "type": "activation", "exp": expire}
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)