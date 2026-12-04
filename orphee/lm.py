"""Mémoire locale : modèle de question-réponse français.

Le texte de vie reste dans la capsule. Les mots de la question désignent une
phrase scellée, puis CamemBERT en extrait le passage. Il n'invente pas de
fait hors de ce texte. Les poids sont publics et ne font pas partie du secret.

Sur le récit entier, la tête QA recolle la dernière phrase : on ne lui donne
donc qu'une phrase à la fois.
"""

from __future__ import annotations

import os
import re
from typing import Dict, List, Optional, Tuple

DEFAULT_MODEL = "cmarkea/distilcamembert-base-qa"

_WORD = re.compile(r"[a-zàâäéèêëîïôöùûüç0-9']+", re.I)
_STOP = {
    "que", "qui", "quoi", "dont", "où", "ou", "comment", "quand", "quel", "quelle",
    "quels", "quelles", "dans", "avec", "pour", "sans", "sous", "sur", "par",
    "une", "des", "les", "aux", "est", "était", "etait", "suis", "es", "sont",
    "été", "ete", "tu", "toi", "ton", "tes", "mon", "mes", "elle", "ils", "nous",
    "vous", "pas", "plus", "moins", "très", "tres", "tout", "toute", "tous",
    "cette", "ceci", "cela", "comme", "mais", "donc", "puis", "alors", "aussi",
    "être", "etre", "avoir", "fait", "faire", "dire", "veux", "veut", "raconte",
    "moi", "toujours", "jamais", "encore", "chez", "vers", "entre",
}


def unique_memory(text: str) -> str:
    """Retire une répétition exacte du même bloc (ancien artifice du bigramme)."""
    t = " ".join(text.split())
    for n in (4, 3, 2):
        if len(t) % n == 0:
            block = t[: len(t) // n]
            if block * n == t:
                return block.strip()
    return text.strip()


def content_word_list(text: str) -> List[str]:
    out: List[str] = []
    seen = set()
    for word in _WORD.findall(text.lower()):
        if len(word) < 3 or word in _STOP or word in seen:
            continue
        seen.add(word)
        out.append(word)
    return out


def content_words(text: str) -> set:
    return set(content_word_list(text))


def sentences(text: str) -> List[str]:
    flat = unique_memory(text).replace("\n", " ")
    parts = re.split(r"(?<=[.!?])\s+", flat)
    return [p.strip() for p in parts if p.strip()]


def select_sentence(question: str, text: str) -> Optional[str]:
    """Phrase du texte qui partage les mots les plus tôt dans la question."""
    sents = sentences(text)
    q_words = content_word_list(question)
    best: Optional[Tuple[int, int, str]] = None
    for sent in sents:
        words = content_words(sent)
        hits = [w for w in q_words if w in words]
        if not hits:
            continue
        cand = (len(hits), -q_words.index(hits[0]), sent)
        if best is None or cand[:2] > best[:2]:
            best = cand
    return None if best is None else best[2]


class LocalMemory:
    """CamemBERT QA. Le contexte passé au modèle est une phrase scellée."""

    def __init__(self, model_id: str = DEFAULT_MODEL) -> None:
        self.model_id = model_id
        self.life_text = ""
        self._tok = None
        self._model = None
        self._torch = None
        self._cache: Dict[str, str] = {}

    def train(self, text: str) -> None:
        self.life_text = text.strip()
        self._cache.clear()

    def load(self) -> None:
        if self._model is not None:
            return
        os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
        try:
            import torch
            from transformers import AutoModelForQuestionAnswering, AutoTokenizer
        except ImportError as exc:
            raise RuntimeError(
                "Le modèle local a besoin de torch et transformers dans le venv "
                "(.venv\\Scripts\\python). Sinon : python -m orphee.demo --toy. "
                f"Détail : {exc}"
            ) from exc
        self._torch = torch
        self._tok = AutoTokenizer.from_pretrained(self.model_id)
        self._model = AutoModelForQuestionAnswering.from_pretrained(self.model_id)
        self._model.eval()

    def _span(self, question: str, ctx: str) -> Tuple[str, float]:
        torch = self._torch
        enc = self._tok(
            question,
            ctx,
            return_tensors="pt",
            truncation="only_second",
            max_length=512,
        )
        with torch.no_grad():
            out = self._model(**enc)
        seq = enc.sequence_ids(0)
        start_logits = out.start_logits[0]
        end_logits = out.end_logits[0]
        n = int(start_logits.shape[0])
        k = min(8, n)
        starts = torch.topk(start_logits, k=k).indices.tolist()
        ends = torch.topk(end_logits, k=k).indices.tolist()
        best: Optional[Tuple[int, int]] = None
        best_score = float("-inf")
        for s in starts:
            if seq[s] != 1:
                continue
            for e in ends:
                if seq[e] != 1 or e < s or (e - s) > 48:
                    continue
                score = float(start_logits[s] + end_logits[e])
                if score > best_score:
                    best_score = score
                    best = (s, e)
        if best is None:
            return "", 0.0
        s, e = best
        prob = float(
            torch.softmax(start_logits, dim=-1)[s]
            * torch.softmax(end_logits, dim=-1)[e]
        )
        text = self._tok.decode(
            enc["input_ids"][0][s : e + 1], skip_special_tokens=True
        ).strip()
        return text, prob

    def answer(self, question: str, max_words: int = 80) -> str:
        cached = self._cache.get(question)
        if cached is not None:
            return cached
        sent = select_sentence(question, self.life_text)
        if sent is None:
            result = "Ce souvenir n'est pas dans la capsule."
            self._cache[question] = result
            return result
        self.load()
        span, _prob = self._span(question, sent)
        result = span if len(span.split()) >= 4 else sent
        sents = sentences(self.life_text)
        idx = sents.index(sent)
        if idx + 1 < len(sents) and len(sents[idx + 1].split()) <= 8:
            result = result.rstrip() + " " + sents[idx + 1]
        result = " ".join(result.replace("«", "").replace("»", "").split())
        result = result.replace(" .", ".").replace(" ,", ",")
        if result and result[-1] not in ".!?":
            result += "."
        words = result.split()
        if len(words) > max_words:
            result = " ".join(words[:max_words]) + "."
        self._cache[question] = result
        return result

    def to_dict(self) -> dict:
        return {"life_text": self.life_text, "model_id": self.model_id}

    @classmethod
    def from_dict(cls, d: dict) -> "LocalMemory":
        m = cls(d.get("model_id") or DEFAULT_MODEL)
        m.life_text = d.get("life_text") or ""
        return m
