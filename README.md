# HelpDesk IA

**Plateforme intelligente de gestion des tickets et d'assistance au support client**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![AI](https://img.shields.io/badge/AI-RAG%20%26%20Machine%20Learning-8B5CF6)
![Status](https://img.shields.io/badge/Status-In%20Development-orange)

## Présentation

HelpDesk IA est une plateforme de support client multi-organisation qui combine la gestion des tickets, le Machine Learning et l'intelligence artificielle générative afin d'assister les agents dans le traitement des demandes clients.

L'application permet aux organisations de centraliser leurs connaissances documentaires, de classifier automatiquement les tickets et de générer des propositions de réponse contextualisées à partir de leurs propres documents.

Contrairement à un chatbot entièrement autonome, HelpDesk IA adopte une approche **Human-in-the-Loop** : l'agent humain conserve le contrôle final sur les réponses proposées par l'intelligence artificielle.

## Objectifs du projet

- Centraliser et structurer les demandes de support client.
- Réduire le temps consacré à l'analyse des tickets.
- Automatiser la classification des demandes.
- Exploiter les connaissances documentaires des organisations.
- Générer des propositions de réponse contextualisées.
- Assurer la traçabilité des sources et des décisions humaines.
- Garantir l'isolation des données entre les organisations.

## Fonctionnalités principales

### Gestion des utilisateurs et des organisations

- Authentification sécurisée avec JWT.
- Gestion des rôles et des permissions.
- Demandes de création d'organisation.
- Approbation administrative des demandes.
- Invitation et inscription sécurisée des membres.
- Gestion des appartenances aux organisations.
- Désactivation et réactivation contrôlée des comptes.
- Notifications par email.

### Abonnements Free et Pro

| Limite | Free | Pro |
| --- | ---: | ---: |
| Prix mensuel fictif | 0 MAD | 99 MAD |
| Tickets par mois UTC | 200 | 10 000 |
| Documents opérationnels | 20 | 500 |
| Owner | 1 | 1 |
| Admins opérationnels | 1 | 5 |
| Agents opérationnels | 1 | 20 |
| Classification, RAG et réponses assistées | Inclus | Inclus |
| Capacité de tableau de bord | Standard | Avancée |

Toutes les organisations démarrent en Free. Le paiement Pro est une simulation académique. Le renouvellement est manuel et les ressources excédentaires peuvent être suspendues à échéance. La configuration de la maintenance et les vérifications figurent dans le [bilan de la phase 11](docs/mission-5-abonnements.md).

### Gestion des tickets

- Création et consultation des tickets.
- Affectation des tickets aux agents.
- Gestion des catégories, des urgences et des statuts.
- Suivi du traitement des demandes.
- Enregistrement des réponses finales.
- Isolation des tickets entre organisations.

### Base de connaissances et RAG

- Importation de documents PDF et Markdown.
- Extraction automatique du contenu textuel.
- Segmentation des documents en fragments.
- Génération d'embeddings multilingues avec MiniLM.
- Stockage vectoriel avec PostgreSQL et pgvector.
- Recherche documentaire par similarité cosinus.
- Identification des passages pertinents.
- Conservation des références documentaires.
- Indexation asynchrone avec Redis et RQ.

### Classification automatique

- Prédiction de la catégorie du ticket.
- Identification de l'intention du client.
- Estimation du niveau d'urgence.
- Détection automatique de la langue.
- Entraînement sur le dataset Bitext Customer Support.
- Utilisation de modèles de Machine Learning.
- Conservation des corrections effectuées par les agents.

### Génération assistée des réponses

- Utilisation d'un modèle de langage local avec Ollama.
- Génération de réponses à partir des passages documentaires.
- Validation structurelle des sorties générées.
- Vérification des références aux sources.
- Mécanisme d'abstention.
- Acceptation, correction ou rejet des propositions.
- Conservation de l'historique des réponses et des validations.

## Architecture fonctionnelle

```mermaid
flowchart TD
    A[Création du ticket] --> B[API FastAPI]
    B --> C[PostgreSQL]
    B --> D[Redis / RQ]
    D --> E[Classification automatique]
    E --> F[Recherche documentaire]
    F --> G[MiniLM et pgvector]
    G --> H[Contexte documentaire]
    H --> I[Ollama - Qwen2.5]
    I --> J[Proposition de réponse]
    J --> K{Validation humaine}
    K -->|Accepter| L[Réponse finale]
    K -->|Corriger| L
    K -->|Rejeter| M[Réponse manuelle ou nouvelle proposition]
    L --> C
```

Ce diagramme représente le fonctionnement cible de la chaîne intelligente de traitement des tickets.

## Architecture technique

Le backend repose sur une architecture en couches permettant de séparer les responsabilités et de faciliter la maintenance.

| Couche | Responsabilité |
|---|---|
| Controllers | Exposition des endpoints REST |
| Services | Gestion de la logique métier |
| Repositories | Accès aux données |
| Models | Modèles ORM SQLAlchemy |
| Schemas | Validation et sérialisation des données |
| Core | Configuration et sécurité |
| AI | Recherche, classification et génération |
| Database | Connexion et gestion des sessions |
| Workers | Traitements asynchrones |

## Technologies utilisées

| Domaine | Technologies |
|---|---|
| Langage | Python 3.13 |
| Backend | FastAPI, Uvicorn |
| Base de données | PostgreSQL 16 |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Validation | Pydantic |
| Authentification | JWT, Argon2 |
| Machine Learning | Scikit-learn, Pandas, NumPy |
| Classification | TF-IDF, Linear SVM, Multinomial Naive Bayes |
| Embeddings | Sentence Transformers, MiniLM |
| Recherche vectorielle | pgvector |
| Intelligence artificielle générative | Ollama, Qwen2.5:1.5b |
| Traitements asynchrones | Redis, RQ |
| Extraction documentaire | pypdf |
| Messagerie de développement | Mailpit |
| Tests | Pytest, HTTPX |
| Conteneurisation | Docker, Docker Compose |
| Versionnement | Git, GitHub |

## Structure du projet

```text
HelpDesk-IA/
├── alembic/
│   └── versions/
├── app/
│   ├── ai/
│   │   ├── classification/
│   │   ├── generation/
│   │   └── retrieval/
│   ├── controllers/
│   ├── core/
│   ├── models/
│   ├── repositories/
│   ├── schemas/
│   ├── services/
│   ├── database.py
│   └── main.py
├── data/
├── docs/
├── evaluation/
├── scripts/
├── tests/
├── .env.example
├── .gitignore
├── alembic.ini
├── compose.yaml
├── compose.knowledge.yaml
├── compose.test.yaml
├── Dockerfile.knowledge
├── requirements.txt
├── requirements-ai.txt
└── README.md
```

## Installation et configuration

### Prérequis

- Python 3.13
- Git
- Docker Desktop avec Docker Compose
- Ollama
- Visual Studio Code recommandé
- Connexion Internet pour le téléchargement initial des dépendances et des modèles

### 1. Cloner le dépôt

```powershell
git clone https://github.com/Marwa-Maqsoudi/HelpDesk-IA.git
cd HelpDesk-IA
```

### 2. Créer un environnement virtuel

```powershell
py -3.13 -m venv .venv
```

### 3. Activer l'environnement virtuel

Sous Windows :

```powershell
.\.venv\Scripts\Activate.ps1
```

Sous Linux ou macOS :

```bash
source .venv/bin/activate
```

### 4. Installer les dépendances

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Installer PyTorch pour une exécution sur CPU :

```powershell
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
```

Installer les dépendances liées à l'intelligence artificielle :

```powershell
python -m pip install -r requirements-ai.txt
```

Vérifier l'installation :

```powershell
python -m pip check
```

### 5. Configurer les variables d'environnement

Créer le fichier local de configuration :

```powershell
Copy-Item .env.example .env
```

Renseigner les paramètres nécessaires dans `.env` :

- Connexion PostgreSQL.
- Configuration de l'authentification.
- Configuration SMTP.
- Connexion Redis.
- Chemins des modèles d'intelligence artificielle.
- Configuration Ollama.

Le fichier `.env` contient des informations sensibles et ne doit jamais être publié sur GitHub.

### 6. Télécharger les modèles d'intelligence artificielle

Télécharger le modèle d'embeddings MiniLM :

```powershell
python -m scripts.download_minilm
```

Télécharger le dataset Bitext :

```powershell
python -m scripts.download_bitext
```

Entraîner les modèles de classification :

```powershell
python -m scripts.train_classifiers
```

Télécharger le modèle génératif avec Ollama :

```powershell
ollama pull qwen2.5:1.5b
```

Vérifier sa disponibilité :

```powershell
ollama list
```

Les modèles téléchargés, les datasets volumineux et les documents privés ne sont pas versionnés dans le dépôt Git.

### 7. Démarrer les services Docker

```powershell
docker compose -f compose.yaml -f compose.knowledge.yaml up -d --build
```

Vérifier leur état :

```powershell
docker compose -f compose.yaml -f compose.knowledge.yaml ps
```

| Service | Port local | Utilisation |
|---|---:|---|
| PostgreSQL | 5432 | Stockage des données |
| Redis | 6379 | Files de traitements asynchrones |
| Mailpit SMTP | 1025 | Emails de développement |
| Mailpit Web | 8025 | Consultation des emails |
| Ollama | 11434 | Génération locale |
| FastAPI | 8000 | API REST |

Ollama fonctionne sur la machine hôte et non dans les conteneurs Docker du projet.

### 8. Appliquer les migrations

```powershell
python -m alembic upgrade head
```

Vérifier la révision actuelle :

```powershell
python -m alembic current
```

Pour une installation existante, effectuer une sauvegarde de la base de données avant toute nouvelle migration.

### 9. Lancer l'application

```powershell
python -m uvicorn app.main:app --reload
```

## Accès à l'application

| Interface | Adresse |
|---|---|
| API principale | http://127.0.0.1:8000 |
| Documentation Swagger | http://127.0.0.1:8000/docs |
| Documentation ReDoc | http://127.0.0.1:8000/redoc |
| Vérification de disponibilité | http://127.0.0.1:8000/health |
| Interface Mailpit | http://127.0.0.1:8025 |

## Intelligence artificielle

HelpDesk IA combine trois approches complémentaires.

### Machine Learning

Les modèles supervisés exploitent les données textuelles des tickets afin de prédire leur catégorie et leur intention.

L'entraînement repose sur le dataset Bitext Customer Support et sur des représentations textuelles TF-IDF.

### Retrieval-Augmented Generation (RAG)

La recherche documentaire permet de récupérer des fragments pertinents appartenant à la base de connaissances de l'organisation.

Ces fragments constituent le contexte transmis au modèle génératif.

### Large Language Model (LLM)

Qwen2.5:1.5b est exécuté localement avec Ollama afin de générer des propositions de réponse structurées.

Cette approche permet de limiter la dépendance aux services d'intelligence artificielle externes et de conserver localement le traitement des documents.

Les propositions générées restent soumises à une validation humaine.

## Évaluation expérimentale

### Recherche documentaire

Résultats obtenus sur un ensemble de 40 questions d'évaluation :

| Métrique | MiniLM | TF-IDF |
|---|---:|---:|
| Hit@1 | 45 % | 60 % |
| Hit@3 | 47,5 % | 72,5 % |
| Hit@5 | 47,5 % | 75 % |
| MRR@5 | 0,4625 | 0,66875 |

La référence TF-IDF dépasse actuellement MiniLM sur le corpus expérimental. L'optimisation de la recherche sémantique reste une perspective d'amélioration.

### Classification automatique

Les modèles de classification ont été entraînés et évalués sur le dataset Bitext.

Les métriques détaillées et les graphiques sont disponibles dans le dossier `evaluation/`.

### Génération assistée

Résultats obtenus avec Qwen2.5:1.5b et le prompt `helpdesk-rag-v2` :

| Indicateur | Résultat |
|---|---:|
| Scénarios évalués | 8 |
| Sorties JSON valides | 8/8 |
| Résultats satisfaisants | 3/8 |
| Résultats partiellement satisfaisants | 3/8 |
| Résultats non satisfaisants | 2/8 |
| Erreurs techniques | 0 |

Cette évaluation démontre la faisabilité technique de la génération locale, sans garantir la fiabilité générale des réponses.

## Tests et qualité logicielle

Les vérifications ciblées réalisées durant les quatre missions ont donné les résultats suivants :

| Module | Tests réussis |
|---|---:|
| Inscription et sécurité | 86 |
| Recherche documentaire | 10 |
| Classification automatique | 8 |
| Génération assistée | 4 |
| Total | 108 |

### Tests ciblés des composants IA

```powershell
python -m pytest -q tests/test_knowledge_extraction.py tests/test_knowledge_indexing.py
python -m pytest -q tests/test_ticket_classification.py
python -m pytest -q tests/test_ticket_answers.py
```

### Évaluations expérimentales

```powershell
python -m scripts.evaluate_retrieval
python -m scripts.evaluate_generation
```

### Tests d'intégration

Le fichier `compose.test.yaml` est prévu pour la mise en place ultérieure d'un environnement PostgreSQL isolé.

Les tests de concurrence et la suite complète nécessitant PostgreSQL ne doivent pas être exécutés sur la base principale sans configuration de test appropriée.

Les 108 tests réussis correspondent à des vérifications ciblées et non à une exécution complète de la suite.

## Sécurité et confidentialité

Le projet intègre plusieurs mécanismes de protection :

- Authentification par JWT.
- Hachage sécurisé des mots de passe.
- Contrôle des accès selon les rôles.
- Isolation des données entre organisations.
- Validation des données entrantes.
- Gestion sécurisée des invitations.
- Protection des informations sensibles dans `.env`.
- Stockage privé des documents importés.
- Vérification des références documentaires.
- Validation humaine des propositions générées.

Ces mécanismes constituent une première base de sécurité. Un audit complet reste nécessaire avant tout déploiement en production.

## Documentation technique

| Document | Description |
|---|---|
| [Mission 1 — Inscription et sécurité](docs/mission-1-inscription.md) | Comptes, organisations et invitations |
| [Mission 2 — Recherche documentaire](docs/mission-2-recherche.md) | Base de connaissances et RAG |
| [Mission 3 — Classification](docs/mission-3-classification.md) | Modèles de Machine Learning |
| [Mission 4 — Génération des réponses](docs/mission-4-reponses.md) | Ollama et validation humaine |
| [Mission 5 — Abonnements Free et Pro](docs/mission-5-abonnements.md) | Paiements simulés, quotas, échéances et notifications |
| [Intégration technique](docs/integration-phases-7-10.md) | Architecture, résultats et limites |

## État d'avancement

| Phase | Fonctionnalité | Statut |
|---|---|---|
| 1 à 6 | Fondations du backend | Implémentées |
| 7 | Inscription et sécurité | Implémentée |
| 8 | Base de connaissances et RAG | Implémentée |
| 9 | Classification automatique | Implémentée |
| 10 | Génération assistée des réponses | Implémentée |
| 11 | Abonnements Free et Pro | Backend implémenté, validation PostgreSQL et Mailpit à réaliser |
| 12 | Frontend et interfaces utilisateur | À venir |
| 13 | Tests, sécurité et qualité | À venir |
| 14 | Documentation et livrable final | À venir |

La validation complète de bout en bout du backend reste à réaliser.

## Limites actuelles

- Classification des catégories et intentions principalement adaptée aux demandes en anglais.
- Recherche sémantique nécessitant une optimisation.
- Détection imparfaite des ambiguïtés et des contradictions documentaires.
- Risque de réponses générées incomplètes ou insuffisamment fondées sur les sources.
- Tests de concurrence et démonstration intégrée non finalisés.
- Interfaces frontend encore en développement futur.

## Perspectives d'évolution

- Développement d'une interface utilisateur moderne.
- Tableaux de bord adaptés aux différents rôles.
- Amélioration des performances de recherche documentaire.
- Renforcement de la classification multilingue.
- Comparaison de différents modèles de langage.
- Optimisation de la sécurité et des performances.
- Préparation au déploiement.

## Équipe de développement

| Membre |
|---|
| Marwa Maqsoudi |
| Safaa Mounkid |
| Hafssa Bouam |

## Contexte académique

**Établissement :** ENSAM Casablanca — Université Hassan II de Casablanca

**Formation :** Master Technologies Immersives

**Module :** Programmation avancée Python

**Année universitaire :** 2026–2027

---

HelpDesk IA — Une approche intelligente, collaborative et responsable du support client.