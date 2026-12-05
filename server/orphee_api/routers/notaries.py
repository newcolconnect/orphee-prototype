"""ORPHÉE — identité et signature des notaires.

Un notaire a son propre compte, distinct des cabinets. Il voit les demandes
d'attestation qui lui sont nominativement adressées, jamais le texte scellé,
et signe (ou refuse) chaque demande. Sa clé de signature est générée au
recensement et chiffrée au repos.
"""
from __future__ import annotations

import datetime as dt
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from .. import models, protocol, schemas
from ..config import settings
from ..db import get_db
from ..ratelimit import client_ip, limiter
from ..schemas import NotaryLoginIn, NotaryRegisterIn
from ..security import encrypt, hash_password, new_session_id, parse_session, sign_session, verify_password

router = APIRouter(prefix="/api/notaries", tags=["notaries"])
bearer = HTTPBearer(auto_error=False)


def _limit(key: str, limit: int) -> None:
    allowed, retry = limiter.hit(key, limit, 60)
    if not allowed:
        raise HTTPException(status_code=429, detail="trop de tentatives, réessayez dans une minute",
                            headers={"Retry-After": str(retry)})


def _issue_notary_token(db: OrmSession, notary: models.Notary) -> str:
    sid = new_session_id()
    exp = int(time.time()) + settings.session_ttl_seconds
    db.add(models.Session(
        id=sid, subject_type="notary", subject_id=notary.id,
        expires_at=dt.datetime.fromtimestamp(exp, dt.timezone.utc),
    ))
    db.commit()
    return sign_session(sid, exp)


def current_notary(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: OrmSession = Depends(get_db),
) -> models.Notary:
    if creds is None:
        raise HTTPException(status_code=401, detail="authentification notaire requise")
    parsed = parse_session(creds.credentials)
    if parsed is None:
        raise HTTPException(status_code=401, detail="jeton invalide ou expiré")
    row = db.get(models.Session, parsed[0])
    if row is None or row.subject_type != "notary":
        raise HTTPException(status_code=401, detail="session notaire inconnue")
    notary = db.get(models.Notary, row.subject_id)
    if notary is None:
        raise HTTPException(status_code=401, detail="notaire introuvable")
    if notary.status != "active":
        raise HTTPException(status_code=403, detail="compte notaire suspendu")
    return notary


@router.post("/register", response_model=schemas.NotaryTokenOut, status_code=201)
def register(body: NotaryRegisterIn, request: Request, db: OrmSession = Depends(get_db)):
    _limit("notary-register:ip:" + client_ip(request), settings.auth_rate_per_min)
    email = body.email.lower()
    if db.scalar(select(models.Notary).where(models.Notary.email == email)):
        raise HTTPException(status_code=409, detail="un notaire existe déjà pour cette adresse")
    notary = models.Notary(
        name=body.name, office=body.office, email=email,
        password_hash=hash_password(body.password),
        hmac_key_enc=encrypt(__import__("secrets").token_hex(32), purpose="notary"),
    )
    db.add(notary)
    db.commit()
    db.add(models.AuditEvent(kind="notary_register", detail=email))
    db.commit()
    return schemas.NotaryTokenOut(
        token=_issue_notary_token(db, notary),
        name=notary.name, email=notary.email, office=notary.office,
        status=notary.status,
    )


@router.post("/login", response_model=schemas.NotaryTokenOut)
def login(body: NotaryLoginIn, request: Request, db: OrmSession = Depends(get_db)):
    _limit("notary-login:ip:" + client_ip(request), settings.auth_rate_per_min)
    _limit("notary-login:email:" + body.email.lower(), settings.auth_email_rate_per_min)
    notary = db.scalar(select(models.Notary).where(models.Notary.email == body.email.lower()))
    if notary is None or not verify_password(body.password, notary.password_hash):
        raise HTTPException(status_code=401, detail="adresse ou mot de passe erroné")
    if notary.status != "active":
        raise HTTPException(status_code=403, detail="compte notaire suspendu")
    db.add(models.AuditEvent(kind="notary_login", detail=body.email.lower()))
    db.commit()
    return schemas.NotaryTokenOut(
        token=_issue_notary_token(db, notary),
        name=notary.name, email=notary.email, office=notary.office,
        status=notary.status,
    )


