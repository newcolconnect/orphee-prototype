"""ORPHÉE — schémas d'entrée/sortie de l'API."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class RegisterIn(BaseModel):
    firm: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=12, max_length=200)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class NotaryRegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    office: str = Field(default="", max_length=200)
    email: EmailStr
    password: str = Field(min_length=12, max_length=200)


class NotaryLoginIn(BaseModel):
    email: EmailStr
    password: str


class NotaryOut(BaseModel):
    id: str
    name: str
    office: str
    email: str
    status: str


class NotaryTokenOut(BaseModel):
    token: str
    name: str
    email: str
    office: str
    status: str


class NotaryRequestOut(BaseModel):
    id: str
    status: str
    epoch: int
    created_at: str
    signed_at: Optional[str] = None
    emitter: str
    firm: str
    commitment: str
    capsule_status: str


class TokenOut(BaseModel):
    token: str
    firm: str
    email: str


class ClientIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    life_text: Optional[str] = Field(default=None, max_length=200_000)
    n_tokens: Optional[int] = Field(default=None, ge=1, le=10_000)


class ClientOut(BaseModel):
    id: str
    name: str
    created_at: str
    status: str
    tokens_left: Optional[int] = None
    tokens_total: Optional[int] = None


class SealOut(BaseModel):
    capsule_id: str
    commitment: str
    root: str
    n_tokens: int
    k_threshold: int
    n_fragments: int
    quorum_m: int
    status: str


class AttestIn(BaseModel):
    notary_email: EmailStr
    epoch: int


class AttestationRequestOut(BaseModel):
    id: str
    notary_email: str
    notary_name: str
    status: str
    epoch: int
    created_at: str
    signed_at: Optional[str] = None


class OpenOut(BaseModel):
    status: str
    opened_at: Optional[str] = None


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=4000)


class ExcerptOut(BaseModel):
    rank: int
    score: int
    text: str


class QueryOut(BaseModel):
    index: int
    question_hash: str
    answer: str
    excerpts: list[ExcerptOut] = []
    token: str
    signature: str
    created_at: str


class AskOut(BaseModel):
    answered: bool
    tokens_left: int
    query: Optional[QueryOut] = None
    reason: Optional[str] = None


class CapsuleStateOut(BaseModel):
    capsule_id: str
    commitment: str
    root: str
    status: str
    cancelled: bool
    veto_ends_at: Optional[str] = None
    n_tokens: int
    tokens_left: int
    k_threshold: int
    n_fragments: int
    quorum_m: int
    attestations: int
    queries: list[QueryOut]
    certificate: Optional[dict] = None


class CertificateOut(BaseModel):
    commitment: str
    root: str
    queries_answered: int
    fragments_destroyed: int
    attestation: str
    payload: str
    created_at: str


class PublicVerifyOut(BaseModel):
    capsule_id: str
    commitment: str
    root: str
    status: str
    tokens_left: int
    n_tokens: int
    queries_answered: int
    erased: bool
