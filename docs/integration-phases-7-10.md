# Intégration technique et validation du backend

## 1. Objectif

Ce document présente l'intégration des fonctionnalités développées durant les phases 7 à 10 du projet HelpDesk IA, une plateforme intelligente de gestion des tickets de support technique destinée aux organisations.

Ces phases couvrent quatre missions principales :

- Gestion sécurisée des comptes et des organisations.
- Recherche documentaire augmentée par intelligence artificielle (RAG).
- Classification automatique des tickets.
- Génération assistée des réponses avec validation humaine.

## 2. Architecture technique

| Composant | Technologie |
|---|---|
| API Backend | FastAPI |
| ORM | SQLAlchemy |
| Base de données | PostgreSQL 16 |
| Recherche vectorielle | pgvector |
| Migrations | Alembic |
| Traitements asynchrones | Redis et RQ |
| Embeddings | MiniLM multilingue |
| Classification | Scikit-learn, TF-IDF, SVM et Naive Bayes |
| Génération de réponses | Ollama et Qwen2.5:1.5b |
| Messagerie de développement | Mailpit |
| Conteneurisation | Docker Compose |
| Tests | Pytest |
| Versionnement | Git et GitHub |

## 3. Environnement d'exécution

L'environnement principal utilise la base de données `helpdesk_ia`.

Les migrations sont appliquées progressivement avec Alembic, en conservant les données existantes.

La dernière révision appliquée est :

`5abdaab39a71`

Les services PostgreSQL, Redis, Mailpit et Knowledge Worker sont exécutés avec Docker Compose. Ollama fonctionne localement sur la machine hôte.

### Démarrage des services

```powershell
docker compose -f compose.yaml -f compose.knowledge.yaml up -d
```

### Vérification des services

```powershell
docker compose -f compose.yaml -f compose.knowledge.yaml ps
```

### Vérification des migrations

```powershell
python -m alembic current
```

### Démarrage de l'API

```powershell
python -m uvicorn app.main:app --reload
```

L'interface Swagger est accessible à l'adresse :

http://127.0.0.1:8000/docs

L'interface Mailpit est accessible à l'adresse :

http://127.0.0.1:8025

Les paramètres de connexion et les informations sensibles sont conservés dans le fichier local `.env`, exclu du dépôt Git.

## 4. Intégration fonctionnelle

### Mission 1 — Inscription et gestion sécurisée des comptes

Cette mission introduit un processus contrôlé de création des organisations et de gestion des utilisateurs.

Fonctionnalités principales :

- Demandes de création d'organisation.
- Approbation ou rejet par le Platform Admin.
- Gestion des invitations.
- Inscription sécurisée des nouveaux membres.
- Réactivation contrôlée des comptes.
- Gestion des rôles et des permissions.
- Protection des accès aux organisations.
- Notifications par email.

Documentation : [Mission 1 — Inscription](mission-1-inscription.md)

### Mission 2 — Base documentaire et recherche RAG

Cette mission permet aux organisations de constituer leur propre base de connaissances.

Fonctionnalités principales :

- Importation de documents PDF et Markdown.
- Extraction et segmentation du contenu.
- Génération d'embeddings multilingues.
- Stockage vectoriel avec pgvector.
- Recherche sémantique par similarité cosinus.
- Traitement asynchrone des documents.
- Isolation documentaire entre organisations.
- Conservation des références documentaires.

Documentation : [Mission 2 — Recherche](mission-2-recherche.md)

### Mission 3 — Classification automatique des tickets

Cette mission automatise l'analyse initiale des tickets afin de faciliter le travail des agents.

Fonctionnalités principales :

- Prédiction de la catégorie.
- Identification de l'intention.
- Estimation de l'urgence.
- Détection de la langue.
- Traitement asynchrone.
- Conservation des corrections humaines.

Les modèles de classification ont été entraînés à partir du dataset Bitext Customer Support.

Documentation : [Mission 3 — Classification](mission-3-classification.md)

### Mission 4 — Génération assistée des réponses

Cette mission exploite les passages documentaires pertinents pour proposer des réponses aux agents de support.

Fonctionnalités principales :

- Génération locale avec Ollama.
- Utilisation du modèle Qwen2.5:1.5b.
- Validation structurelle des réponses.
- Vérification des références documentaires.
- Mécanisme d'abstention.
- Acceptation, correction ou rejet par un agent.
- Conservation de l'historique des propositions.
- Enregistrement des réponses manuelles.

Aucune proposition générée ne doit être considérée comme fiable sans validation humaine.

Documentation : [Mission 4 — Réponses](mission-4-reponses.md)

## 5. Pipeline fonctionnel

Le traitement intelligent d'un ticket suit le processus suivant :

1. Création du ticket.
2. Analyse et classification automatique.
3. Recherche des passages documentaires pertinents.
4. Construction du contexte documentaire.
5. Génération d'une proposition de réponse.
6. Validation structurelle et contrôle des références.
7. Consultation de la proposition par l'agent affecté.
8. Acceptation, correction ou rejet.
9. Enregistrement de la réponse finale et de son historique.

