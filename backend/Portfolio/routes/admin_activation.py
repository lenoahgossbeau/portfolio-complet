from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models.user import User
from auth.jwt import create_activation_token, FRONTEND_URL
from pydantic import BaseModel
from email_service import send_activation_email_brevo
from auth.dependencies import get_current_admin

router = APIRouter(prefix="/admin/users", tags=["Admin Activation"])

class EmailRequest(BaseModel):
    email: str
    language: str = "fr"

@router.post("/activation-link")
def get_activation_link(
    payload: EmailRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé")

    token = create_activation_token(user.email)
    link = f"{FRONTEND_URL}/auth/activate?token={token}"
    
    # Utilisation de Brevo (au lieu de Resend)
    email_sent = send_activation_email_brevo(
        payload.email,
        link,
        getattr(user, 'first_name', ''),
        payload.language
    )
    
    # Le lien n'est jamais renvoyé dans la réponse : il part uniquement par e-mail.
    return {
        "email_sent": email_sent,
        "message": "Email d'activation envoyé" if email_sent else "Erreur d'envoi"
    }