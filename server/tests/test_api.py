"""ORPHÉE — tests de l'API (notaires, isolation cabinets, budget, certificat)."""
from __future__ import annotations

import os
import pathlib
import sys

import pytest

os.environ["ORPHEE_DATABASE_URL"] = "sqlite:///./test_orphee.db"
os.environ["ORPHEE_VETO_SECONDS"] = "0"
os.environ["ORPHEE_SECRET_KEY"] = "test-key-orphee"
os.environ["ORPHEE_TOKENS"] = "3"
os.environ["ORPHEE_QUORUM"] = "3"
os.environ["ORPHEE_AUTH_RATE"] = "10000"
os.environ["ORPHEE_AUTH_EMAIL_RATE"] = "10000"

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402
from orphee_api import models  # noqa: E402
from orphee_api.db import Base, SessionLocal, engine  # noqa: E402
from orphee_api.main import app  # noqa: E402

TEXT = (
    "Je suis née à Bordeaux en 1951, au-dessus de la librairie de mon grand-père. "
    "Mon conseil : ne jamais signer un papier le jour où on le lit. "
    "La bague turquoise est dans le coffre de la banque de Bordeaux. "
    "Ma recette de poulet au citron demande quatre citrons et du thym frais."
)

PW = "secret123456"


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


def hdr(tok):
    return {"Authorization": f"Bearer {tok}"}


def register_firm(c, firm="Cabinet Test", email="a@test.fr", password=PW):
    r = c.post("/api/auth/register", json={"firm": firm, "email": email, "password": password})
    assert r.status_code == 201, r.text
    return r.json()["token"]


def register_notary(c, name="Me Durand", email="n@test.fr", password=PW):
    r = c.post("/api/notaries/register", json={
        "name": name, "office": "Étude Durand", "email": email, "password": password,
    })
    assert r.status_code == 201, r.text
    return r.json()["token"]


def new_sealed_client(c, tok, name="Margaret", life_text=TEXT):
    r = c.post("/api/clients", json={"name": name, "life_text": life_text}, headers=hdr(tok))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def appoint(c, firm_tok, cid, notary_emails, epoch=1):
    """Le cabinet adresse les demandes, chaque notaire signe."""
    for email in notary_emails:
        r = c.post(f"/api/clients/{cid}/attestation-requests",
                   json={"notary_email": email, "epoch": epoch}, headers=hdr(firm_tok))
        assert r.status_code == 201, r.text


def sign_all(c, notary_tokens):
    for tok in notary_tokens:
        reqs = c.get("/api/notaries/requests", headers=hdr(tok)).json()
        pending = [r for r in reqs if r["status"] == "pending"]
        for r in pending:
            rr = c.post(f"/api/notaries/requests/{r['id']}/sign", headers=hdr(tok))
            assert rr.status_code == 200, rr.text


def three_notaries(c):
    toks = []
    for i in range(3):
        toks.append(register_notary(c, name=f"Me N{i}", email=f"n{i}@test.fr"))
    return toks, [f"n{i}@test.fr" for i in range(3)]


# --- authentification cabinet ---

def test_register_and_login_firm(client):
    tok = register_firm(client)
    r = client.post("/api/auth/login", json={"email": "a@test.fr", "password": PW})
    assert r.status_code == 200 and r.json()["token"]
    assert client.post("/api/auth/login",
                       json={"email": "a@test.fr", "password": "mauvais"}).status_code == 401
    assert client.get("/api/clients", headers=hdr(tok)).status_code == 200


def test_duplicate_firm_email(client):
    register_firm(client)
    r = client.post("/api/auth/register",
                    json={"firm": "Xx", "email": "a@test.fr", "password": PW})
    assert r.status_code == 409


# --- authentification notaire ---

def test_notary_register_login_me(client):
    tok = register_notary(client)
    me = client.get("/api/notaries/me", headers=hdr(tok))
    assert me.status_code == 200 and me.json()["email"] == "n@test.fr"
    r = client.post("/api/notaries/login", json={"email": "n@test.fr", "password": PW})
    assert r.status_code == 200 and r.json()["token"]
    assert client.post("/api/notaries/login",
                       json={"email": "n@test.fr", "password": "nope"}).status_code == 401


def test_identities_are_separate(client):
    firm_tok = register_firm(client)
    notary_tok = register_notary(client)
    # un notaire n'entre pas dans l'espace cabinet
    assert client.get("/api/clients", headers=hdr(notary_tok)).status_code == 401
    # un cabinet ne signe pas d'attestation
    assert client.get("/api/notaries/requests", headers=hdr(firm_tok)).status_code == 401
    assert client.post("/api/notaries/requests/xyz/sign",
                       headers=hdr(firm_tok)).status_code == 401


