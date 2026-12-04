"""Tests du prototype (stdlib unittest). Lancer : python -m unittest discover -s tests -v"""

import secrets
import unittest

from orphee.capsule import Capsule
from orphee.crypto import P, hmac_sign, hmac_verify, sha256
from orphee.model import BigramMemory
from orphee.quorum import DeathQuorum, Notary
from orphee.shamir import reconstruct, reshare, split
from orphee.tokens import TokenChain, verify_burn


class TestShamir(unittest.TestCase):
    def test_reconstruct_with_k(self):
        secret = secrets.randbelow(P - 1) + 1
        fr = split(secret, n=5, k=3)
        self.assertEqual(reconstruct([fr[1], fr[3], fr[5]], 3), secret)

    def test_below_threshold_fails(self):
        secret = secrets.randbelow(P - 1) + 1
        fr = split(secret, n=5, k=3)
        with self.assertRaises(ValueError):
            reconstruct([fr[1], fr[2]], 3)

    def test_reshare_preserves_secret(self):
        secret = secrets.randbelow(P - 1) + 1
        fr = split(secret, n=5, k=3)
        fr2 = reshare(fr, n=4, k=3)
        self.assertEqual(reconstruct(list(fr2.values())[:3], 3), secret)
        self.assertNotEqual(fr, fr2)


class TestTokens(unittest.TestCase):
    def test_burn_all_and_verify(self):
        chain = TokenChain(10)
        for i in range(10):
            tok = chain.burn()
            self.assertTrue(verify_burn(chain.root, tok, i + 1))
        self.assertIsNone(chain.burn())
        self.assertEqual(chain.remaining(), 0)

    def test_cannot_forge_unburned(self):
        chain = TokenChain(10)
        tok = chain.burn()
        self.assertTrue(verify_burn(chain.root, tok, 1))
        self.assertFalse(verify_burn(chain.root, tok, 2))  # mauvais index


class TestCapsule(unittest.TestCase):
    TEXT = "Le pain de la cave, la soupe aux poireaux, les pommiers du jardin. " * 5

    def test_full_cycle(self):
        cap = Capsule.seal(self.TEXT, n_fragments=5, k_threshold=3, n_tokens=3)
        self.assertFalse(cap.opened)
        self.assertTrue(cap.open(["a", "b", "c"], 1))
        for _ in range(3):
            self.assertIsNotNone(cap.ask("question ?"))
        self.assertTrue(cap.closed)
        self.assertIsNone(cap.ask("trop tard"))
        cert = cap.deletion_certificate(destroyed=5)
        self.assertEqual(cert["queries_answered"], 3)
        self.assertEqual(cert["fragments_destroyed"], 5)

    def test_log_signatures_and_tokens(self):
        cap = Capsule.seal(self.TEXT, n_tokens=5)
        cap.open(["a", "b", "c"], 1)
        rec = cap.ask("bonjour grand-mère")
        self.assertTrue(hmac_verify(cap.sign_key, rec.signed_payload(), rec.signature))
        self.assertTrue(cap.verify_token(rec))
        self.assertTrue(cap.verify_log())

    def test_proof_of_life_blocks_opening(self):
        cap = Capsule.seal(self.TEXT, n_tokens=5)
        key = secrets.token_bytes(32)
        pol = hmac_sign(key, b"proof-of-life:7")
        self.assertFalse(cap.open(["a", "b", "c"], 7, proof_of_life=pol, emitter_key=key))

    def test_tampered_answer_detected(self):
        cap = Capsule.seal(self.TEXT, n_tokens=5)
        cap.open(["a", "b", "c"], 1)
        rec = cap.ask("question")
        rec.answer = "RÉPONSE FORGÉE"
        self.assertFalse(hmac_verify(cap.sign_key, rec.signed_payload(), rec.signature))


class TestQuorum(unittest.TestCase):
    def test_quorum_and_veto(self):
        notaries = [Notary(f"n{i}", secrets.token_bytes(32)) for i in range(4)]
        q = DeathQuorum(notaries, m=3, veto_epochs=2)
        atts = {n.name: n.attest_death("e", 1) for n in notaries[:3]}
        self.assertTrue(q.check(atts, "e", 1))
        self.assertFalse(q.check(atts, "e", 2))  # mauvaise époque
        key = secrets.token_bytes(32)
        pol = q.proof_of_life(key, 1)
        self.assertTrue(q.is_proof_of_life_valid(key, 1, pol))
        self.assertFalse(q.is_proof_of_life_valid(key, 2, pol))


if __name__ == "__main__":
    unittest.main()
