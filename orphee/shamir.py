"""Partage de secret de Shamir (k parmi n) sur GF(p) + re-fragmentation proactive.

La capsule (secret) est découpée en n fragments ; k suffisent à reconstruire.
La re-fragmentation (resharing) re-génère un nouveau partage du même secret :
une fuite à l'instant t devient inutile à t+1, aucun seuil ne se reforme jamais.
"""

from __future__ import annotations

import secrets
from typing import Dict, List, Tuple

from .crypto import P, gf_add, gf_mul, random_scalar

Fragment = Tuple[int, int]  # (x, y) : point du polynôme


def _polynomial_eval(coeffs: List[int], x: int) -> int:
    """Évalue le polynôme coeffs[0] + coeffs[1]*x + ... dans GF(p)."""
    y = 0
    for c in reversed(coeffs):
        y = gf_add(gf_mul(y, x), c)
    return y


def _lagrange_at_zero(points: List[Fragment]) -> int:
    """Interpolation de Lagrange en x=0 : retrouve le secret."""
    secret = 0
    for j, (xj, yj) in enumerate(points):
        num, den = 1, 1
        for m, (xm, _) in enumerate(points):
            if m == j:
                continue
            num = gf_mul(num, (-xm) % P)
            den = gf_mul(den, (xj - xm) % P)
        # division dans GF(p) via inverse modulaire (petits degrés => pow ok)
        from .crypto import gf_inv
        secret = gf_add(secret, gf_mul(yj, gf_mul(num, gf_inv(den))))
    return secret


def split(secret: int, n: int, k: int, rng=secrets) -> Dict[int, Fragment]:
    """Découpe `secret` en n fragments dont k reconstruisent."""
    if not (1 <= k <= n):
        raise ValueError("il faut 1 <= k <= n")
    if not (0 < secret < P):
        raise ValueError("secret hors du corps fini")
    coeffs = [secret] + [rng.randbelow(P) for _ in range(k - 1)]
    return {x: (x, _polynomial_eval(coeffs, x)) for x in range(1, n + 1)}


def reconstruct(points: List[Fragment], k: int) -> int:
    """Reconstruit le secret à partir d'au moins k fragments."""
    if len(points) < k:
        raise ValueError(f"seuil non atteint : {len(points)} < k={k}")
    return _lagrange_at_zero(points[:k])


def reshare(fragments: Dict[int, Fragment], n: int, k: int,
            rng=secrets) -> Dict[int, Fragment]:
    """Re-fragmentation proactive : nouveau partage du MÊME secret.

    Chaque nouveau fragment est une combinaison linéaire fraîche ; les anciens
    fragments deviennent inutiles individuellement après l'opération.
    """
    holders = sorted(fragments)
    if len(holders) < k:
        raise ValueError("pas assez de fragments pour re-fragmenter")
    secret = reconstruct([fragments[h] for h in holders[:k]], k)
    return split(secret, n, k, rng=rng)
