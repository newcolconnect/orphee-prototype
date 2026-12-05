"""ORPHÉE — sécurité : mots de passe (PBKDF2) et sessions signées.

Chiffrement au repos : construction en mode compteur à base de SHA-256 avec
authentification HMAC (documentée, non destinée à la production sans audit).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time

from .config import settings

_ITER = 240_000


# --- mots de passe ---

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITER)
    return f"pbkdf2${_ITER}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iters, salt_b64, dk_b64 = stored.split("$")
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(dk_b64)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, int(iters))
        return hmac.compare_digest(dk, expected)
    except Exception:
        return False


# --- sessions ---

def new_session_id() -> str:
    return secrets.token_urlsafe(32)


def sign_session(session_id: str, expires_at: int) -> str:
    """Jeton opaque : id|expiration|hmac — vérifiable sans base."""
    msg = f"{session_id}|{expires_at}".encode()
    tag = hmac.new(settings.secret_key.encode(), msg, hashlib.sha256).hexdigest()[:32]
    return f"{session_id}.{expires_at}.{tag}"


def parse_session(token: str) -> tuple[str, int] | None:
    try:
        session_id, exp, tag = token.rsplit(".", 2)
        msg = f"{session_id}|{exp}".encode()
        expected = hmac.new(settings.secret_key.encode(), msg, hashlib.sha256).hexdigest()[:32]
        if not hmac.compare_digest(tag, expected):
            return None
        exp_i = int(exp)
        if exp_i < int(time.time()):
            return None
        return session_id, exp_i
    except Exception:
        return None


# --- chiffrement au repos (AES absent de la stdlib, on assume la limite) ---

def _derive_key(purpose: str) -> bytes:
    return hashlib.sha256((settings.secret_key + "|" + purpose).encode()).digest()


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = b""
    counter = 0
    while len(out) < length:
        out += hashlib.sha256(key + nonce + counter.to_bytes(8, "big")).digest()
        counter += 1
    return out[:length]


def encrypt(plaintext: str, purpose: str = "capsule") -> str:
    key = _derive_key(purpose)
    nonce = secrets.token_bytes(16)
    data = plaintext.encode()
    ct = bytes(a ^ b for a, b in zip(data, _keystream(key, nonce, len(data))))
    tag = hmac.new(key, nonce + ct, hashlib.sha256).digest()[:16]
    return base64.b64encode(nonce + tag + ct).decode()


def decrypt(blob: str, purpose: str = "capsule") -> str:
    key = _derive_key(purpose)
    raw = base64.b64decode(blob)
    nonce, tag, ct = raw[:16], raw[16:32], raw[32:]
    expected = hmac.new(key, nonce + ct, hashlib.sha256).digest()[:16]
    if not hmac.compare_digest(tag, expected):
        raise ValueError("chiffré altéré ou clé invalide")
    data = bytes(a ^ b for a, b in zip(ct, _keystream(key, nonce, len(ct))))
    return data.decode()
