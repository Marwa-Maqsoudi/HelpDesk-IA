# Mission 3 — Classification des tickets

## A–B. Résultat

| Tâche | État |
| --- | --- |
| Import reproductible de Bitext et exploration | Exécuté |
| Comparaison et entraînement de la catégorie et de l'intention | Exécutés |
| Évaluation anglophone groupée | Exécutée |
| Urgence par règles et évaluation synthétique | Exécutées |
| Langue française, anglaise et résultat incertain | Implémentés |
| Classification automatique via Redis/RQ | Implémentée. Exécution distribuée à valider. |
| Classement multilingue des catégories et intentions | En attente d'un corpus annoté approprié. |

## C–E. Fichiers

- `scripts/download_bitext.py` télécharge la révision épinglée. `scripts/train_classifiers.py` produit les splits, les trois comparaisons par cible et les artefacts. `scripts/plot_classification.py` génère les figures avec ReportLab.
- `app/ai/classification/classifier.py` charge les artefacts approuvés et applique les règles de langue et d'urgence. `app/services/ticket_classification_service.py` orchestre les enregistrements et les passages en file. `alembic/versions/45ae43b73149_ticket_classification.py` prépare les colonnes de suivi. `tests/test_ticket_classification.py` couvre les règles, l'incertitude et la préservation d'une correction.
- `evaluation/` contient les métriques, graphiques et cas d'urgence. Les données brutes et les artefacts Joblib sont stockés sous `data/datasets` et `data/models`.
- Modifications de `app/models/ticket.py`, `app/schemas/ticket.py`, `app/repositories/ticket_repository.py`, `app/services/ticket_service.py`, `app/controllers/ticket_controller.py` et des fichiers de configuration pour la compatibilité du cycle du ticket.
- Aucun fichier supprimé.

## F–G. Base et API

La migration additive `45ae43b73149` prépare l'état, l'identifiant de tentative, les détails, les erreurs et la date de classification. Les champs métier déjà présents restent les champs consommés par les tickets. Le worker protège les modifications humaines, y compris une valeur explicitement vidée.

| Méthode | Route | Accès |
| --- | --- | --- |
| POST | `/tickets/{id}/classify?organization_id=…` | Member affecté. Retour 202 avec le ticket et un état pending. |
| GET | `/tickets/{id}/classification?organization_id=…` | Adhésion active. Retourne `status`, `details`, `error` et `classified_at`. |
| GET | `/tickets/{id}/retrieval?organization_id=…` | Adhésion active. Retourne les passages pertinents de l'organisation. |

## H. Mesures obtenues

Le fichier public anglais Bitext v11, révision `430d1a8`, contient **26 872 lignes, 11 catégories et 27 intentions**. Les colonnes sont `flags`, `instruction`, `category`, `intent` et `response`. Aucune valeur manquante ni ligne entièrement dupliquée n'a été trouvée. 2 237 instructions répètent une instruction précédente. La licence indiquée est CDLA Sharing 1.0. [Source Bitext](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset)

La normalisation supprime les doublons de gabarit et groupe les variantes proches avant séparation stratifiée. Les 8 562 groupes ont donné 16 687 exemples d'entraînement, 3 430 de validation et 3 492 de test. Le choix s'effectue au F1 macro de validation. La relation intention–catégorie du référentiel arbitrera une divergence en faveur de la catégorie de l'intention.

| Cible | Modèle retenu | Accuracy test | F1 macro test | F1 pondéré | Taille |
| --- | --- | ---: | ---: | ---: | ---: |
| Catégorie | TF-IDF + Linear SVM | 99,91 % | 99,94 % | 99,91 % | 867 561 octets |
| Intention | TF-IDF + Multinomial Naive Bayes | 98,94 % | 98,77 % | 98,94 % | 395 126 octets |

L'inférence du lot de test a pris 106 ms pour la catégorie et 97 ms pour l'intention. Les scores par classe, matrices et comparaisons sont dans [le rapport JSON](../evaluation/bitext-metrics.json). Les [distributions](../evaluation/bitext-categories.svg) et [comparaisons](../evaluation/bitext-validation.svg) proviennent de la même exécution.

La méthode d'urgence a classé correctement 13 cas sur 16 du jeu **synthétique**. Les erreurs portent sur une question contenant le mot « urgent », un incident de sécurité exprimé de façon indirecte et un tableau de bord indisponible. Le score brut n'est pas calibré. Le modèle Bitext est appliqué à l'anglais. Le français et les autres langues conservent les signaux d'urgence et de langue, avec vérification humaine demandée.

## I–K. Vérification et sécurité

Commandes exécutées depuis le dépôt.

```powershell
python -m scripts.download_bitext
python -m scripts.train_classifiers
python -m compileall -q app alembic tests scripts
```

Le dossier des artefacts doit rester contrôlé par l'exploitant. Le chargeur refuse une version scikit-learn différente de celle ayant produit les Joblib. Les détails du ticket et les passages restent dans son organisation. Les mises à jour d'un ancien job sont invalidées si le texte ou l'identifiant de tentative a changé.

Configurer `REDIS_URL` pour la classification automatique à la création par l'API. Démarrer le worker `ticket-ai` sur l'instance de test après la migration. Créer un ticket avec un agent actif, consulter sa classification, puis modifier une valeur et relancer l'analyse par l'agent affecté.

## L–N. Livraison et tâches restantes

- Groupe entraînement. Scripts de téléchargement, d'entraînement et de figures, dossier `evaluation`. Message proposé `feat: entraîner et mesurer les classifieurs Bitext`.
- Groupe intégration. Migration, modèle Ticket, schémas, services, routes et tests. Dépend du worker et de Redis. Message proposé `feat: classer les tickets en arrière-plan`.

La mission est partiellement validée. Les modèles locaux sont entraînés. Le test de la chaîne PostgreSQL, Redis et worker reste à exécuter sur l'instance isolée. Langdetect 1.0.9, installé et testé sur Python 3.13.9, a reconnu les 30 questions françaises et les 20 questions anglaises du corpus fictif. Une évaluation indépendante sur des tickets réels et un corpus francophone annoté reste nécessaire pour mesurer la généralisation.
