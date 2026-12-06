"""ORPHÉE — modèle de données multi-cabinet."""
from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _uuid() -> str:
    return uuid.uuid4().hex


class Firm(Base):
    __tablename__ = "firms"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    clients: Mapped[list["Client"]] = relationship(back_populates="firm", cascade="all, delete-orphan")


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    # "firm" ou "notary" : deux populations d'identités distinctes
    subject_type: Mapped[str] = mapped_column(String(16), index=True)
    subject_id: Mapped[str] = mapped_column(String(32), index=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime)


class Notary(Base):
    """Notaire ou avocat habilité à attester d'un décès.

    Il possède sa propre identité et sa propre clé HMAC, chiffrée au repos.
    Dans un déploiement réel, la clé serait dans un support matériel et la
    signature produite côté notaire ; ici le serveur signe après authentification.
    """

    __tablename__ = "notaries"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200))
    office: Mapped[str] = mapped_column(String(200), default="")
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(500))
    hmac_key_enc: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | suspended
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)


class Client(Base):
    __tablename__ = "clients"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    firm_id: Mapped[str] = mapped_column(ForeignKey("firms.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    firm: Mapped["Firm"] = relationship(back_populates="clients")
    capsule: Mapped["Capsule | None"] = relationship(
        back_populates="client", uselist=False, cascade="all, delete-orphan"
    )


class Capsule(Base):
    __tablename__ = "capsules"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    client_id: Mapped[str] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), unique=True)

    # engagement public
    commitment: Mapped[str] = mapped_column(String(64))
    root: Mapped[str] = mapped_column(String(64))

    # paramètres figés au scellement
    n_tokens: Mapped[int] = mapped_column(Integer)
    k_threshold: Mapped[int] = mapped_column(Integer)
    n_fragments: Mapped[int] = mapped_column(Integer)
    quorum_m: Mapped[int] = mapped_column(Integer)

    # état
    status: Mapped[str] = mapped_column(String(16), default="sealed")  # sealed | open | closed
    cancelled: Mapped[int] = mapped_column(Integer, default=0)         # preuve de vie
    veto_ends_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    opened_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    closed_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    # secret de la capsule : chiffré au repos (voir protocol.seal)
    ciphertext: Mapped[str] = mapped_column(Text)
    # clé de signature des réponses, chiffrée au repos
    sign_key_enc: Mapped[str] = mapped_column(Text)
    # secret de la chaîne de jetons, chiffré au repos
    chain_secret_enc: Mapped[str] = mapped_column(Text, default="")

    client: Mapped["Client"] = relationship(back_populates="capsule")
    fragments: Mapped[list["Fragment"]] = relationship(cascade="all, delete-orphan")
    queries: Mapped[list["Query"]] = relationship(cascade="all, delete-orphan")
    attestations: Mapped[list["Attestation"]] = relationship(cascade="all, delete-orphan")
    certificate: Mapped["Certificate | None"] = relationship(
        uselist=False, cascade="all, delete-orphan"
    )


class Fragment(Base):
    __tablename__ = "fragments"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    capsule_id: Mapped[str] = mapped_column(ForeignKey("capsules.id", ondelete="CASCADE"), index=True)
    x: Mapped[int] = mapped_column(Integer)
    y: Mapped[str] = mapped_column(Text)  # hex du scalaire GF(p)

    __table_args__ = (UniqueConstraint("capsule_id", "x", name="uq_fragment_x"),)


class Query(Base):
    __tablename__ = "queries"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    capsule_id: Mapped[str] = mapped_column(ForeignKey("capsules.id", ondelete="CASCADE"), index=True)
    idx: Mapped[int] = mapped_column(Integer)
    question_hash: Mapped[str] = mapped_column(String(64))
    answer: Mapped[str] = mapped_column(Text)
    # extraits cités : JSON [{rank, score, text}] — une question peut avoir
    # plusieurs réponses, on les montre plutôt que d'en arbitrer une.
    excerpts: Mapped[str] = mapped_column(Text, default="[]")
    token: Mapped[str] = mapped_column(String(64))
    signature: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    __table_args__ = (UniqueConstraint("capsule_id", "idx", name="uq_query_idx"),)


class AttestationRequest(Base):
    """Demande d'attestation de décès adressée nominativement à un notaire."""

    __tablename__ = "attestation_requests"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    capsule_id: Mapped[str] = mapped_column(ForeignKey("capsules.id", ondelete="CASCADE"), index=True)
    notary_id: Mapped[str] = mapped_column(ForeignKey("notaries.id", ondelete="CASCADE"), index=True)
    firm_id: Mapped[str] = mapped_column(ForeignKey("firms.id", ondelete="CASCADE"), index=True)
    epoch: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending | signed | declined
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    signed_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)

    __table_args__ = (
        UniqueConstraint("capsule_id", "notary_id", name="uq_request_notary"),
    )


class Attestation(Base):
    __tablename__ = "attestations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    capsule_id: Mapped[str] = mapped_column(ForeignKey("capsules.id", ondelete="CASCADE"), index=True)
    notary_id: Mapped[str] = mapped_column(ForeignKey("notaries.id", ondelete="CASCADE"), index=True)
    request_id: Mapped[str] = mapped_column(ForeignKey("attestation_requests.id", ondelete="CASCADE"))
    epoch: Mapped[int] = mapped_column(Integer)
    signature: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    __table_args__ = (
        UniqueConstraint("capsule_id", "notary_id", name="uq_attestation_notary"),
    )


class Certificate(Base):
    __tablename__ = "certificates"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    capsule_id: Mapped[str] = mapped_column(
        ForeignKey("capsules.id", ondelete="CASCADE"), unique=True
    )
    payload: Mapped[str] = mapped_column(Text)
    attestation: Mapped[str] = mapped_column(String(64))
    queries_answered: Mapped[int] = mapped_column(Integer)
    fragments_destroyed: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    firm_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    capsule_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(60), index=True)
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
