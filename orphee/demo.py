"""Démo complète ORPHÉE en 10 minutes : la « grand-mère scellée ».

Scénario :
  1. Une grand-mère scelle sa mémoire (capsule + engagement public, N=50 jetons).
  2. Quorum de décès (3/4 notaires) + veto expiré -> ouverture.
  3. L'héritier pose 5 questions : réponses signées, jetons brûlés, solde public.
  4. Un porteur disparaît -> re-fragmentation proactive.
  5. Extinction du budget -> fermeture définitive + certificat d'effacement.

Lancement : python -m orphee.demo
"""

from __future__ import annotations

import json
import secrets

from .capsule import Capsule
from .quorum import DeathQuorum, Notary
from .crypto import hmac_sign, sha256

GRAND_MERE = """
Je suis née à Lyon en 1942, dans un appartement au-dessus de la boulangerie de
mon père. Pendant la guerre, nous cachions du pain dans la cave pour les
voisins. J'ai appris la couture avec ma mère, qui disait toujours : « un point
bien fait vaut mieux que dix points vite faits ». En 1965, j'ai rencontré
Marcel au bal du village. Nous avons planté trois pommiers dans le jardin de
la maison de la colline. Le premier s'appelle Rose. Marcel faisait des tartes
aux prunes le dimanche, et toute la famille venait. Quand les enfants sont
partis à Paris, j'ai commencé à écrire des lettres. Il ne faut jamais dire aux
enfants qu'on s'ennuie, il faut leur raconter une histoire. La recette de la
soupe de Marcel : des poireaux, une pomme de terre, du bouillon, et surtout
du persil frais à la fin. Je veux que mes petits-enfants sachent que la
happiness se cache dans les petites choses du quotidien.
"""

QUESTIONS = [
    "Où es-tu née et comment était la maison ?",
    "Que disait ta mère sur la couture ?",
    "Raconte-moi le jardin et les pommiers.",
    "Quelle était la recette de la soupe de Marcel ?",
    "Que veux-tu que tes petits-enfants retiennent ?",
]


def banner(t: str) -> None:
    print(f"\n=== {t} ===")


def main(argv=None) -> None:
    import argparse
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Démo ORPHÉE")
    parser.add_argument("--toy", action="store_true",
                        help="bigramme stdlib, sans téléchargement")
    parser.add_argument("--model", default="",
                        help="id Hugging Face (défaut : CamemBERT QA français)")
    args = parser.parse_args(argv)

    memory = None
    if not args.toy:
        from .lm import DEFAULT_MODEL, LocalMemory
        model_id = args.model or DEFAULT_MODEL
        print(f"Modèle : {model_id}")
        print("Chargement (premier passage : téléchargement, environ 300 Mo)...")
        memory = LocalMemory(model_id)
        memory.train(GRAND_MERE)
        memory.load()

    banner("1. SCEAU — la grand-mère scelle sa mémoire (N=50 jetons, k=3/5)")
    cap = Capsule.seal(GRAND_MERE, n_fragments=5, k_threshold=3, n_tokens=50,
                       quorum_m=3, veto_epochs=3, memory=memory)
    print(f"Engagement public (preuve d'existence) : {cap.commitment}")
    print(f"Racine des jetons (preuve de budget)   : {cap.root}")
    print(f"Seuil de reconstruction : {cap.k_threshold}/{cap.n_fragments} fragments")
    print("Le contenu de la capsule n'a jamais été révélé.")

    banner("2. QUORUM DE DÉCÈS + VETO — 3 attestations sur 4 notaires")
    notaries = [Notary(f"notaire-{i}", secrets.token_bytes(32)) for i in range(4)]
    quorum = DeathQuorum(notaries, m=3, veto_epochs=3)
    emitter_key = secrets.token_bytes(32)
    epoch = 1042
    atts = {n.name: n.attest_death("grand-mere-lyon", epoch) for n in notaries[:3]}
    print(f"Quorum atteint : {quorum.check(atts, 'grand-mere-lyon', epoch)} (3/4)")
    opened = cap.open(list(atts.values()), epoch, emitter_key=emitter_key)
    print(f"Veto expiré sans preuve de vie -> capsule ouverte : {opened}")

    # contre-démo : preuve de vie valide -> ouverture annulée
    cap2 = Capsule.seal(GRAND_MERE, n_tokens=50)
    pol = quorum.proof_of_life(emitter_key, epoch)
    blocked = cap2.open(list(atts.values()), epoch, proof_of_life=pol,
                        emitter_key=emitter_key)
    print(f"Contre-démo (preuve de vie à l'époque {epoch}) -> ouverture refusée : {not blocked}")

    banner("3. INTERROGATION — chaque question brûle un jeton irréversiblement")
    for q in QUESTIONS:
        rec = cap.ask(q)
        assert rec is not None
        ok_sig = cap.verify_log()
        ok_tok = cap.verify_token(rec)
        print(f"\nQ{rec.index + 1}: {q}")
        print(f"  R: {rec.answer}")
        print(f"  jeton brûlé vérifiable contre la racine : {ok_tok} | log signé valide : {ok_sig}")
        print(f"  solde public restant : {cap.remaining_tokens()}/{cap.n_tokens}")

    banner("4. RE-FRAGMENTATION — le porteur 2 disparaît")
    before = dict(cap.fragments)
    cap.remove_holder(2)
    after = dict(cap.fragments)
    changed = before != after
    print(f"Porteurs restants : {cap.holders} — fragments regénérés (anciens inutiles) : {changed}")

    banner("5. EXTINCTION — budget à zéro, fermeture définitive et certificat")
    while cap.remaining_tokens() > 0:
        cap.ask("question subsidiaire")
    cert = cap.deletion_certificate(destroyed=5)
    print(json.dumps({k: (v[:24] + "..." if isinstance(v, str) and len(v) > 24 else v)
                      for k, v in cert.items() if k != "payload"}, indent=2, ensure_ascii=False))
    print(f"\nCertificat d'effacement émis. Fragments détruits : {cert['fragments_destroyed']}")
    print("L'engagement reste vérifiable ; aucun seuil de reconstruction ne subsiste.")
    print("\n« On n'hérite pas des réponses. On hérite du droit de questionner. »")


if __name__ == "__main__":
    main()
