# InchTechs — Plateforme de portfolios pour chercheurs

Application web permettant à des chercheurs de présenter leur profil, leurs projets, publications, cours,
distinctions et médias, avec un espace d'administration pour gérer les comptes, les abonnements et les statistiques.

- **Frontend** : Next.js 16 (React 19, Tailwind CSS), interface bilingue français / anglais
- **Backend** : FastAPI, SQLAlchemy, Alembic
- **Base de données** : PostgreSQL 16
- **E-mails** : Brevo (activation de compte, réinitialisation du mot de passe)
- **Déploiement** : l'application n'est pas hébergée pour le moment ; une configuration pour Render est fournie dans `backend/Portfolio/render.yaml`

## Structure du dépôt

```
backend/Portfolio/            API FastAPI
  main.py                     point d'entrée de l'application
  auth/                       authentification, jetons, droits d'accès
  routes/                     endpoints de l'API
  models/  schemas/           modèles SQLAlchemy et schémas Pydantic
  migrations/                 migrations Alembic
  scripts/insert_admin.py     création du premier administrateur
  tests/                      tests automatisés
frontend/Frontend portfolio/portfolio/
  src/app/                    pages (Next.js, App Router)
  src/components/             composants
  src/lib/                    accès à l'API (api.ts, authFetch.ts)
  src/locales/                traductions
```

## Prérequis

- Python 3.11
- Node.js 20 ou plus récent
- PostgreSQL 16 (ou Docker Desktop)
- Un compte Brevo si vous voulez tester l'envoi des e-mails

## Lancer le projet en local

### 1. Base de données

Créez une base `inchtechs_db` et un utilisateur PostgreSQL. L'exemple de configuration utilise `admin` / `admin`,
à réserver au développement local.

### 2. Backend

Dans PowerShell :

```powershell
cd backend\Portfolio
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Ouvrez ensuite `.env` et renseignez au minimum `DATABASE_URL_LOCAL`, `SECRET_KEY` et `SESSION_SECRET_KEY`
(voir le tableau plus bas). Puis appliquez les migrations et démarrez l'API :

```powershell
alembic upgrade head
uvicorn main:app --reload
```

L'API écoute sur http://localhost:8000. Vérification : http://localhost:8000/health doit répondre
`{"status":"healthy", ...}`.

### 3. Premier administrateur

```powershell
$env:ADMIN_EMAIL = "vous@exemple.com"
$env:ADMIN_PASSWORD = "un mot de passe d'au moins 12 caractères"
python scripts\insert_admin.py
```

### 4. Frontend

Dans un second terminal :

```powershell
cd "frontend\Frontend portfolio\portfolio"
npm install
npm run dev
```

Le site est disponible sur http://localhost:3000. Par défaut, il appelle l'API sur http://localhost:8000
(modifiable avec `NEXT_PUBLIC_API_URL`).

## Variables d'environnement (backend)

| Variable | Rôle |
| --- | --- |
| `ENV` | `local`, `docker` ou `production` |
| `DATABASE_URL_LOCAL` / `DATABASE_URL_DOCKER` | Connexion PostgreSQL selon l'environnement |
| `DATABASE_URL` | Connexion PostgreSQL en hébergement (prioritaire sur les deux précédentes) |
| `SECRET_KEY` | Clé de signature des jetons. **Obligatoire en production** |
| `SESSION_SECRET_KEY` | Clé de session. **Obligatoire en production** |
| `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS` | Durée de vie des sessions (15 min / 7 jours par défaut) |
| `BREVO_API_KEY` | Clé de l'API d'envoi d'e-mails |
| `FRONTEND_URL` | Adresse publique du site (liens des e-mails, origines autorisées) |
| `COOKIE_SECURE`, `COOKIE_SAMESITE` | `false` / `lax` en local ; `true` / `none` en production si le site et l'API sont sur deux domaines |
| `RATE_LIMIT_PER_MINUTE` | Requêtes autorisées par minute et par adresse IP (300 par défaut) |
| `AUTH_RATE_LIMIT_PER_MINUTE` | Requêtes de connexion, inscription et mot de passe oublié par minute et par IP (10 par défaut) |
| `TRUSTED_PROXY_HOPS` | Nombre de proxys de confiance devant l'API (0 par défaut ; 1 sur Render) |
| `PAYMENT_MODE` | `demo` pour activer le paiement simulé en production (désactivé par défaut hors local) |
| `PREMIUM_PRICE_XAF` | Prix mensuel de l'abonnement PREMIUM, imposé par le serveur (5000 par défaut) |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Utilisées uniquement par `scripts/insert_admin.py` |

Pour générer une clé secrète :

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Ne versionnez jamais le fichier `.env`.

## Sécurité

- Sessions par cookies `HttpOnly` (jeton d'accès de 15 minutes, jeton de rafraîchissement de 7 jours), sans
  jeton dans le stockage du navigateur.
- Protection CSRF par en-tête obligatoire sur les requêtes qui modifient des données.
- Mots de passe hachés avec bcrypt ; réinitialisation par lien à usage unique valable 30 minutes
  (jeton stocké uniquement sous forme d'empreinte), limitée à 3 demandes par heure et par compte.
- Les sessions existantes sont révoquées lors d'un changement ou d'une réinitialisation de mot de passe.
- Contrôle des droits sur les ressources : un chercheur ne peut modifier que ses propres données.
- En-têtes de sécurité HTTP côté frontend.

## Tests

```powershell
cd backend\Portfolio
python -m pytest tests -q
```

Quelques tests anciens (liés à PostgreSQL et au limiteur de débit) échouent encore et restent à corriger.

## Déploiement (si vous hébergez l'application)

Le fichier `backend/Portfolio/render.yaml` décrit le service de l'API pour Render ; une autre plateforme convient aussi. Avant la mise en ligne :

1. Définir `SECRET_KEY`, `SESSION_SECRET_KEY`, `DATABASE_URL`, `FRONTEND_URL` et `BREVO_API_KEY`.
2. Pour un site et une API sur deux domaines : `COOKIE_SECURE=true` et `COOKIE_SAMESITE=none`.
3. Exécuter `alembic upgrade head` sur la base de production.
4. Créer l'administrateur avec `scripts/insert_admin.py`, puis supprimer tout compte de test.
5. Côté frontend, définir `NEXT_PUBLIC_API_URL` avec l'adresse de votre API. Sans cette variable, le site utilise par défaut l'API de démonstration codée dans `src/lib/api.ts`, qui n'est plus la vôtre.

## Auteur

Projet réalisé par Arnaud Noumedem Chabifor dans le cadre de son stage chez InchTech's SARL, Yaoundé.
