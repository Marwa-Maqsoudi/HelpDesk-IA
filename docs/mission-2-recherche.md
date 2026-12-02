# Phase 8 — Base de connaissances

Les documents appartiennent à une organisation. Un Owner ou un Admin peut
importer, désactiver ou relancer un fichier. Les membres actifs peuvent
consulter les documents et effectuer des recherches. Les doublons de fichiers
actifs sont refusés dans une même organisation. Les recherches s'effectuent sur
les fragments de documents actifs et prêts, avec distance cosinus exacte.

## Déploiement et vérification

1. Vérifier la disponibilité de pgvector dans une instance PostgreSQL 16 de
   test. Les révisions préparées sont `7cb29c162af1` et `31c7ad519f24`.
   L'instance principale actuelle utilise une image sans pgvector.
2. Installer le runtime facultatif de `requirements-ai.txt` et la distribution
   CPU de PyTorch appropriée à Python 3.13. Placer les fichiers d'une version
   vérifiée du modèle dans `data/models/minilm`. Le chargeur requiert que les
   fichiers soient disponibles localement et que le modèle fournisse des vecteurs
   de 384 dimensions ainsi qu'un tokenizer rapide. Épingler la révision installée
   et changer `EMBEDDING_MODEL_ID` si le modèle change.
3. Une fois PostgreSQL de test et la configuration validés, utiliser
   `compose.knowledge.yaml` avec la configuration Compose de l'instance de test.
   Le worker Linux et l'API doivent partager le répertoire des fichiers et
   utiliser la même file Redis ainsi que le même identifiant de modèle.
4. Dans Swagger, utiliser le préfixe `/organizations/{id}/knowledge`.
   Poster un multipart avec `file` à `/documents`, suivre son statut et
   poster `{"question":"Quels sont les délais ?","limit":5}` à `/search`.
   Après un DELETE du document, sa contribution à la recherche disparaît
   immédiatement. Une relance remet l'état à `pending`.

Les formats acceptés sont UTF-8 Markdown et PDF sans mot de passe. L'extraction
conserve les sections et les numéros de pages. Un PDF scanné sans couche texte
est signalé comme inexploitable. Après un arrêt abrupt du worker, le statut
`processing` peut être relancé au bout de dix minutes. Un seuil initial de 0,45
reste à calibrer sur des données d'évaluation. Les fichiers désactivés restent
sur le disque privé.

