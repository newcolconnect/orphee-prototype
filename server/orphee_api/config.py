"""ORPHÉE — configuration du service."""
from __future__ import annotations

import os
from pathlib import Path


class Settings:
    """Configuration par variables d'environnement, valeurs sûres par défaut."""

    def __init__(self) -> None:
        self.database_url: str = os.getenv(
            "ORPHEE_DATABASE_URL", "sqlite:///./orphee.db"
        )
        self.secret_key: str = os.getenv("ORPHEE_SECRET_KEY", "") or ""
        self.demo_mode: bool = os.getenv("ORPHEE_DEMO", "1") == "1"
        self.session_ttl_seconds: int = int(os.getenv("ORPHEE_SESSION_TTL", "86400"))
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
