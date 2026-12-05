"""ORPHÉE — clients d'un cabinet et capsules associées."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session as OrmSession

from .. import models, protocol, schemas
from ..config import settings
from ..db import get_db
from .auth import current_firm

router = APIRouter(prefix="/api", tags=["clients"])


def _client_or_404(db: OrmSession, firm: models.Firm, client_id: str) -> models.Client:
    c = db.get(models.Client, client_id)
    if c is None or c.firm_id != firm.id:
        raise HTTPException(status_code=404, detail="client introuvable")
    return c


def _client_out(c: models.Client) -> schemas.ClientOut:
    cap = c.capsule
    return schemas.ClientOut(
        id=c.id, name=c.name, created_at=protocol.iso_utc(c.created_at),
        status=cap.status if cap else "draft",
        tokens_left=protocol.tokens_left(cap) if cap else None,
        tokens_total=cap.n_tokens if cap else None,
    )


@router.get("/clients", response_model=list[schemas.ClientOut])
def list_clients(firm: models.Firm = Depends(current_firm), db: OrmSession = Depends(get_db)):
    rows = db.scalars(
        select(models.Client).where(models.Client.firm_id == firm.id)
        .order_by(models.Client.created_at.desc())
    ).all()
    return [_client_out(c) for c in rows]


@router.post("/clients", response_model=schemas.ClientOut, status_code=201)
def create_client(body: schemas.ClientIn,
                  firm: models.Firm = Depends(current_firm),
                  db: OrmSession = Depends(get_db)):
    count = db.scalar(
        select(func.count()).select_from(models.Client)
        .where(models.Client.firm_id == firm.id)
    )
    if count >= settings.max_clients_per_firm:
        raise HTTPException(status_code=429, detail="quota de dossiers atteint")
    c = models.Client(firm_id=firm.id, name=body.name)
    db.add(c)
    db.flush()
    if body.life_text:
        protocol.seal_capsule(db, c, body.life_text, body.n_tokens)
    db.add(models.AuditEvent(firm_id=firm.id, kind="client_created", detail=c.name))
    db.commit()
    db.refresh(c)
    return _client_out(c)


@router.get("/clients/{client_id}", response_model=schemas.ClientOut)
def get_client(client_id: str,
               firm: models.Firm = Depends(current_firm),
               db: OrmSession = Depends(get_db)):
    return _client_out(_client_or_404(db, firm, client_id))


@router.delete("/clients/{client_id}", status_code=204)
def delete_client(client_id: str,
                  firm: models.Firm = Depends(current_firm),
                  db: OrmSession = Depends(get_db)):
    c = _client_or_404(db, firm, client_id)
    db.delete(c)
    db.add(models.AuditEvent(firm_id=firm.id, kind="client_deleted", detail=c.name))
    db.commit()
    return None
