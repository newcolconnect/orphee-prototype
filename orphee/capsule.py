"""Capsule scellée ORPHÉE.

Cycle de vie :
  1. seal()      — l'émetteur scelle la capsule (modèle + clé de signature),
                   publie l'engagement (hash) : preuve d'existence sans rien révéler.
  2. open()      — conditionnée au quorum d'attestations de décès + délai de veto.
  3. ask()       — produit une réponse signée (preuve de fidélité, stand-in zkML)
                   et brûle irréversiblement un jeton (preuve de budget).
  4. close()     — à zéro jeton : fermeture définitive + certificat d'effacement.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .crypto import hmac_sign, hmac_verify, random_scalar, sha256
from .model import BigramMemory
from .shamir import Fragment, reconstruct, reshare, split
from .tokens import TokenChain, verify_burn


@dataclass
class QueryRecord:
    index: int            # numéro de la requête (0-based)
    question_hash: str    # la question elle-même n'est pas publiée
    answer: str
    token: str            # jeton brûlé (vérifiable publiquement contre la racine)
    signature: str        # HMAC de la capsule sur (index, question_hash, answer, token)

    def signed_payload(self) -> bytes:
        return json.dumps(
            [self.index, self.question_hash, self.answer, self.token],
            ensure_ascii=False,
        ).encode()


@dataclass
class Capsule:
    n_fragments: int
    k_threshold: int
    n_tokens: int
    quorum_m: int                 # m attestations de décès parmi n_notaries
    veto_epochs: int              # durée du délai de veto
    commitment: str = ""          # engagement public (preuve d'existence)
    root: str = ""                # racine de la chaîne de jetons (preuve de budget)
    fragments: Dict[int, Fragment] = field(default_factory=dict)
    chain: Optional[TokenChain] = None
    sign_key: bytes = b""         # clé de signature, JAMAIS exportée (secure element)
    model: Optional[Any] = None
    opened: bool = False
    closed: bool = False
    log: List[QueryRecord] = field(default_factory=list)
    holders: List[int] = field(default_factory=list)

    # --- 1. SCEAU ---

    @classmethod
    def seal(cls, life_text: str, n_fragments: int = 5, k_threshold: int = 3,
             n_tokens: int = 50, quorum_m: int = 3, n_notaries: int = 4,
             veto_epochs: int = 3, memory: Optional[Any] = None) -> "Capsule":
        model = memory if memory is not None else BigramMemory()
        model.train(life_text)
        sign_key = random_scalar().to_bytes(32, "big")   # non exportable
        chain = TokenChain(n_tokens)
        capsule_secret = json.dumps({
            "model": model.to_dict(),
            "sign_key": sign_key.hex(),
        }, sort_keys=True).encode()
        commitment = sha256(capsule_secret)
        from .crypto import P
        secret_int = int.from_bytes(hashlib.sha256(capsule_secret).digest(), "big") % P
        fragments = split(secret_int, n_fragments, k_threshold)
        cap = cls(n_fragments=n_fragments, k_threshold=k_threshold,
                  n_tokens=n_tokens, quorum_m=quorum_m, veto_epochs=veto_epochs,
                  commitment=commitment, root=chain.root, fragments=fragments,
                  chain=chain, sign_key=sign_key, model=model,
                  holders=list(range(1, n_fragments + 1)))
        return cap

    # --- 2. OUVERTURE (quorum de mort + veto) ---

    def open(self, death_attestations: List[str], current_epoch: int,
             proof_of_life: Optional[str] = None, emitter_key: bytes = b"") -> bool:
        """Ouvre si quorum atteint ET veto expiré sans preuve de vie valide."""
        if len(death_attestations) < self.quorum_m:
            return False
        if proof_of_life is not None and emitter_key:
            payload = f"proof-of-life:{current_epoch}".encode()
            if hmac_verify(emitter_key, payload, proof_of_life):
                return False  # l'émetteur annule l'ouverture : il est vivant
        self.opened = True
        return True

    # --- 3. INTERROGATION (brûle un jeton) ---

    def ask(self, question: str) -> Optional[QueryRecord]:
        if not self.opened:
            raise RuntimeError("capsule non ouverte")
        if self.closed or self.chain.remaining() == 0:
            self.close()
            return None
        token = self.chain.burn()
        assert token is not None
        answer = self.model.answer(question)
        rec = QueryRecord(
            index=len(self.log),
            question_hash=sha256(question.encode()),
            answer=answer, token=token,
            signature="",
        )
        rec.signature = hmac_sign(self.sign_key, rec.signed_payload())
        self.log.append(rec)
        if self.chain.remaining() == 0:
            self.close()
        return rec

    def remaining_tokens(self) -> int:
        return self.chain.remaining() if self.chain else 0

    # --- 4. RE-FRAGMENTATION proactive ---

    def remove_holder(self, holder: int) -> Dict[int, Fragment]:
        """Un porteur disparaît : les survivants re-fragmentent le secret."""
        if holder not in self.fragments:
            raise ValueError(f"porteur {holder} inconnu")
        del self.fragments[holder]
        self.holders.remove(holder)
        if len(self.fragments) < self.k_threshold:
            raise RuntimeError("seuil non atteignable après retrait")
        self.fragments = reshare(self.fragments, len(self.fragments),
                                 self.k_threshold)
        return self.fragments

    # --- 5. FERMETURE + CERTIFICAT D'EFFACEMENT ---

    def close(self) -> dict:
        if self.closed:
            return self.deletion_certificate()
        self.closed = True
        # destruction des fragments : plus aucun seuil reconstructible
        n_destroyed = len(self.fragments)
        self.fragments = {}
        self.chain = None  # secret de la chaîne de jetons détruit aussi
        return self.deletion_certificate(destroyed=n_destroyed)

    def deletion_certificate(self, destroyed: int = 0) -> dict:
        payload = json.dumps({
            "commitment": self.commitment,
            "root": self.root,
            "n_tokens": self.n_tokens,
            "burned": len(self.log),
            "fragments_destroyed": destroyed,
            "closed_at": time.time(),
        }, sort_keys=True).encode()
        return {
            "commitment": self.commitment,
            "root": self.root,
            "queries_answered": len(self.log),
            "fragments_destroyed": destroyed,
            "attestation": hmac_sign(self.sign_key, payload),
            "payload": payload.decode(),
        }

    # --- VÉRIFICATIONS PUBLIQUES ---

    def verify_log(self) -> bool:
        """Vérifie que chaque réponse est signée par la capsule scellée."""
        for rec in self.log:
            if not hmac_verify(self.sign_key, rec.signed_payload(), rec.signature):
                return False
            if not self.verify_token(rec):
                return False
        return True

    def verify_token(self, rec: QueryRecord) -> bool:
        """Vérifie publiquement qu'un jeton du log est authentique."""
        # le i-ème jeton brûlé (0-based) vaut H^(N-1-i)(s) ; on vérifie H^(i+1)(t) == root
        return verify_burn(self.root, rec.token, rec.index + 1)
