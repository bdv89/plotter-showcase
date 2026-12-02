"""Référents endpoints (qui contacter pour de l'aide sur Plotter).

Ouvert à tous (modèle LAN sans auth, cf. api/metrics.py). Consommé par le portail du labo sur
la fiche Plotter : liste des référents + formulaire de self-déclaration.
"""

from core import referents
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()


class ReferentRequest(BaseModel):
    email: str


@router.get("/referents")
def get_referents():
    return {"referents": referents.list_referents()}


@router.post("/referents")
def post_referent(req: ReferentRequest):
    if not referents.is_valid_email(req.email):
        raise HTTPException(status_code=400, detail="Invalid email format")
    return {"referents": referents.add_referent(req.email)}
