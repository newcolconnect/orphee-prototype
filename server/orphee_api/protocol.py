"""ORPHÉE — protocole serveur : scellement, quorum, jetons, certificat.

Le serveur est le seul à détenir le secret de la capsule. Chaque règle du
protocole est appliquée ici, pas dans le navigateur :
  - le budget N est figé au scellement ;
  - un jeton ne peut être consommé qu'une fois (index dérivé du journal) ;
  - l'ouverture exige m attestations et le délai de veto écoulé ;
  - la fermeture détruit les fragments et signe un certificat d'effacement.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from typing import Optional

from orphee.crypto import hmac_sign, sha256
from orphee.shamir import Fragment, reconstruct, split
from orphee.tokens import TokenChain, verify_burn
from sqlalchemy import select

from . import models
from .config import settings
from .security import decrypt, encrypt

P = 2**256 - 2**32 - 977


# --- utilitaires ---

def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def as_utc(value: Optional[dt.datetime]) -> Optional[dt.datetime]:
    """SQLite rend les dates naïves : on les ré-ancre explicitement en UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=dt.timezone.utc)
    return value.astimezone(dt.timezone.utc)


def iso_utc(value: Optional[dt.datetime]) -> Optional[str]:
    v = as_utc(value)
    return v.isoformat() if v is not None else None


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _tokenize(text: str) -> set[str]:
    import unicodedata

    norm = unicodedata.normalize("NFD", text.lower())
    norm = "".join(c for c in norm if unicodedata.category(c) != "Mn")
    words = re.findall(r"[a-z0-9']{3,}", norm)
    return set(words)


MAX_EXCERPTS = 3
RELEVANCE_RATIO = 0.5  # un extrait n'est retenu que s'il atteint la moitié du meilleur score


def retrieve_excerpts(text: str, question: str) -> list[dict]:
    """Retrouve jusqu'à 3 passages pertinents du texte scellé, classés.

    Pas de génération : la capsule cite. Chaque extrait porte son rang dans le
    document, pour que la provenance soit vérifiable et les contradictions
    visibles plutôt qu'arbitrées.
    """
    parts = [s.strip() for s in re.split(r"(?<=[.!?。！？])\s+", text) if len(s.strip()) > 10]
    if not parts:
        return []
    qwords = _tokenize(question)
    if not qwords:
        return []
    scored = []
    for pos, s in enumerate(parts):
        score = len(qwords & _tokenize(s))
        if score > 0:
            scored.append((score, pos, s))
    if not scored:
        return []
    scored.sort(key=lambda t: (-t[0], t[1]))
    best = scored[0][0]
    floor = max(1, int(best * RELEVANCE_RATIO))
    kept = [t for t in scored if t[0] >= floor][:MAX_EXCERPTS]
    kept.sort(key=lambda t: t[1])  # ordre du document
    return [
        {"rank": pos + 1, "score": score, "text": s}
        for score, pos, s in kept
    ]


def _chain_for(capsule: models.Capsule) -> TokenChain:
    secret = decrypt(capsule.chain_secret_enc, purpose="chain")
    chain = TokenChain(capsule.n_tokens, secret)
    chain._burned = list(range(len(capsule.queries)))
    return chain


def tokens_left(capsule: models.Capsule) -> int:
    return max(0, capsule.n_tokens - len(capsule.queries))


def sign_key(capsule: models.Capsule) -> bytes:
    return bytes.fromhex(decrypt(capsule.sign_key_enc, purpose="sign"))


# --- scellement ---

def seal_capsule(db, client: models.Client, life_text: str,
                 n_tokens: Optional[int] = None) -> models.Capsule:
    if client.capsule is not None:
        raise ValueError("cette capsule est déjà scellée")

    n = n_tokens or settings.default_tokens
    k, nf = settings.threshold, settings.fragments

    chain = TokenChain(n)
    # La clé de signature EST le secret partagé : k fragments la reconstituent,
    # sa destruction (fermeture) rend toute récupération impossible.
    secret_int = __import__("secrets").randbelow(P - 1) + 1
    sk = f"{secret_int:064x}"
    secret_payload = canonical({"v": 1, "text": life_text, "key": sk})
    commitment = sha256(secret_payload.encode())

    fragments: dict[int, Fragment] = split(secret_int, nf, k)

    capsule = models.Capsule(
        client_id=client.id,
        commitment=commitment,
        root=chain.root,
        n_tokens=n,
        k_threshold=k,
        n_fragments=nf,
        quorum_m=settings.quorum,
        status="sealed",
        ciphertext=encrypt(life_text, purpose="capsule"),
        sign_key_enc=encrypt(sk, purpose="sign"),
        chain_secret_enc=encrypt(chain._secret, purpose="chain"),
    )
    db.add(capsule)
    db.flush()
    for x, (xx, y) in fragments.items():
        db.add(models.Fragment(capsule_id=capsule.id, x=xx, y=hex(y)[2:]))
    db.flush()
    return capsule