@router.get("/me", response_model=schemas.NotaryOut)
def me(notary: models.Notary = Depends(current_notary)):
    return schemas.NotaryOut(id=notary.id, name=notary.name, office=notary.office,
                             email=notary.email, status=notary.status)


@router.get("/requests", response_model=list[schemas.NotaryRequestOut])
def list_requests(notary: models.Notary = Depends(current_notary),
                  db: OrmSession = Depends(get_db)):
    rows = db.scalars(
        select(models.AttestationRequest)
        .where(models.AttestationRequest.notary_id == notary.id)
        .order_by(models.AttestationRequest.created_at.desc())
    ).all()
    out = []
    for r in rows:
        cap = db.get(models.Capsule, r.capsule_id)
        client = db.get(models.Client, cap.client_id) if cap else None
        firm = db.get(models.Firm, r.firm_id)
        out.append(schemas.NotaryRequestOut(
            id=r.id,
            status=r.status,
            epoch=r.epoch,
            created_at=r.created_at.isoformat(),
            signed_at=r.signed_at.isoformat() if r.signed_at else None,
            emitter=client.name if client else "—",
            firm=firm.name if firm else "—",
            commitment=cap.commitment if cap else "",
            capsule_status=cap.status if cap else "",
        ))
    return out


@router.post("/requests/{request_id}/sign", response_model=schemas.NotaryRequestOut)
def sign(request_id: str,
         notary: models.Notary = Depends(current_notary),
         db: OrmSession = Depends(get_db)):
    req = db.get(models.AttestationRequest, request_id)
    if req is None or req.notary_id != notary.id:
        raise HTTPException(status_code=404, detail="demande introuvable")
    try:
        protocol.sign_attestation(db, req, notary)
    except PermissionError as e:
        db.rollback()
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e))
    db.add(models.AuditEvent(capsule_id=req.capsule_id, kind="notary_sign",
                             detail=notary.email))
    db.commit()
    db.refresh(req)
    cap = db.get(models.Capsule, req.capsule_id)
    client = db.get(models.Client, cap.client_id) if cap else None
    firm = db.get(models.Firm, req.firm_id)
    return schemas.NotaryRequestOut(
        id=req.id, status=req.status, epoch=req.epoch,
        created_at=req.created_at.isoformat(),
        signed_at=req.signed_at.isoformat() if req.signed_at else None,
        emitter=client.name if client else "—",
        firm=firm.name if firm else "—",
        commitment=cap.commitment if cap else "",
        capsule_status=cap.status if cap else "",
    )


@router.post("/requests/{request_id}/decline", response_model=schemas.NotaryRequestOut)
def decline(request_id: str,
            notary: models.Notary = Depends(current_notary),
            db: OrmSession = Depends(get_db)):
    req = db.get(models.AttestationRequest, request_id)
    if req is None or req.notary_id != notary.id:
        raise HTTPException(status_code=404, detail="demande introuvable")
    protocol.decline_attestation(db, req, notary)
    db.add(models.AuditEvent(capsule_id=req.capsule_id, kind="notary_decline",
                             detail=notary.email))
    db.commit()
    db.refresh(req)
    cap = db.get(models.Capsule, req.capsule_id)
    client = db.get(models.Client, cap.client_id) if cap else None
    firm = db.get(models.Firm, req.firm_id)
    return schemas.NotaryRequestOut(
        id=req.id, status=req.status, epoch=req.epoch,
        created_at=req.created_at.isoformat(),
        signed_at=req.signed_at.isoformat() if req.signed_at else None,
        emitter=client.name if client else "—",
        firm=firm.name if firm else "—",
        commitment=cap.commitment if cap else "",
        capsule_status=cap.status if cap else "",
    )
