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

## Plateforme (API + web)

Une seule commande sert l'API FastAPI et l'interface :

```bash
.venv\Scripts\python -m pip install -r requirements.txt -r server\requirements.txt
.venv\Scripts\python launch.py
```

Puis ouvrez **http://127.0.0.1:8080** — page publique, connexion cabinet, fiche
client (sceau, quorum de notaires, questions, certificat) et vérification
publique `#/verifier` sans compte.

- Backend : SQLite, sessions par jeton, moteur capsule Python (`orphee/`).
- Front : `web/js/app.js` branché sur l'API réelle (`web/js/api.js`).
- Tests API : `PYTHONPATH=server;.venv\Scripts\python -m pytest server/tests -q`
  (désactivez l'autoload pytest si xonsh interfère).
- Accès démo dans l'écran de connexion : cabinet fictif + texte de vie type
  succession Bordeaux.

### Identités séparées : cabinet et notaire

Deux populations d'identités, deux jetons, deux portails.

| Acteur | Ce qu'il peut faire | Ce qu'il ne peut pas |
|---|---|---|
| Cabinet | créer un client, sceller, adresser une demande nominative, ouvrir, interroger, fermer | signer une attestation, accéder au portail notaire |
| Notaire | recevoir ses demandes, signer ou refuser, voir l'émetteur et l'engagement | voir le texte scellé, accéder aux clients du cabinet |

```text
POST /api/notaries/register        créer un accès notaire (nom, étude, email, mot de passe)
POST /api/notaries/login           jeton notaire
GET  /api/notaries/requests        demandes qui me sont adressées
POST /api/notaries/requests/{id}/sign      signer l'attestation de décès
POST /api/notaries/requests/{id}/decline   refuser
POST /api/clients/{id}/attestation-requests  le cabinet adresse une demande
GET  /api/clients/{id}/attestation-requests  suivi des demandes
```

Règles appliquées côté serveur : une attestation n'existe que si le notaire est
inscrit, actif, et signe lui-même la demande qui lui est nommément adressée.
Le quorum compte les signatures valides, pas les noms saisis par le cabinet.
Un notaire suspendu ne peut plus signer. Le veto court dès la première signature.

### Une question, plusieurs réponses

La capsule ne choisit pas une version à la place de l'héritier.

- Jusqu'à **3 passages** sont cités, classés puis rendus dans l'ordre du document.
- **Un seul jeton** est consommé, quel que soit le nombre d'extraits.
- La **signature couvre le dossier complet** (rangs + textes + jeton).
- Si aucun passage n'atteint le seuil de pertinence, la réponse est
  `answered: false` et **le jeton n'est pas brûlé**.
- Les contradictions du texte apparaissent au lieu d'être arbitrées : deux
  lettres qui se contredisent donnent deux extraits.

## Limites honnêtes du prototype

- La « preuve de fidélité » est un journal signé HMAC (élément sécurisé simulé),
  pas une preuve ZK d'inférence.
- Le modèle local est un CamemBERT de question-réponse. Les mots de la question
  désignent une phrase du texte scellé, puis le modèle en extrait le passage.
  Il ne rédige pas une parole libre. Les poids sont publics : le secret, c'est
  le texte de vie.
- `--toy` conserve le bigramme d'origine, utile pour les tests sans réseau.

## Déploiement (Docker)

L'image ne contient que l'API et la plateforme web (pas de torch) :

```bash
cp .env.example .env
# renseignez ORPHEE_SECRET_KEY : openssl rand -hex 32
docker build -t orphee .
docker run -d --name orphee --env-file .env -p 8080:8080 \
  -v orphee-data:/app/data orphee
```

- `ORPHEE_SECRET_KEY` est **obligatoire** : elle signe les sessions et dérive
  la clé de chiffrement au repos des textes de vie. Générée une fois puis
  conservée, sinon les capsules déjà scellées deviennent illisibles.
- Les données SQLite persistent dans le volume `/app/data`.
- `ORPHEE_DEMO=0` masque l'accès démo en production.
- Santé : `GET /api/health`. Derrière un proxy TLS (Caddy, Nginx), pointez-le
  sur le port 8080.