# --- quorum de décès + veto ---

def notary_key(notary: models.Notary) -> bytes:
    return bytes.fromhex(decrypt(notary.hmac_key_enc, purpose="notary"))


def request_attestation(db, capsule: models.Capsule, notary: models.Notary,
                        firm_id: str, epoch: int) -> models.AttestationRequest:
    """Le cabinet adresse une demande nominative au notaire."""
    if capsule.status != "sealed":
        raise ValueError("la capsule n'est plus scellée")
    existing = db.scalar(
        select(models.AttestationRequest)
        .where(models.AttestationRequest.capsule_id == capsule.id)
        .where(models.AttestationRequest.notary_id == notary.id)
    )
    if existing:
        return existing
    req = models.AttestationRequest(
        capsule_id=capsule.id, notary_id=notary.id, firm_id=firm_id, epoch=epoch,
    )
    db.add(req)
    db.flush()
    return req


def sign_attestation(db, request: models.AttestationRequest,
                     notary: models.Notary) -> models.Attestation:
    """Le notaire, authentifié, signe l'attestation de décès."""
    if notary.status != "active":
        raise PermissionError("notaire suspendu")
    if request.notary_id != notary.id:
        raise PermissionError("demande adressée à un autre notaire")
    if request.status == "signed":
        existing = db.scalar(
            select(models.Attestation)
            .where(models.Attestation.capsule_id == request.capsule_id)
            .where(models.Attestation.notary_id == notary.id)
        )
        if existing:
            return existing
    if request.status == "declined":
        raise ValueError("demande déjà refusée")
    capsule = db.get(models.Capsule, request.capsule_id)
    if capsule is None:
        raise ValueError("capsule introuvable")
    if capsule.status != "sealed":
        raise ValueError("la capsule n'est plus scellée")

    sig = hmac_sign(notary_key(notary), f"death:{capsule.id}:{request.epoch}".encode())
    att = models.Attestation(
        capsule_id=capsule.id, notary_id=notary.id, request_id=request.id,
        epoch=request.epoch, signature=sig,
    )
    capsule.attestations.append(att)
    request.status = "signed"
    request.signed_at = _now()
    if capsule.veto_ends_at is None:
        capsule.veto_ends_at = _now() + dt.timedelta(seconds=settings.veto_seconds)
    db.flush()
    return att


def decline_attestation(db, request: models.AttestationRequest, notary: models.Notary) -> None:
    if request.notary_id != notary.id:
        raise PermissionError("demande adressée à un autre notaire")
    if request.status == "pending":
        request.status = "declined"


def valid_attestations(db, capsule: models.Capsule) -> int:
    """Compte les attestations dont le signataire est actif et la signature valide."""
    count = 0
    for att in capsule.attestations:
        notary = db.get(models.Notary, att.notary_id)
        if notary is None or notary.status != "active":
            continue
        key = notary_key(notary)
        if hmac_sign(key, f"death:{capsule.id}:{att.epoch}".encode()) == att.signature:
            count += 1
    return count


def proof_of_life(db, capsule: models.Capsule, detail: str = "") -> None:
    capsule.cancelled = 1
    db.add(models.AuditEvent(
        capsule_id=capsule.id, kind="proof_of_life",
        detail=detail or "l'émetteur a prouvé qu'il est vivant",
    ))


