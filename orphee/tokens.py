"""Capital de questions : chaîne de hachage à usage unique (hash chain).

Le secure element détient un secret s. Les jetons sont t_i = H^(N-i)(s) :
- la racine t_0 (root) est publiée dans l'engagement ;
- révéler le jeton t_i permet à quiconque de vérifier H^i(t_i) == root ;
- la fonction de hachage étant à sens unique, aucun jeton non consommé
  ne peut être déduit des jetons déjà brûlés ;
- non rechargeable, non duplicable, non cessible : un jeton brûlé est brûlé.
"""

from __future__ import annotations

import hashlib
import secrets
from typing import List, Optional

from .crypto import sha256


def _h(x: str) -> str:
    return sha256(x.encode())


class TokenChain:
    """Émetteur : détient le secret, publie la racine, distribue les jetons."""

    def __init__(self, n: int, secret: Optional[str] = None):
        if n <= 0:
            raise ValueError("N doit être positif")
        self.n = n
        self._secret = secret or secrets.token_hex(32)
        # t_N = H(s), t_{i} = H(t_{i+1}) ; on stocke la chaîne complète côté émetteur.
        self._chain: List[str] = [self._secret]
        for _ in range(n):
            self._chain.append(_h(self._chain[-1]))
        self.root = self._chain[-1]  # = t_0, publié dans l'engagement
        self._burned: List[int] = []  # indices des jetons consommés (0-based, t_0 d'abord)

    def peek(self, index: int) -> str:
        """Jeton d'indice `index` (0 = premier dépensé), sans le brûler."""
        return self._chain[self.n - 1 - index]

    def burn(self) -> Optional[str]:
        """Brûle le prochain jeton. Retourne None si le capital est à zéro."""
        if self.remaining() == 0:
            return None
        index = self.n - len(self._burned) - 1  # t_i avec i = n - (brûlés+1)
        token = self._chain[index]
        self._burned.append(index)
        return token

    def remaining(self) -> int:
        return self.n - len(self._burned)


def verify_burn(root: str, token: str, index: int) -> bool:
    """Vérification publique : H^index(token) == root ?"""
    t = token
    for _ in range(index):
        t = _h(t)
    return t == root
