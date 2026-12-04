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
| Mémoire locale (CamemBERT QA) | `orphee/lm.py` | réponse bornée au texte scellé |
| Capsule scellée + engagement SHA-256 | `orphee/capsule.py` | preuve d'existence sans révélation |
| Capital de N jetons (chaîne de hachage) | `orphee/tokens.py` | preuve de budget, non rechargeable |
| Réponses signées HMAC (stand-in zkML) | `orphee/capsule.py` | preuve de fidélité (journal vérifiable) |
| Partage de Shamir k/n + re-fragmentation proactive | `orphee/shamir.py` | une fuite à t est inutile à t+1 |
| Quorum de décès m/n + délai de veto + preuve de vie | `orphee/quorum.py` | le mort ne décide pas seul |
| Certificat d'effacement à la fermeture | `orphee/capsule.py` | preuve de disparition |

## Lancer

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m orphee.demo
.venv\Scripts\python -m orphee.demo --toy
.venv\Scripts\python -m unittest discover -s tests -v
```

Le modèle par défaut est `cmarkea/distilcamembert-base-qa` (CPU). Premier
lancement : téléchargement d'environ 300 Mo. Le venv isole `tokenizers` et
`huggingface-hub` des autres outils Python de la machine. `--toy` garde le
bigramme, sans réseau.

## Limites honnêtes du prototype

- La « preuve de fidélité » est un journal signé HMAC (élément sécurisé simulé),
  pas une preuve ZK d'inférence.
- Le modèle local est un CamemBERT de question-réponse. Les mots de la question
  désignent une phrase du texte scellé, puis le modèle en extrait le passage.
  Il ne rédige pas une parole libre. Les poids sont publics : le secret, c'est
  le texte de vie.
- `--toy` conserve le bigramme d'origine, utile pour les tests sans réseau.
