"""ORPHÉE — amorçage des comptes de démonstration.

Crée, en mode démo uniquement, un cabinet et trois notaires connus pour que la
vitrine et le parcours guidé fonctionnent dès le premier lancement.
"""
from __future__ import annotations

import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from . import models
from .security import encrypt, hash_password

DEMO_PASSWORD = "motdepasse123"
DEMO_FIRM_EMAIL = "cab@demo.fr"
DEMO_FIRM_NAME = "Cabinet Démo"
DEMO_NOTARIES = [
    ("Me Durand", "Étude Durand", "me0@demo.fr"),
    ("Me Lefèvre", "Étude Lefèvre", "me1@demo.fr"),
    ("Me Okonkwo", "Étude Okonkwo", "me2@demo.fr"),
]


def ensure_demo_accounts(db: OrmSession) -> None:
    firm = db.scalar(select(models.Firm).where(models.Firm.email == DEMO_FIRM_EMAIL))
    if firm is None:
        db.add(models.Firm(
            name=DEMO_FIRM_NAME, email=DEMO_FIRM_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
        ))
    for name, office, email in DEMO_NOTARIES:
        existing = db.scalar(select(models.Notary).where(models.Notary.email == email))
        if existing is None:
            db.add(models.Notary(
                name=name, office=office, email=email,
                password_hash=hash_password(DEMO_PASSWORD),
                hmac_key_enc=encrypt(secrets.token_hex(32), purpose="notary"),
            ))
    db.commit()
