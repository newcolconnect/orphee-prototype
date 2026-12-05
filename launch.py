"""Lance ORPHÉE en local :  python launch.py

Sert l'API et la plateforme web sur http://127.0.0.1:8080
Variables utiles : ORPHEE_PORT, ORPHEE_VETO_SECONDS, ORPHEE_SECRET_KEY.
"""
from __future__ import annotations

import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "server"))

import uvicorn  # noqa: E402


if __name__ == "__main__":
    uvicorn.run(
        "orphee_api.main:app",
        host=os.getenv("ORPHEE_HOST", "127.0.0.1"),
        port=int(os.getenv("ORPHEE_PORT", "8080")),
        reload=False,
    )
