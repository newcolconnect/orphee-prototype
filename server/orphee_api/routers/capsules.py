"""ORPHÉE — cycle de vie des capsules."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from .. import models, protocol, schemas
from ..db import get_db
from .auth import current_firm

router = APIRouter(prefix="/api", tags=["capsules"])


def _capsule_of(db: OrmSession, firm: models.Firm, client_id: str) -> models.Capsule:
    client = db.get(models.Client, client_id)
    if client is None or client.firm_id != firm.id:
        raise HTTPException(status_code=404, detail="client introuvable")
    if client.capsule is None:
        raise HTTPException(status_code=409, detail="aucune capsule scellée pour ce client")
    return client.capsule


@router.post("/clients/{client_id}/seal", response_model=schemas.SealOut, status_code=201)
def seal(client_id: str, body: schemas.ClientIn,
         firm: models.Firm = Depends(current_firm),
         db: OrmSession = Depends(get_db)):
    client = db.get(models.Client, client_id)
    if client is None or client.firm_id != firm.id:
        raise HTTPException(status_code=404, detail="client introuvable")
    if client.capsule is not None:
        raise HTTPException(status_code=409, detail="capsule déjà scellée")
    if not body.life_text or len(body.life_text.strip()) < 40:
        raise HTTPException(status_code=422, detail="texte de vie trop court")
    cap = protocol.seal_capsule(db, client, body.life_text, body.n_tokens)
    db.add(models.AuditEvent(firm_id=firm.id, capsule_id=cap.id, kind="seal",
                             detail=f"N={cap.n_tokens} k={cap.k_threshold} n={cap.n_fragments}"))
    db.commit()
    return schemas.SealOut(
        capsule_id=cap.id, commitment=cap.commitment, root=cap.root,
        n_tokens=cap.n_tokens, k_threshold=cap.k_threshold,
        n_fragments=cap.n_fragments, quorum_m=cap.quorum_m, status=cap.status,
    )


@router.get("/clients/{client_id}/capsule", response_model=schemas.CapsuleStateOut)
def state(client_id: str,
          firm: models.Firm = Depends(current_firm),
          db: OrmSession = Depends(get_db)):
    cap = _capsule_of(db, firm, client_id)
    return _state_out(cap)


def _state_out(cap: models.Capsule) -> schemas.CapsuleStateOut:
    cert = None
    if cap.certificate:
        cert = {
            "queries_answered": cap.certificate.queries_answered,
            "fragments_destroyed": cap.certificate.fragments_destroyed,
            "attestation": cap.certificate.attestation,
            "payload": cap.certificate.payload,
            "created_at": protocol.iso_utc(cap.certificate.created_at),
        }
    return schemas.CapsuleStateOut(
        capsule_id=cap.id, commitment=cap.commitment, root=cap.root,
        status=cap.status, cancelled=bool(cap.cancelled),
        veto_ends_at=protocol.iso_utc(cap.veto_ends_at),
        n_tokens=cap.n_tokens, tokens_left=protocol.tokens_left(cap),
        k_threshold=cap.k_threshold, n_fragments=cap.n_fragments,
        quorum_m=cap.quorum_m, attestations=len(cap.attestations),
        queries=[
            schemas.QueryOut(index=q.idx, question_hash=q.question_hash, answer=q.answer,
                             excerpts=json.loads(q.excerpts or "[]"),
                             token=q.token, signature=q.signature,
                             created_at=protocol.iso_utc(q.created_at))
            for q in sorted(cap.queries, key=lambda x: x.idx)
        ],
        certificate=cert,
    )


@router.post("/clients/{client_id}/attestation-requests",
             response_model=schemas.AttestationRequestOut, status_code=201)
def create_attestation_request(client_id: str, body: schemas.AttestIn,
                               firm: models.Firm = Depends(current_firm),
                               db: OrmSession = Depends(get_db)):
    """Le cabinet adresse une demande nominative à un notaire enregistré."""
    cap = _capsule_of(db, firm, client_id)
    notary = db.scalar(
        select(models.Notary).where(models.Notary.email == body.notary_email.lower())
    )
    if notary is None:
        raise HTTPException(status_code=404, detail="notaire inconnu")
    if notary.status != "active":
        raise HTTPException(status_code=403, detail="notaire suspendu")
    try:
        req = protocol.request_attestation(db, cap, notary, firm.id, body.epoch)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    db.add(models.AuditEvent(firm_id=firm.id, capsule_id=cap.id,
                             kind="attestation_requested", detail=notary.email))
    db.commit()
    db.refresh(req)
    return schemas.AttestationRequestOut(
        id=req.id, notary_email=notary.email, notary_name=notary.name,
        status=req.status, epoch=req.epoch,
        created_at=req.created_at.isoformat(),
        signed_at=req.signed_at.isoformat() if req.signed_at else None,
    )


@router.get("/clients/{client_id}/attestation-requests",
            response_model=list[schemas.AttestationRequestOut])
def list_attestation_requests(client_id: str,
                              firm: models.Firm = Depends(current_firm),
                              db: OrmSession = Depends(get_db)):
    cap = _capsule_of(db, firm, client_id)
    rows = db.scalars(
        select(models.AttestationRequest)
        .where(models.AttestationRequest.capsule_id == cap.id)
        .order_by(models.AttestationRequest.created_at)
    ).all()
    out = []
    for r in rows:
        notary = db.get(models.Notary, r.notary_id)
        out.append(schemas.AttestationRequestOut(
            id=r.id, notary_email=notary.email if notary else "",
            notary_name=notary.name if notary else "",
            status=r.status, epoch=r.epoch,
            created_at=r.created_at.isoformat(),
            signed_at=r.signed_at.isoformat() if r.signed_at else None,
        ))
    return out


@router.post("/clients/{client_id}/open", response_model=schemas.CapsuleStateOut)
def open_capsule(client_id: str,
                 firm: models.Firm = Depends(current_firm),
                 db: OrmSession = Depends(get_db)):
    cap = _capsule_of(db, firm, client_id)
    try:
        protocol.open_capsule(db, cap)
    except ValueError as e:
        if "veto" in str(e):
            # en démo, le délai de veto est de quelques secondes : on le laisse passer
            raise HTTPException(status_code=409, detail=str(e))
        raise HTTPException(status_code=409, detail=str(e))
    db.add(models.AuditEvent(firm_id=firm.id, capsule_id=cap.id, kind="open", detail=""))
    db.commit()
    db.refresh(cap)
    return _state_out(cap)


@router.post("/clients/{client_id}/proof-of-life", response_model=schemas.CapsuleStateOut)
def proof_of_life(client_id: str,
                  firm: models.Firm = Depends(current_firm),
                  db: OrmSession = Depends(get_db)):
    cap = _capsule_of(db, firm, client_id)
    protocol.proof_of_life(db, cap)
    db.commit()
    db.refresh(cap)
    return _state_out(cap)


@router.post("/clients/{client_id}/ask", response_model=schemas.AskOut)
def ask(client_id: str, body: schemas.AskIn,
        firm: models.Firm = Depends(current_firm),
        db: OrmSession = Depends(get_db)):
    cap = _capsule_of(db, firm, client_id)
    try:
        q = protocol.ask(db, cap, body.question, firm.id)
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e))
    db.commit()
    if q is None:
        return schemas.AskOut(
            answered=False, tokens_left=protocol.tokens_left(cap),
            reason="aucun passage du texte scellé ne correspond — aucun jeton brûlé",
        )
    return schemas.AskOut(
        answered=True, tokens_left=protocol.tokens_left(cap),
        query=schemas.QueryOut(
            index=q.idx, question_hash=q.question_hash, answer=q.answer,
            excerpts=json.loads(q.excerpts or "[]"),
            token=q.token, signature=q.signature,
            created_at=protocol.iso_utc(q.created_at),
        ),
    )


@router.post("/clients/{client_id}/close", response_model=schemas.CapsuleStateOut)
def close(client_id: str,
          firm: models.Firm = Depends(current_firm),
          db: OrmSession = Depends(get_db)):
    cap = _capsule_of(db, firm, client_id)
    protocol.close_capsule(db, cap)
    db.add(models.AuditEvent(firm_id=firm.id, capsule_id=cap.id, kind="close", detail="manuel"))
    db.commit()
    db.refresh(cap)
    return _state_out(cap)


@router.get("/clients/{client_id}/certificate", response_model=schemas.CertificateOut)
def certificate(client_id: str,
                firm: models.Firm = Depends(current_firm),
                db: OrmSession = Depends(get_db)):
    cap = _capsule_of(db, firm, client_id)
    if not cap.certificate:
        raise HTTPException(status_code=404, detail="aucun certificat : capsule non fermée")
    c = cap.certificate
    return schemas.CertificateOut(
        commitment=cap.commitment, root=cap.root,
        queries_answered=c.queries_answered, fragments_destroyed=c.fragments_destroyed,
        attestation=c.attestation, payload=c.payload,
        created_at=protocol.iso_utc(c.created_at),
    )


@router.get("/clients/{client_id}/audit")
def audit(client_id: str,
          firm: models.Firm = Depends(current_firm),
          db: OrmSession = Depends(get_db)):
    cap = _capsule_of(db, firm, client_id)
    events = [e for e in db.query(models.AuditEvent)
              .filter(models.AuditEvent.capsule_id == cap.id)
              .order_by(models.AuditEvent.id).all()]
    return [{"kind": e.kind, "detail": e.detail, "at": e.created_at.isoformat()}
            for e in events]
