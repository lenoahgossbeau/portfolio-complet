"""Contrôle du propriétaire : qui a le droit de modifier le contenu d'un profil."""
from fastapi import HTTPException
from sqlalchemy.orm import Session

from models.profile import Profile
from models.user import User

ADMIN_ROLES = ("admin", "super_admin")


def ensure_can_edit_profile(db: Session, user: User, profile_id: int) -> Profile:
    """Autorise un administrateur, ou le chercheur propriétaire du profil.

    Lève 404 si le profil n'existe pas et 403 si l'utilisateur n'en est pas le propriétaire.
    """
    profile = db.query(Profile).filter(Profile.id == profile_id).first()
    if profile is None:
        raise HTTPException(status_code=404, detail="Profil introuvable")
    if user.role in ADMIN_ROLES or profile.user_id == user.id:
        return profile
    raise HTTPException(status_code=403, detail="Vous ne pouvez modifier que votre propre profil")
