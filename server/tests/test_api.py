"""ORPHÉE — tests de l'API (isolation cabinets, budget, quorum, certificat)."""
from __future__ import annotations

import os
import pathlib
import sys

import pytest

os.environ["ORPHEE_DATABASE_URL"] = "sqlite:///./test_orphee.db"
os.environ["ORPHEE_VETO_SECONDS"] = "0"
os.environ["ORPHEE_SECRET_KEY"] = "test-key-orphee"
os.environ["ORPHEE_TOKENS"] = "3"

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402
from orphee_api.db import Base, engine  # noqa: E402
from orphee_api.main import app  # noqa: E402

TEXT = (
    "Je suis née à Bordeaux en 1951, au-dessus de la librairie de mon grand-père. "
    "Mon conseil : ne jamais signer un papier le jour où on le lit. "
    "La bague turquoise est dans le coffre de la banque de Bordeaux. "
    "Ma recette de poulet au citron demande quatre citrons et du thym frais."
)


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def register(c, firm="Cabinet Test", email="a@test.fr", password="secret123"):
    r = c.post("/api/auth/register", json={"firm": firm, "email": email, "password": password})
    assert r.status_code == 201, r.text
    return r.json()["token"]


def hdr(tok):
    return {"Authorization": f"Bearer {tok}"}


def new_sealed_client(c, tok, name="Margaret"):
    r = c.post("/api/clients", json={"name": name, "life_text": TEXT}, headers=hdr(tok))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_register_and_login(client):
    tok = register(client)
    r = client.post("/api/auth/login", json={"email": "a@test.fr", "password": "secret123"})
    assert r.status_code == 200 and r.json()["token"]
    r = client.post("/api/auth/login", json={"email": "a@test.fr", "password": "wrong"})
    assert r.status_code == 401
    r = client.get("/api/clients", headers=hdr(tok))
    assert r.status_code == 200


def test_duplicate_email_rejected(client):
    register(client)
    r = client.post("/api/auth/register",
                    json={"firm": "Xx", "email": "a@test.fr", "password": "secret123"})
    assert r.status_code == 409


def test_demo_access_is_idempotent(client):
    first = client.post("/api/auth/demo")
    assert first.status_code == 200 and first.json()["token"]
    assert first.json()["firm"] == "Cabinet Holloway & Partners"
    second = client.post("/api/auth/demo")
    assert second.status_code == 200 and second.json()["firm"] == first.json()["firm"]
    r = client.get("/api/clients", headers=hdr(first.json()["token"]))
    assert r.status_code == 200


def test_full_lifecycle(client):
    tok = register(client)
    cid = new_sealed_client(client, tok)

    st = client.get(f"/api/clients/{cid}/capsule", headers=hdr(tok)).json()
    assert st["status"] == "sealed" and st["tokens_left"] == 3
    assert len(st["commitment"]) == 64 and len(st["root"]) == 64

    # ouverture refusée sans quorum
    r = client.post(f"/api/clients/{cid}/open", headers=hdr(tok))
    assert r.status_code == 409

    for i in range(3):
        r = client.post(f"/api/clients/{cid}/attest",
                        json={"notary": f"notaire-{i}", "epoch": 1}, headers=hdr(tok))
        assert r.status_code == 200

    r = client.post(f"/api/clients/{cid}/open", headers=hdr(tok))
    assert r.status_code == 200 and r.json()["status"] == "open"

    r = client.post(f"/api/clients/{cid}/ask",
                    json={"question": "Où est la bague turquoise ?"}, headers=hdr(tok))
    assert r.status_code == 200
    first = r.json()
    assert "coffre" in first["answer"].lower()
    assert len(first["token"]) == 64 and len(first["signature"]) == 64
    assert first["index"] == 0

    # 2e et 3e question : la 3e épuise le budget et ferme la capsule
    client.post(f"/api/clients/{cid}/ask", json={"question": "Quel conseil ?"}, headers=hdr(tok))
    r = client.post(f"/api/clients/{cid}/ask", json={"question": "La recette ?"}, headers=hdr(tok))
    assert r.status_code == 200

    st = client.get(f"/api/clients/{cid}/capsule", headers=hdr(tok)).json()
    assert st["status"] == "closed" and st["tokens_left"] == 0
    assert st["certificate"]["queries_answered"] == 3
    assert st["certificate"]["fragments_destroyed"] == 5

    # plus aucune question possible
    r = client.post(f"/api/clients/{cid}/ask", json={"question": "Encore ?"}, headers=hdr(tok))
    assert r.status_code == 409

    # certificat vérifiable publiquement, sans authentification
    pub = client.get(f"/public/capsules/{st['capsule_id']}")
    assert pub.status_code == 200
    assert pub.json()["erased"] is True
    assert pub.json()["tokens_left"] == 0
    cert = client.get(f"/public/capsules/{st['capsule_id']}/certificate")
    assert cert.status_code == 200 and cert.json()["queries_answered"] == 3


def test_custom_token_budget(client):
    tok = register(client)
    r = client.post("/api/clients",
                    json={"name": "Court", "life_text": TEXT, "n_tokens": 2},
                    headers=hdr(tok))
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    st = client.get(f"/api/clients/{cid}/capsule", headers=hdr(tok)).json()
    assert st["n_tokens"] == 2 and st["tokens_left"] == 2


def test_proof_of_life_cancels_opening(client):
    tok = register(client)
    cid = new_sealed_client(client, tok)
    for i in range(3):
        client.post(f"/api/clients/{cid}/attest",
                    json={"notary": f"n{i}", "epoch": 1}, headers=hdr(tok))
    r = client.post(f"/api/clients/{cid}/proof-of-life", headers=hdr(tok))
    assert r.status_code == 200 and r.json()["cancelled"] is True
    r = client.post(f"/api/clients/{cid}/open", headers=hdr(tok))
    assert r.status_code == 409


def test_firm_isolation(client):
    tok_a = register(client, "Cabinet A", "a@test.fr")
    tok_b = register(client, "Cabinet B", "b@test.fr")
    cid = new_sealed_client(client, tok_a, "Client A")

    r = client.get(f"/api/clients/{cid}/capsule", headers=hdr(tok_b))
    assert r.status_code == 404
    r = client.post(f"/api/clients/{cid}/seal", json={"name": "x", "life_text": TEXT},
                    headers=hdr(tok_b))
    assert r.status_code == 404
    r = client.get("/api/clients", headers=hdr(tok_b))
    assert r.json() == []


def test_unauthenticated_rejected(client):
    assert client.get("/api/clients").status_code == 401
    assert client.post("/api/clients", json={"name": "x"}).status_code == 401


def test_seal_requires_text(client):
    tok = register(client)
    r = client.post("/api/clients", json={"name": "Vide"}, headers=hdr(tok))
    cid = r.json()["id"]
    r = client.post(f"/api/clients/{cid}/seal", json={"name": "Vide", "life_text": "trop court"},
                    headers=hdr(tok))
    assert r.status_code == 422
