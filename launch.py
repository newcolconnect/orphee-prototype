"""Lance ORPHÉE en local :  .venv\\Scripts\\python launch.py

Deux serveurs dans un seul processus :
  - la plateforme (API FastAPI + application)   http://127.0.0.1:8123
  - le site vitrine (statique, sans dépendance) http://127.0.0.1:8081

Variables : ORPHEE_PORT, ORPHEE_SITE_PORT, ORPHEE_VETO_SECONDS, ORPHEE_SECRET_KEY.
"""
from __future__ import annotations

import os
import pathlib
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "server"))

import uvicorn  # noqa: E402

PLATFORM_PORT = int(os.getenv("ORPHEE_PORT", "8123"))
SITE_PORT = int(os.getenv("ORPHEE_SITE_PORT", "8081"))


def _serve_site() -> None:
    directory = ROOT / "site"
    if not directory.exists():
        return
    handler = partial(SimpleHTTPRequestHandler, directory=str(directory))
    httpd = ThreadingHTTPServer(("127.0.0.1", SITE_PORT), handler)
    print(f"Site vitrine   : http://127.0.0.1:{SITE_PORT}", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    threading.Thread(target=_serve_site, daemon=True).start()
    print(f"Plateforme     : http://127.0.0.1:{PLATFORM_PORT}", flush=True)
    print("Ctrl+C pour arrêter les deux serveurs.", flush=True)
    uvicorn.run(
        "orphee_api.main:app",
        host=os.getenv("ORPHEE_HOST", "127.0.0.1"),
        port=PLATFORM_PORT,
        reload=False,
        log_level="info",
    )
