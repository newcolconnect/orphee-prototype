"""Modèle de mémoire personnelle (toy) : bigrammes sur le texte de vie.

Dans un déploiement réel, ce serait un LLM entraîné sur les données de
l'émetteur avec confidentialité différentielle (epsilon borné et attesté).
Ici : un modèle de langage bigramme entraîné sur un texte, suffisant pour
démontrer que « la capsule répond sans jamais exporter ses poids ».
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from typing import Dict, List


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-zàâäéèêëîïôöùûüç']+|.", text.lower())


class BigramMemory:
    def __init__(self) -> None:
        self.bigrams: Dict[str, Counter] = defaultdict(Counter)
        self.vocab: List[str] = []
        self.trained_tokens = 0

    def train(self, text: str) -> None:
        tokens = ["<s>"] + _tokenize(text) + ["</s>"]
        self.trained_tokens += len(tokens)
        for a, b in zip(tokens, tokens[1:]):
            self.bigrams[a][b] += 1
        self.vocab = sorted({t for t in tokens if t not in ("<s>", "</s>")})

    def answer(self, question: str, max_words: int = 30) -> str:
        """Génère une réponse déterministe à partir du hash de la question.

        La réponse provient uniquement des poids internes : aucune donnée
        d'entraînement n'est exportée, seulement une inférence.
        """
        seed = int(hashlib.sha256(question.encode()).hexdigest(), 16)
        # amorce : mot du vocabulaire le plus proche du hash de la question
        q_words = [w for w in _tokenize(question) if w in self.vocab]
        current = q_words[0] if q_words else self.vocab[seed % len(self.vocab)]
        out = [current]
        state = seed
        for _ in range(max_words):
            counter = self.bigrams.get(current)
            if not counter or current == "</s>":
                break
            # tirage déterministe pondéré par les fréquences
            state = (state * 6364136223846793005 + 1442695040888963407) % (2**64)
            total = sum(counter.values())
            r = state % total
            acc = 0
            nxt = "</s>"
            for word, c in counter.most_common():
                acc += c
                if r < acc:
                    nxt = word
                    break
            if nxt == "</s>":
                break
            out.append(nxt)
            current = nxt
        text = " ".join(out)
        return text[0].upper() + text[1:] + "." if text else "..."

    def to_dict(self) -> dict:
        return {
            "bigrams": {k: dict(v) for k, v in self.bigrams.items()},
            "vocab": self.vocab,
            "trained_tokens": self.trained_tokens,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "BigramMemory":
        m = cls()
        m.bigrams = defaultdict(Counter, {k: Counter(v) for k, v in d["bigrams"].items()})
        m.vocab = d["vocab"]
        m.trained_tokens = d["trained_tokens"]
        return m

    def serialize(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)

    @classmethod
    def deserialize(cls, s: str) -> "BigramMemory":
        return cls.from_dict(json.loads(s))
