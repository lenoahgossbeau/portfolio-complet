from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Optional
from pydantic import BaseModel, EmailStr, Field
from database import get_db
from models.contact_message import ContactMessage
from models.user import User

router = APIRouter(prefix="/contact", tags=["Contact"])

class ContactForm(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    message: str = Field(min_length=1, max_length=5000)
    # Le formulaire public désigne le chercheur par son id : son e-mail n'est plus exposé.
    # recipient_email reste accepté pour les anciens clients.
    recipient_id: Optional[int] = None
    recipient_email: Optional[EmailStr] = None

@router.post("/send", status_code=201)
def send_contact_message(data: ContactForm, db: Session = Depends(get_db)):
    # Trouver le chercheur destinataire
    if data.recipient_id is None and data.recipient_email is None:
        raise HTTPException(status_code=422, detail="Destinataire manquant")
    query = db.query(User).filter(User.role == "researcher", User.status == "active")
    if data.recipient_id is not None:
        recipient = query.filter(User.id == data.recipient_id).first()
    else:
        recipient = query.filter(User.email == data.recipient_email).first()
    if not recipient:
        raise HTTPException(status_code=404, detail="Chercheur destinataire non trouvé")
    
    new_message = ContactMessage(
        name=data.name,
        email=data.email,
        message=data.message,
        recipient_user_id=recipient.id
    )
    db.add(new_message)
    db.commit()
    return {"message": "Message envoyé avec succès"}