Ce processus représente le fonctionnement cible de la chaîne intégrée. Sa validation complète de bout en bout reste à réaliser.

## 6. Vérifications techniques

### Tests ciblés

| Mission | Tests réussis |
|---|---:|
| Inscription et sécurité | 86 |
| Recherche documentaire | 10 |
| Classification automatique | 8 |
| Génération des réponses | 4 |
| Total | 108 |

Ces résultats correspondent aux vérifications ciblées réalisées pendant l'intégration progressive des quatre missions. Ils ne constituent pas une exécution complète de la suite de tests.

La vérification des dépendances Python avec `pip check` n'a signalé aucune incompatibilité.

### Infrastructure

| Composant | État observé |
|---|---|
| PostgreSQL | Opérationnel |
| pgvector | Installé |
| Redis | Opérationnel |
| Mailpit | Opérationnel |
| Knowledge Worker | Démarré |
| MiniLM | Installé et évalué |
| Modèles Bitext | Entraînés |
| Ollama | Opérationnel |
| Qwen2.5:1.5b | Installé et évalué |
| Communication Worker – Ollama | Vérifiée avant la dernière reconstruction |
| Migrations Alembic | Appliquées |

## 7. Résultats expérimentaux

### Recherche documentaire

L'évaluation de la recherche sémantique a été réalisée sur 40 questions, distinctes des 10 questions utilisées pour la calibration.

| Métrique | MiniLM | TF-IDF |
|---|---:|---:|
| Hit@1 | 45 % | 60 % |
| Hit@3 | 47,5 % | 72,5 % |
| Hit@5 | 47,5 % | 75 % |
| MRR@5 | 0,4625 | 0,66875 |

La référence TF-IDF obtient de meilleurs résultats sur ce corpus. L'amélioration de la recherche sémantique constitue donc une perspective d'optimisation.

### Classification automatique

Les modèles entraînés permettent la prédiction des catégories et des intentions à partir du dataset Bitext.

Les résultats détaillés, les graphiques et les limites méthodologiques sont disponibles dans le dossier `evaluation/` et dans la documentation de la mission 3.

### Génération des réponses

L'évaluation du modèle Qwen2.5:1.5b avec le prompt `helpdesk-rag-v2` a produit les résultats suivants :

| Indicateur | Résultat |
|---|---:|
| Sorties JSON valides | 8/8 |
| Résultats satisfaisants | 3/8 |
| Résultats partiellement satisfaisants | 3/8 |
| Résultats non satisfaisants | 2/8 |
| Erreurs techniques | 0/8 |

Ces résultats démontrent la faisabilité technique de la génération locale, mais soulignent la nécessité d'une validation humaine.

## 8. Scénarios de démonstration

Deux organisations fictives sont utilisées pour préparer la démonstration du système.

### ShopEase

Organisation spécialisée dans le commerce électronique.

Scénarios proposés :

- Création et approbation d'une organisation.
- Invitation d'un agent.
- Importation de documents commerciaux.
- Création d'un ticket relatif à une livraison ou à un retour.
- Classification automatique.
- Recherche documentaire.
- Génération et validation d'une réponse.

### TechNova

Organisation spécialisée dans le support informatique.

Scénarios proposés :

- Importation de documentation technique.
- Création d'un ticket relatif à une erreur logicielle.
- Recherche des procédures de résolution.
- Génération d'une proposition de réponse.
- Vérification de l'isolation des données entre organisations.

Ces scénarios constituent un plan de validation fonctionnelle. Ils n'ont pas encore été exécutés intégralement.

## 9. Limites et perspectives d'amélioration

Les principales limites identifiées sont :

- Performance de la recherche sémantique inférieure à la référence TF-IDF sur le corpus actuel.
- Classification des catégories et intentions principalement adaptée à l'anglais.
- Estimation de l'urgence nécessitant une validation plus représentative.
- Difficultés du modèle génératif à détecter certaines ambiguïtés et contradictions.
- Risque de réponses incomplètes ou insuffisamment fondées sur les sources.
- Validation complète de la chaîne intégrée restant à réaliser.
- Tests de concurrence nécessitant une base PostgreSQL isolée non exécutés.

Les tests de concurrence ne doivent pas être exécutés sur la base principale.

## 10. Versionnement

Les quatre missions ont été intégrées dans la branche principale du dépôt GitHub.

| Mission | Commit |
|---|---|
| Inscription et sécurité | `11826d8` |
| Recherche documentaire | `8cf626e` |
| Classification automatique | `7f19d57` |
| Génération assistée des réponses | `d2e9fb7` |

Dépôt : https://github.com/Marwa-Maqsoudi/HelpDesk-IA

## 11. Conclusion

Les phases 7 à 10 ont permis d'implémenter les principales fonctionnalités intelligentes du backend de HelpDesk IA.

L'application dispose désormais d'une architecture associant gestion sécurisée des utilisateurs, recherche documentaire, classification automatique et génération assistée des réponses.

Les vérifications ciblées et les évaluations expérimentales constituent une première validation technique du prototype.

Les prochaines phases porteront sur l'intégration des interfaces utilisateur, l'évolution des fonctionnalités métier, la qualité logicielle et la préparation du livrable final.