def test_duplicate_notary_email(client):
    register_notary(client)
    r = client.post("/api/notaries/register", json={
        "name": "Me Bis", "office": "Étude", "email": "n@test.fr", "password": PW,
    })
    assert r.status_code == 409


# --- cycle complet ---

def test_full_lifecycle_with_notaries(client):
    tok = register_firm(client)
    cid = new_sealed_client(client, tok)
    notary_tokens, emails = three_notaries(client)

    st = client.get(f"/api/clients/{cid}/capsule", headers=hdr(tok)).json()
    assert st["status"] == "sealed" and st["tokens_left"] == 3

    # ouverture refusée sans aucune attestation
    assert client.post(f"/api/clients/{cid}/open", headers=hdr(tok)).status_code == 409

    appoint(client, tok, cid, emails)

    # les notaires voient la demande, sans le texte scellé
    reqs = client.get("/api/notaries/requests", headers=hdr(notary_tokens[0])).json()
    assert len(reqs) == 1 and reqs[0]["status"] == "pending"
    assert reqs[0]["emitter"] == "Margaret"
    assert "Bordeaux" not in str(reqs)

    sign_all(client, notary_tokens)

    st = client.get(f"/api/clients/{cid}/capsule", headers=hdr(tok)).json()
    assert st["attestations"] == 3
    r = client.post(f"/api/clients/{cid}/open", headers=hdr(tok))
    assert r.status_code == 200 and r.json()["status"] == "open"

    r = client.post(f"/api/clients/{cid}/ask",
                    json={"question": "Où est la bague turquoise ?"}, headers=hdr(tok))
    assert r.status_code == 200
    body = r.json()
    assert body["answered"] is True and body["tokens_left"] == 2
    q = body["query"]
    assert "coffre" in q["answer"].lower()
    assert q["excerpts"] and q["excerpts"][0]["rank"] >= 1
    assert len(q["token"]) == 64 and len(q["signature"]) == 64 and q["index"] == 0

    client.post(f"/api/clients/{cid}/ask", json={"question": "Quel conseil ?"}, headers=hdr(tok))
    r = client.post(f"/api/clients/{cid}/ask", json={"question": "La recette ?"}, headers=hdr(tok))
    assert r.status_code == 200 and r.json()["answered"] is True

    st = client.get(f"/api/clients/{cid}/capsule", headers=hdr(tok)).json()
    assert st["status"] == "closed" and st["tokens_left"] == 0
    assert st["certificate"]["queries_answered"] == 3
    assert st["certificate"]["fragments_destroyed"] == 5

    # budget épuisé : plus aucune question
    r = client.post(f"/api/clients/{cid}/ask", json={"question": "Encore ?"}, headers=hdr(tok))
    assert r.status_code == 409

    # vérification publique sans authentification
    pub = client.get(f"/public/capsules/{st['capsule_id']}")
    assert pub.status_code == 200 and pub.json()["erased"] is True
    cert = client.get(f"/public/capsules/{st['capsule_id']}/certificate")
    assert cert.status_code == 200 and cert.json()["queries_answered"] == 3


def test_multiple_excerpts_for_one_question(client):
    """Une question sur la maison doit rendre les deux passages, pas un seul."""
    tok = register_firm(client)
    text = (
        "La maison de la colline avait trois pommiers et un puits. "
        "Ma maison de la ville était plus petite mais plus chaude en hiver. "
        "Le chat dormait toujours sur la cheminée de la maison de la colline."
    )
    cid = new_sealed_client(client, tok, "Multi", text)
    nts, emails = three_notaries(client)
    appoint(client, tok, cid, emails)
    sign_all(client, nts)
    assert client.post(f"/api/clients/{cid}/open", headers=hdr(tok)).status_code == 200

    r = client.post(f"/api/clients/{cid}/ask",
                    json={"question": "parle-moi de la maison"}, headers=hdr(tok))
    assert r.status_code == 200
    body = r.json()
    assert body["answered"] is True
    excerpts = body["query"]["excerpts"]
    assert len(excerpts) == 3, excerpts
    ranks = [e["rank"] for e in excerpts]
    assert ranks == sorted(ranks), "les extraits suivent l'ordre du document"
    assert all("maison" in e["text"].lower() for e in excerpts)


def test_irrelevant_question_does_not_burn_token(client):
    tok = register_firm(client)
    cid = new_sealed_client(client, tok, "Hors sujet")
    nts, emails = three_notaries(client)
    appoint(client, tok, cid, emails)
    sign_all(client, nts)
    client.post(f"/api/clients/{cid}/open", headers=hdr(tok))

    r = client.post(f"/api/clients/{cid}/ask",
                    json={"question": "quantique blockchain kubernetes"}, headers=hdr(tok))
    assert r.status_code == 200
    body = r.json()
    assert body["answered"] is False and body["query"] is None
    assert body["tokens_left"] == 3

    st = client.get(f"/api/clients/{cid}/capsule", headers=hdr(tok)).json()
    assert st["status"] == "open" and st["tokens_left"] == 3 and len(st["queries"]) == 0


