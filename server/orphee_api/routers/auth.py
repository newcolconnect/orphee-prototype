"""ORPHÉE — authentification des cabinets."""
from __future__ import annotations

import datetime as dt
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, select
from sqlalchemy.orm import Session as OrmSession

from .. import models
from ..config import settings
from ..db import get_db
from ..ratelimit import client_ip, limiter
from ..schemas import LoginIn, RegisterIn, TokenOut
from ..security import hash_password, new_session_id, parse_session, sign_session, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)


def _limit(key: str, limit: int) -> None:
    allowed, retry = limiter.hit(key, limit, 60)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="trop de tentatives, réessayez dans une minute",
            headers={"Retry-After": str(retry)},
        )


def issue_token(db: OrmSession, firm: models.Firm) -> str:
    sid = new_session_id()
    exp = int(time.time()) + settings.session_ttl_seconds
    db.add(models.Session(
        id=sid, subject_type="firm", subject_id=firm.id,
        expires_at=dt.datetime.fromtimestamp(exp, dt.timezone.utc),
    ))
    db.flush()
    rows = db.scalars(
        select(models.Session)
        .where(models.Session.subject_type == "firm")
        .where(models.Session.subject_id == firm.id)
        .order_by(models.Session.created_at.desc())
    ).all()
    for old in rows[settings.max_sessions_per_firm:]:
        db.delete(old)
    db.commit()
    return sign_session(sid, exp)


def current_firm(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: OrmSession = Depends(get_db),
) -> models.Firm:
    if creds is None:
        raise HTTPException(status_code=401, detail="authentification requise")
    parsed = parse_session(creds.credentials)
    if parsed is None:
        raise HTTPException(status_code=401, detail="jeton invalide ou expiré")
    sid, _ = parsed
    row = db.get(models.Session, sid)
    if row is None or row.subject_type != "firm":
        raise HTTPException(status_code=401, detail="session cabinet inconnue")
    firm = db.get(models.Firm, row.subject_id)
    if firm is None:
        raise HTTPException(status_code=401, detail="cabinet introuvable")
    return firm


@router.post("/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, request: Request, db: OrmSession = Depends(get_db)):
    _limit("register:ip:" + client_ip(request), settings.auth_rate_per_min)
    email = body.email.lower()
    if db.scalar(select(models.Firm).where(models.Firm.email == email)):
        raise HTTPException(status_code=409, detail="un compte existe déjà pour cette adresse")
    firm = models.Firm(name=body.firm, email=email, password_hash=hash_password(body.password))
    db.add(firm)
    db.commit()
    db.add(models.AuditEvent(firm_id=firm.id, kind="register", detail=firm.email))
    db.commit()
    return TokenOut(token=issue_token(db, firm), firm=firm.name, email=firm.email)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: OrmSession = Depends(get_db)):
    _limit("login:ip:" + client_ip(request), settings.auth_rate_per_min)
    _limit("login:email:" + body.email.lower(), settings.auth_email_rate_per_min)
    firm = db.scalar(select(models.Firm).where(models.Firm.email == body.email.lower()))
    if firm is None or not verify_password(body.password, firm.password_hash):
        raise HTTPException(status_code=401, detail="adresse ou mot de passe erroné")
    db.add(models.AuditEvent(firm_id=firm.id, kind="login",
                             detail=request.client.host if request.client else ""))
    db.commit()
    return TokenOut(token=issue_token(db, firm), firm=firm.name, email=firm.email)


DEMO_FIRM = "Cabinet Holloway & Partners"
DEMO_EMAIL = "demo@orphee.fr"
DEMO_PASSWORD = "orphee-demo"


@router.post("/demo", response_model=TokenOut)
def demo(request: Request, db: OrmSession = Depends(get_db)):
    if not settings.demo_mode:
        raise HTTPException(status_code=404, detail="démo désactivée")
    _limit("demo:ip:" + client_ip(request), settings.auth_rate_per_min)
    firm = db.scalar(select(models.Firm).where(models.Firm.email == DEMO_EMAIL))
    if firm is None:
        firm = models.Firm(name=DEMO_FIRM, email=DEMO_EMAIL, password_hash=hash_password(DEMO_PASSWORD))
        db.add(firm)
        db.commit()
        db.add(models.AuditEvent(firm_id=firm.id, kind="register", detail="demo"))
        db.commit()
    return TokenOut(token=issue_token(db, firm), firm=firm.name, email=firm.email)


@router.post("/logout", status_code=204)
def logout(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: OrmSession = Depends(get_db),
):
    if creds:
        parsed = parse_session(creds.credentials)
        if parsed:
            row = db.get(models.Session, parsed[0])
            if row:
                db.delete(row)
                db.commit()
    return None


@router.post("/logout-all", status_code=204)
def logout_all(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: OrmSession = Depends(get_db),
):
    if creds:
        parsed = parse_session(creds.credentials)
        if parsed:
            row = db.get(models.Session, parsed[0])
            if row:
                db.execute(delete(models.Session).where(
                    models.Session.subject_type == row.subject_type,
                    models.Session.subject_id == row.subject_id,
                ))
                db.commit()
    return None


@router.get("/me", response_model=TokenOut)
def me(firm: models.Firm = Depends(current_firm)):
    return TokenOut(token="", firm=firm.name, email=firm.email)