Les sources techniques sont la [fiche Sentence Transformers](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2),
les [instructions PyTorch](https://pytorch.org/get-started/locally/) et
le [dépôt de pgvector](https://github.com/pgvector/pgvector).

## A–B. Résumé et tâches

| Tâche | État |
| --- | --- |
| Import PDF/Markdown et sécurité des chemins | Implémentés |
| Indexation, fichier privé, relance et suppression logique | Implémentés, intégration SQLite avec encodeur simulé |
| Recherche pgvector et worker Redis/RQ | Transport Redis/RQ vérifié, pipeline pgvector à valider |
| Corpus et références | 10 documents et 50 passages attendus vérifiés |
| Comparaison TF-IDF | Exécutée hors base |
| Comparaison sémantique réelle | En attente de MiniLM et du runtime CPU |

## C–F. Fichiers et base de données

- `app/ai/retrieval/` contient validation, extraction, découpage, stockage, embeddings et référence TF-IDF. `app/models/knowledge.py` représente les documents et fragments. `app/repositories/knowledge_repository.py` prépare les requêtes filtrées par organisation et la distance cosinus.
- `app/services/knowledge_service.py` gère les autorisations et les transitions. `app/services/knowledge_indexing.py` orchestre le worker. Le contrôleur `app/controllers/knowledge_controller.py` et `app/schemas/knowledge.py` définissent l'API.
- `alembic/versions/31c7ad519f24_knowledge_documents.py` prépare l'extension pgvector, les deux tables, l'index d'organisation et de statut, l'index unique partiel anti-doublon et les contraintes de provenance. Les fragments référencent leur document. La dimension est 384. La migration a été inspectée en SQL hors ligne et reste à appliquer sur une instance compatible.
- `compose.knowledge.yaml`, `Dockerfile.knowledge`, `Dockerfile.knowledge.dockerignore` et `requirements-ai.txt` préparent le worker et le runtime. `compose.test.yaml` prépare une instance isolée. `.env.example`, `.gitignore`, `README.md`, `app/main.py` et `app/models/__init__.py` ont été adaptés.
- `scripts/generate_demo_corpus.py`, `scripts/download_minilm.py` et `scripts/evaluate_retrieval.py` préparent les données, le modèle et l'évaluation. `data/demo/` contient les sources et les fichiers générés. Les tests sont dans `tests/test_knowledge_extraction.py` et `tests/test_knowledge_indexing.py`. Aucun fichier supprimé.

## G. API

Toutes les routes exigent une adhésion active dans l'organisation du préfixe.

| Méthode | Suffixe | Accès et résultat |
| --- | --- | --- |
| POST | `/documents` | Owner/Admin, fichier multipart `file`, retour 202 |
| GET | `/documents` | Membres, liste paginée, filtrage facultatif par statut |
| GET | `/documents/{id}` | Membres, métadonnées sans chemin interne |
| DELETE | `/documents/{id}` | Owner/Admin, retour 204 |
| POST | `/documents/{id}/reprocess` | Owner/Admin, retourne la demande de traitement |
| POST | `/search` | Membres, liste de passages et de scores, liste vide en l'absence de source pertinente |

## H. Corpus et métriques

Le corpus bilingue couvre cinq documents par organisation. Les sources
sont en français et les questions sont en français ou en anglais. Les 50
questions positives ont un passage vérifié dans les fichiers. La répartition
est de 10 questions de calibration et 40 d'évaluation, plus quatre cas négatifs
distincts pour le hors sujet et l'étanchéité des organisations.

Le calcul TF-IDF effectué sur les pages PDF et sections Markdown donne 62,5 %
à @1, 70 % à @3, 85 % à @5 et 0,692 de MRR@5 sur l'évaluation. Chaque question
possède un passage attendu unique, donc Hit Rate@K équivaut ici à Recall@K.
L'évaluation de comparaison utilise le même découpage pour les deux moteurs
lorsque le tokenizer réel est disponible.

MiniLM multilingue est sous licence Apache 2.0, avec une fenêtre de 128 tokens
et 384 dimensions. Le script demande exclusivement les fichiers nécessaires.
Le principal fichier SafeTensors représente 471 Mo. [Fiche du modèle](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) [Fichiers du modèle](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/tree/main)

## I–K. Tests, sécurité et vérification

`python -m pytest -q tests/test_knowledge_extraction.py tests/test_knowledge_indexing.py`
a validé 10 cas locaux. Le test d'indexation utilise SQLite, une file simulée et
un encodeur simulé. `python -m scripts.evaluate_retrieval --tfidf-only` reproduit
la référence locale. Une fois MiniLM et les dépendances CPU installés, lancer
`python -m scripts.evaluate_retrieval` avec le seuil choisi sur les exemples de
calibration et tenir l'évaluation finale à part. Consulter le scénario
[d'intégration](integration-phases-7-10.md) pour vérifier Swagger et le worker.

Le worker remplace les fragments et publie le statut prêt dans une transaction.
Un traitement ancien vérifie son identifiant avant d'écrire. Les routes exigent
une organisation active. Le stockage privé utilise une clé générée et
un répertoire par organisation. L'API limite la taille lue et stockée.
Un proxy de déploiement peut également limiter le corps multipart avant son
traitement par l'application. Les PDF analysés sont plafonnés en pages et en
caractères extraits. La conservation physique relève du cycle de rétention.

## L–N. Groupes de commits et blocages

- Groupe stockage et ingestion. Modèles, migration, stockage, extraction, services, contrôleur et tests. Message proposé `feat: importer et indexer la documentation par organisation`.
- Groupe recherche et évaluation. Embeddings, requêtes, TF-IDF, corpus, scripts et configuration worker. Message proposé `feat: rechercher des passages et mesurer la pertinence`.

La validation pgvector et la comparaison sémantique dépendent de l'instance
isolée et du téléchargement du modèle. Le [tableau global](integration-phases-7-10.md#progression)
reflète ces vérifications en attente.