def test_query_signature_covers_all_excerpts(client):
    from orphee_api import models as m
    from orphee_api import protocol as p
    from orphee_api.db import SessionLocal

    tok = register_firm(client)
    cid = new_sealed_client(client, tok)
    nts, emails = three_notaries(client)
    appoint(client, tok, cid, emails)
    sign_all(client, nts)
    client.post(f"/api/clients/{cid}/open", headers=hdr(tok))
    client.post(f"/api/clients/{cid}/ask",
                json={"question": "Où est la bague turquoise ?"}, headers=hdr(tok))

    with SessionLocal() as db:
        cap = db.query(m.Capsule).first()
        q = db.query(m.Query).first()
        assert p.verify_query_signature(cap, q) is True
        # altérer un extrait casse la signature
        q.excerpts = q.excerpts.replace("Bordeaux", "Berlin")
        assert p.verify_query_signature(cap, q) is False


def test_open_requires_registered_notaries(client):
    tok = register_firm(client)
    cid = new_sealed_client(client, tok)
    r = client.post(f"/api/clients/{cid}/attestation-requests",
                    json={"notary_email": "inconnu@test.fr", "epoch": 1}, headers=hdr(tok))
    assert r.status_code == 404


def test_suspended_notary_cannot_sign(client):
    tok = register_firm(client)
    cid = new_sealed_client(client, tok)
    nt = register_notary(client)
    appoint(client, tok, cid, ["n@test.fr"])

    with SessionLocal() as db:
        n = db.query(models.Notary).filter_by(email="n@test.fr").first()
        n.status = "suspended"
        db.commit()

    reqs = client.get("/api/notaries/requests", headers=hdr(nt))
    assert reqs.status_code == 403


def test_signature_is_bound_to_notary(client):
    tok = register_firm(client)
    cid = new_sealed_client(client, tok)
    n1 = register_notary(client, name="Me Un", email="n1@test.fr")
    n2 = register_notary(client, name="Me Deux", email="n2@test.fr")
    appoint(client, tok, cid, ["n1@test.fr"])
    req = client.get("/api/notaries/requests", headers=hdr(n1)).json()[0]
    r = client.post(f"/api/notaries/requests/{req['id']}/sign", headers=hdr(n2))
    assert r.status_code == 404


def test_declined_request_blocks_opening(client):
    tok = register_firm(client)
    cid = new_sealed_client(client, tok)
    nts, emails = three_notaries(client)
    appoint(client, tok, cid, emails)
    reqs = client.get("/api/notaries/requests", headers=hdr(nts[0])).json()
    r = client.post(f"/api/notaries/requests/{reqs[0]['id']}/decline", headers=hdr(nts[0]))
    assert r.status_code == 200 and r.json()["status"] == "declined"
    # seul 2 notaires signent : quorum 3 non atteint
    sign_all(client, nts[1:])
    assert client.post(f"/api/clients/{cid}/open", headers=hdr(tok)).status_code == 409


def test_proof_of_life_cancels_opening(client):
    tok = register_firm(client)
    cid = new_sealed_client(client, tok)
    nts, emails = three_notaries(client)
    appoint(client, tok, cid, emails)
    sign_all(client, nts)
    r = client.post(f"/api/clients/{cid}/proof-of-life", headers=hdr(tok))
    assert r.status_code == 200 and r.json()["cancelled"] is True
    assert client.post(f"/api/clients/{cid}/open", headers=hdr(tok)).status_code == 409


# --- isolation ---

def test_firm_isolation(client):
    tok_a = register_firm(client, "Cabinet A", "a@test.fr")
    tok_b = register_firm(client, "Cabinet B", "b@test.fr")
    cid = new_sealed_client(client, tok_a, "Client A")
    assert client.get(f"/api/clients/{cid}/capsule", headers=hdr(tok_b)).status_code == 404
    assert client.get("/api/clients", headers=hdr(tok_b)).json() == []


def test_unauthenticated_rejected(client):
    assert client.get("/api/clients").status_code == 401
    assert client.post("/api/clients", json={"name": "x"}).status_code == 401
    assert client.get("/api/notaries/requests").status_code == 401


def test_seal_requires_text(client):
    tok = register_firm(client)
    r = client.post("/api/clients", json={"name": "Vide"}, headers=hdr(tok))
    cid = r.json()["id"]
    r = client.post(f"/api/clients/{cid}/seal",
                    json={"name": "Vide", "life_text": "trop court"}, headers=hdr(tok))
    assert r.status_code == 422
