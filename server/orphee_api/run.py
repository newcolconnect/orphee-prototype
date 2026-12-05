"""Point d'entrée : python -m orphee_api.run  (depuis le dossier server/)."""
from __future__ import annotations

import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "orphee_api.main:app",
        host=os.getenv("ORPHEE_HOST", "0.0.0.0"),
        port=int(os.getenv("ORPHEE_PORT", "8080")),
        reload=False,
    )
