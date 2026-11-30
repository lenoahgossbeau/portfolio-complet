# routes/distinctions.py

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from database import get_db
from auth.jwt import get_current_user
from auth.ownership import ensure_can_edit_profile
from models.user import User
from models.distinction import Distinction
from schemas.distinction import (
    DistinctionCreate,
    DistinctionRead,
    DistinctionUpdate,
)

router = APIRouter(
    prefix="/distinctions",
    tags=["Distinctions"],
)


@router.post("/", response_model=DistinctionRead)
def create_distinction(
    distinction: DistinctionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_can_edit_profile(db, current_user, distinction.profile_id)
    new_distinction = Distinction(
        **distinction.model_dump()
    )

    db.add(new_distinction)
    db.commit()
    db.refresh(new_distinction)

    return new_distinction


@router.get("/", response_model=List[DistinctionRead])
def read_all_distinctions(
    db: Session = Depends(get_db),
):
    return db.query(Distinction).all()


@router.get("/{id}", response_model=DistinctionRead)
def read_distinction(
    id: int,
    db: Session = Depends(get_db),
):
    db_distinction = (
        db.query(Distinction)
        .filter(Distinction.id == id)
        .first()
    )

    if not db_distinction:
        raise HTTPException(
            status_code=404,
            detail="Distinction non trouvée",
        )

    return db_distinction


@router.put("/{id}", response_model=DistinctionRead)
def update_distinction(
    id: int,
    distinction: DistinctionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db_distinction = (
        db.query(Distinction)
        .filter(Distinction.id == id)
        .first()
    )

    if not db_distinction:
        raise HTTPException(
            status_code=404,
            detail="Distinction non trouvée",
        )

    ensure_can_edit_profile(db, current_user, db_distinction.profile_id)
    update_data = distinction.model_dump(
        exclude_unset=True
    )
    # Déplacer une distinction vers un autre profil exige aussi d'en être propriétaire.
    if update_data.get("profile_id") is not None:
        ensure_can_edit_profile(db, current_user, update_data["profile_id"])

    for key, value in update_data.items():
        setattr(db_distinction, key, value)

    db.commit()
    db.refresh(db_distinction)

    return db_distinction


@router.delete("/{id}")
def delete_distinction(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db_distinction = (
        db.query(Distinction)
        .filter(Distinction.id == id)
        .first()
    )

    if not db_distinction:
        raise HTTPException(
            status_code=404,
            detail="Distinction non trouvée",
        )

    ensure_can_edit_profile(db, current_user, db_distinction.profile_id)
    db.delete(db_distinction)
    db.commit()

    return {
        "message": "Distinction supprimée"
    }
