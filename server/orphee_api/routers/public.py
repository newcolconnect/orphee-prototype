"""ORPHÉE — vérification publique (sans authentification).

Un tiers (héritier, juge, notaire tiers) peut vérifier l'engagement, le budget
restant et le certificat d'effacement sans jamais accéder au contenu.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from .. import models, protocol, schemas
from ..db import get_db

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/capsules/{capsule_id}", response_model=schemas.PublicVerifyOut)
def verify(capsule_id: str, db: OrmSession = Depends(get_db)):
    cap = db.get(models.Capsule, capsule_id)
    if cap is None:
        raise HTTPException(status_code=404, detail="capsule inconnue")
    return schemas.PublicVerifyOut(
        capsule_id=cap.id,
        commitment=cap.commitment,
        root=cap.root,
        status=cap.status,
        tokens_left=protocol.tokens_left(cap),
        n_tokens=cap.n_tokens,
        queries_answered=len(cap.queries),
        erased=cap.status == "closed" and bool(cap.certificate),
    )


@router.get("/capsules/{capsule_id}/certificate", response_model=schemas.CertificateOut)
def certificate(capsule_id: str, db: OrmSession = Depends(get_db)):
    cap = db.get(models.Capsule, capsule_id)
    if cap is None or not cap.certificate:
        raise HTTPException(status_code=404, detail="aucun certificat public")
    c = cap.certificate
    return schemas.CertificateOut(
        commitment=cap.commitment, root=cap.root,
        queries_answered=c.queries_answered, fragments_destroyed=c.fragments_destroyed,
        attestation=c.attestation, payload=c.payload,
        created_at=protocol.iso_utc(c.created_at),
    )


@router.get("/health")
def health(db: OrmSession = Depends(get_db)):
    try:
        db.execute(select(models.Firm).limit(1))
        return {"status": "ok"}
    except Exception:
        raise HTTPException(status_code=503, detail="base indisponible")
