from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models.audit import Audit
from models.user import User
from auth.jwt import get_current_user

def require_role(*roles):
    """
    Vérifie que l'utilisateur connecté possède un rôle autorisé.
    Exemple :
        @router.get("/admin", dependencies=[Depends(require_role("admin", "super_admin"))])
    """
    def wrapper(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
        if current_user.role not in roles:
            # Trace la tentative d'accès non autorisé (comme get_current_admin).
            db.add(Audit(
                user_id=current_user.id,
                user_role=current_user.role,
                action_description="Tentative d'accès non autorisé à une route réservée : " + ", ".join(roles),
            ))
            db.commit()
            raise HTTPException(status_code=403, detail="Accès interdit ❌")
        return current_user
    return wrapper
