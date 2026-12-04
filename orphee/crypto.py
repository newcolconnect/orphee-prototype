"""Primitives cryptographiques de la démo (stdlib uniquement).

- SHA-256 pour les engagements (commitments)
- HMAC-SHA256 pour les signatures à clé symétrique (stand-in du secure element)
- Arithmétique de corps fini GF(p) pour le partage de Shamir
  (p = 2^256 - 2^32 - 977, premier du groupe secp256k1)
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

# Premier de 256 bits (champ de secp256k1) : tout secret < p tient sur 32 octets.
P = 2**256 - 2**32 - 977


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def random_scalar() -> int:
    """Entier aléatoire uniforme dans [1, p-1]."""
    return secrets.randbelow(P - 1) + 1


def hmac_sign(key: bytes, message: bytes) -> str:
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def hmac_verify(key: bytes, message: bytes, tag: str) -> bool:
    return hmac.compare_digest(hmac_sign(key, message), tag)


# --- GF(p) ---

def gf_add(a: int, b: int) -> int:
    return (a + b) % P


def gf_mul(a: int, b: int) -> int:
    return (a * b) % P


def gf_pow(a: int, e: int) -> int:
    return pow(a, e, P)


def gf_inv(a: int) -> int:
    if a % P == 0:
        raise ZeroDivisionError("inversion de 0 dans GF(p)")
    return pow(a, P - 2, P)


def gf_div(a: int, b: int) -> int:
    return gf_mul(a, gf_inv(b))
