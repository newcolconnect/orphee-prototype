"""Quorum d'attestations de décès + délai de veto avec preuve de vie.

Le mort ne décide pas seul de parler : l'ouverture exige m attestations
signées par les notaires, puis un délai de veto pendant lequel l'émetteur
peut annuler par une preuve de vie signée sur l'époque courante.
"""

from __future__ import annotations

from typing import Dict, List

from .crypto import hmac_sign, hmac_verify


class Notary:
    def __init__(self, name: str, key: bytes):
        self.name = name
        self.key = key

    def attest_death(self, emitter_id: str, epoch: int) -> str:
        return hmac_sign(self.key, f"death:{emitter_id}:{epoch}".encode())


class DeathQuorum:
    def __init__(self, notaries: List[Notary], m: int, veto_epochs: int):
        if not (1 <= m <= len(notaries)):
            raise ValueError("quorum m invalide")
        self.notaries = {n.name: n for n in notaries}
        self.m = m
        self.veto_epochs = veto_epochs

    def check(self, attestations: Dict[str, str], emitter_id: str, epoch: int) -> bool:
        """Vérifie m attestations valides pour cet émetteur et cette époque."""
        valid = 0
        for name, tag in attestations.items():
            notary = self.notaries.get(name)
            if notary is None:
                continue
            if hmac_verify(notary.key, f"death:{emitter_id}:{epoch}".encode(), tag):
                valid += 1
        return valid >= self.m

    def proof_of_life(self, emitter_key: bytes, epoch: int) -> str:
        return hmac_sign(emitter_key, f"proof-of-life:{epoch}".encode())

    def is_proof_of_life_valid(self, emitter_key: bytes, epoch: int, proof: str) -> bool:
        return hmac_verify(emitter_key, f"proof-of-life:{epoch}".encode(), proof)
