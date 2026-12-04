# ORPHÉE — prototype

> « On n'hérite pas des réponses. On hérite du droit de questionner. »

Transmission d'une mémoire artificielle personnelle sous forme de **capsule
scellée non copiable** : on n'hérite que d'un **droit de question à budget
fini** ; chaque réponse est journalisée et signée, chaque question **brûle
irréversiblement un jeton**, et l'extinction produit un **certificat
d'effacement** vérifiable par tous — sans qu'aucune donnée brute n'ait jamais
été transmise.

## Mécanismes implémentés

| Mécanisme | Fichier | Preuve |
|---|---|---|
| Capsule scellée + engagement SHA-256 | `orphee/capsule.py` | preuve d'existence sans révélation |
| Capital de N jetons (chaîne de hachage) | `orphee/tokens.py` | preuve de budget, non rechargeable |
| Réponses signées HMAC (stand-in zkML) | `orphee/capsule.py` | preuve de fidélité (journal vérifiable) |
| Partage de Shamir k/n + re-fragmentation proactive | `orphee/shamir.py` | une fuite à t est inutile à t+1 |
| Quorum de décès m/n + délai de veto + preuve de vie | `orphee/quorum.py` | le mort ne décide pas seul |
| Certificat d'effacement à la fermeture | `orphee/capsule.py` | preuve de disparition |

## Lancer

```bash
python -m orphee.demo          # démo complète (10 min)
python -m unittest discover -s tests -v   # tests
```

Aucune dépendance externe : bibliothèque standard Python uniquement.

## Limites honnêtes du prototype

- La « preuve de fidélité » est un journal signé HMAC (élément sécurisé simulé),
  pas une preuve ZK d'inférence (zkML) — la vérification optimiste avec fenêtre de
  contestation est la piste réelle.
- Le modèle est un bigramme toy ; en production ce serait un modèle entraîné sous
  confidentialité différentielle à ε borné et attesté.
