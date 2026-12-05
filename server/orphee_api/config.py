"""ORPHÉE — configuration du service."""
from __future__ import annotations

import os
from pathlib import Path


class Settings:
    """Configuration par variables d'environnement, valeurs sûres par défaut."""

    def __init__(self) -> None:
        self.env: str = os.getenv("ORPHEE_ENV", "dev").lower()
        demo_default = "0" if self.env == "production" else "1"
        self.database_url: str = os.getenv(
            "ORPHEE_DATABASE_URL", "sqlite:///./orphee.db"
        )
        self.secret_key: str = os.getenv("ORPHEE_SECRET_KEY", "") or ""
        self.demo_mode: bool = os.getenv("ORPHEE_DEMO", demo_default) == "1"
        self.session_ttl_seconds: int = int(os.getenv("ORPHEE_SESSION_TTL", "43200"))
        self.max_sessions_per_firm: int = int(os.getenv("ORPHEE_MAX_SESSIONS", "10"))
        self.max_clients_per_firm: int = int(os.getenv("ORPHEE_MAX_CLIENTS", "200"))
        self.auth_rate_per_min: int = int(os.getenv("ORPHEE_AUTH_RATE", "10"))
        self.auth_email_rate_per_min: int = int(os.getenv("ORPHEE_AUTH_EMAIL_RATE", "5"))
        self.trust_proxy: bool = os.getenv("ORPHEE_TRUST_PROXY", "0") == "1"
        self.veto_seconds: int = int(os.getenv("ORPHEE_VETO_SECONDS", "10"))
        self.default_tokens: int = int(os.getenv("ORPHEE_TOKENS", "50"))
        self.fragments: int = int(os.getenv("ORPHEE_FRAGMENTS", "5"))
        self.threshold: int = int(os.getenv("ORPHEE_THRESHOLD", "3"))
        self.quorum: int = int(os.getenv("ORPHEE_QUORUM", "3"))
        self.web_dir: Path = Path(os.getenv(
            "ORPHEE_WEB_DIR",
            str(Path(__file__).resolve().parents[2] / "web"),
        ))
        self.secure_element: bool = os.getenv("ORPHEE_SECURE_ELEMENT", "0") == "1"


settings = Settings()

if not settings.secret_key:
    # Développement uniquement : clé éphémère, jamais en production.
    import secrets as _secrets
    settings.secret_key = "dev-" + _secrets.token_hex(16)