def open_capsule(db, capsule: models.Capsule) -> None:
    if capsule.status == "open":
        return
    if capsule.status != "sealed":
        raise ValueError("capsule déjà fermée")
    if capsule.cancelled:
        raise ValueError("ouverture annulée par une preuve de vie")
    valid = valid_attestations(db, capsule)
    if valid < capsule.quorum_m:
        raise ValueError(f"quorum non atteint : {valid}/{capsule.quorum_m}")
    veto_ends_at = as_utc(capsule.veto_ends_at)
    if veto_ends_at and _now() < veto_ends_at:
        raise ValueError("délai de veto en cours")
    capsule.status = "open"
    capsule.opened_at = _now()
    db.add(models.AuditEvent(capsule_id=capsule.id, kind="open",
                             detail=f"{valid} attestations vérifiées"))


# --- interrogation ---

def ask(db, capsule: models.Capsule, question: str, firm_id: str):
    """Une question, un dossier d'extraits, un jeton — ou aucun si hors sujet."""
    if capsule.status != "open":
        raise ValueError("la capsule n'est pas ouverte")
    if tokens_left(capsule) <= 0:
        close_capsule(db, capsule)
        raise ValueError("budget épuisé : capsule fermée")

    text = decrypt(capsule.ciphertext, purpose="capsule")
    excerpts = retrieve_excerpts(text, question)
    qhash = sha256(question.encode())

    if not excerpts:
        # Honnêteté : rien dans le texte ne répond. Le jeton n'est pas brûlé.
        db.add(models.AuditEvent(firm_id=firm_id, capsule_id=capsule.id,
                                 kind="ask_empty", detail=qhash[:16]))
        return None

    index = len(capsule.queries)
    chain = _chain_for(capsule)
    token = chain.peek(index)
    if not verify_burn(capsule.root, token, index + 1):
        raise RuntimeError("jeton incohérent avec la racine publiée")

    answer = " ".join(e["text"] for e in excerpts)
    payload = [[e["rank"], e["text"]] for e in excerpts]
    sig = hmac_sign(sign_key(capsule), canonical([index, qhash, payload, token]).encode())

    q = models.Query(capsule_id=capsule.id, idx=index, question_hash=qhash,
                     answer=answer, token=token, signature=sig,
                     excerpts=json.dumps(excerpts, ensure_ascii=False))
    capsule.queries.append(q)
    db.flush()

    db.add(models.AuditEvent(firm_id=firm_id, capsule_id=capsule.id, kind="ask",
                             detail=f"question #{index + 1} · {len(excerpts)} extrait(s)"))
    if tokens_left(capsule) == 0:
        close_capsule(db, capsule)
    return q


# --- fermeture et certificat ---

def close_capsule(db, capsule: models.Capsule) -> models.Certificate:
    if capsule.status == "closed" and capsule.certificate:
        return capsule.certificate

    destroyed = len(capsule.fragments)
    for f in list(capsule.fragments):
        db.delete(f)
    capsule.status = "closed"
    capsule.closed_at = _now()
    # Effacement réel : le texte de vie et le secret de chaîne disparaissent.
    capsule.ciphertext = ""
    capsule.chain_secret_enc = ""

    payload = canonical({
        "commitment": capsule.commitment,
        "root": capsule.root,
        "n_token": capsule.n_tokens,
        "burned": len(capsule.queries),
        "fragments_destroyed": destroyed,
        "closed_at": capsule.closed_at.isoformat(),
    })
    att = hmac_sign(sign_key(capsule), payload.encode())
    cert = models.Certificate(
        capsule_id=capsule.id, payload=payload, attestation=att,
        queries_answered=len(capsule.queries), fragments_destroyed=destroyed,
    )
    db.add(cert)
    db.flush()
    capsule.certificate = cert
    db.add(models.AuditEvent(capsule_id=capsule.id, kind="close",
                             detail=f"{destroyed} fragments détruits"))
    return cert


# --- vérifications publiques ---

def verify_query_signature(capsule: models.Capsule, q: models.Query) -> bool:
    excerpts = json.loads(q.excerpts or "[]")
    payload = canonical([q.idx, q.question_hash,
                         [[e["rank"], e["text"]] for e in excerpts], q.token]).encode()
    return hmac_sign(sign_key(capsule), payload) == q.signature


def verify_query_token(capsule: models.Capsule, q: models.Query) -> bool:
    return verify_burn(capsule.root, q.token, q.idx + 1)
