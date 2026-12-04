# Phase 12A · Mission A3 — Cycle des tickets et pipeline IA

## Résumé et point de départ

Après A2, le dépôt vérifié avait déjà une admission conditionnée par la confirmation email. La classification et la génération étaient des traitements distincts. Les routes de revue pouvaient renseigner la réponse finale sans action de publication dédiée. A3 introduit un cycle métier, une demande de traitement durable et un instantané public après validation humaine.

## Cycle et attribution

Le ticket commence en `pending`. L’Agent affecté le passe en `in_progress`. La publication validée le passe en `resolved`. L’Agent affecté, l’Admin ou l’Owner clôture explicitement. Admin et Owner peuvent rouvrir avec motif et archiver un ticket clôturé avec motif. Un ticket archivé doit être restauré avant de pouvoir être rouvert. Les événements horodatent les actions, les dates anciennes sont conservées et la réouverture ne réinitialise pas la date de dernière résolution.

L’affectation automatique sélectionne l’Agent opérationnel qui a le moins de tickets actifs, puis l’adhésion dont l’identifiant est le plus petit. Les tickets actifs d’un Agent devenu inéligible sont redistribués ou replacés dans la file non affectée. Les abonnements déterminent les sièges et documents opérationnels. Réouverture, archivage et restauration ne modifient pas le compteur d’admission.

## Architecture et reprise

PostgreSQL porte la demande, le stade, la révision, les tentatives, l’échéance et le bail. Le processus de maintenance publie les demandes validées en base sur RQ `ticket-ai`. Le worker vérifie le tenant, le cycle et l’affectation au démarrage et avant d’enregistrer un résultat. Les opérations d’inférence s’effectuent hors des verrous du ticket. Une révision devenue obsolète est ignorée. La livraison peut se répéter. Les effets restent liés à une seule révision et acquisition du bail.

Classification existante → recherche MiniLM/pgvector → proposition Ollama. Les conclusions peu fiables du classifieur français restent soumises aux limites du modèle existant. L’absence de passage termine normalement le traitement par abstention. Un échec technique ouvre trois tentatives par étape avec échéances immédiate, puis +30 s et +120 s et une relance manuelle après épuisement. Le cycle de maintenance ajoute sa propre latence. Le timeout RQ est de 300 s pour un timeout Ollama de 240 s et un bail de 360 s. Redis indisponible laisse la demande en base. La révision protège les corrections humaines et la publication. Une relance de génération réutilise les passages encore valides. Une correction de classification invalide les propositions IA non corrigées du cycle courant.

## Permissions, contenu et notifications

Les lectures et mutations privées vérifient l’organisation, l’adhésion active et opérationnelle, et l’affectation pour l’Agent. Les rôles de plateforme ne donnent aucun accès privé à eux seuls. Les réponses manuelles et les révisions restent privées. Validation et publication sont distinctes. L’instantané public subsiste lorsqu’un ticket est rouvert ou archivé. Les nouveaux événements publics sont filtrés côté serveur.

Les éléments enrichis utilisent du texte, trois marques et des liens HTTPS. Le client doit rendre des nœuds texte et n’utiliser que ces éléments du schéma. Les notifications client de publication et de réouverture sont enregistrées avec la mutation. Elles invitent le destinataire vérifié à utiliser son lien ou la récupération A2. Les notifications Agent sont conservées en base en prévision du centre In-App. La déduplication durable ne garantit pas un seul envoi SMTP si le processus s’interrompt entre l’acceptation SMTP et le commit.

## Migration

`a2189d70c415 → a34611d90c52`. Le statut `open` est converti en `pending`. Les anciennes dates, réponses et propositions restent en base. Aucun historique, validation ou instantané public n’est reconstruit. Les anciennes propositions sans cycle restent historiques. Le déploiement doit sauvegarder PostgreSQL avant migration. La migration est sans downgrade automatique.

Les tables ajoutées sont `ticket_events`, `ticket_publications`, `ticket_processing` et `ticket_notices`. Les colonnes sur les tickets et réponses lient le cycle, la validation et la publication courante. Les instantanés sont uniques par ticket et cycle. La clé primaire `ticket_notices.event_id` autorise une seule notification, donc une seule audience, par événement. A5 pourra introduire une clé `(event_id, audience)` et adapter la sélection, le verrouillage et la distribution.

## Contrats et fichiers

Voir [les contrats API](api-contracts.md#contrats-livrés-en-a3). Les changements concernent les contrôleurs tickets, réponses et portail, leurs schémas, les modèles tickets et réponses, les hooks d’admission et d’éligibilité, la maintenance et les notifications, ainsi que les tests ciblés. Les modules ajoutés sont `app/models/ticket_workflow.py`, `app/services/ticket_workflow_service.py`, `app/services/ticket_pipeline.py`, la migration `a34611d90c52_ticket_workflow.py` et la suite `tests/test_ticket_workflow.py`.

## Vérification et déploiement local

La préparation a inclus la génération SQL hors ligne et les tests SQLite. Les résultats définitifs de la migration, du redémarrage et des contrôles figurent dans le bilan ci-dessous.

```powershell
.venv/Scripts/python.exe -B -m alembic heads
.venv/Scripts/python.exe -B -m alembic upgrade a2189d70c415:a34611d90c52 --sql
git diff --check
```

Pour reproduire le déploiement, sauvegarder PostgreSQL, confirmer la base cible et arrêter l’API, le worker et le processus de maintenance. Examiner les anciens jobs `ticket-ai` avant reprise et valider la migration sur une base de restauration isolée. Exécuter les commandes suivantes depuis la racine du projet.

```powershell
.venv/Scripts/python.exe -m alembic current
.venv/Scripts/python.exe -m alembic upgrade b6c9e203f471
docker compose -f compose.yaml -f compose.knowledge.yaml -f compose.subscriptions.yaml up -d --build knowledge-worker subscription-maintenance
```

Redémarrer l’API avec son mode de lancement habituel. Vérifier le statut des services, la consommation des jobs et le suivi A2 sur une organisation dédiée. La maintenance réutilise les versions Redis et RQ déjà épinglées. Compose cible `redis://redis:6379/0` et accepte facultativement `SUBSCRIPTION_REDIS_URL` pour un Redis externe. Redis, les modèles locaux, pgvector, Ollama, SMTP et les secrets A2 doivent être disponibles selon la configuration existante. Le processus de maintenance réutilise `SUBSCRIPTION_POLL_SECONDS` (60 s par défaut, minimum 10 s).

## Correctifs de finalisation

`b6c9e203f471` dépend de `a34611d90c52`. La nouvelle révision initialise `tickets.business_version` à 1, ajoute `ticket_answers.obsolete_at` et permet de mémoriser les dépendances RAG avec `ticket_answers.rag_dependencies`. Les réponses historiques gardent leurs métadonnées et leurs références. Quand le contexte complet d’une ancienne proposition n’est pas disponible, seules ses références enregistrées peuvent être revérifiées.

Les mutations privées vérifient `expected_version` sous verrou. Un résultat tardif qui porte une ancienne révision technique est écarté. Le worker revérifie les passages avant et après génération. Pour les propositions IA non corrigées, le backend revérifie aussi les dépendances au moment de valider et publier. Les corrections humaines et publications historiques sont conservées. Voir [les contrats pour le frontend](api-contracts.md#révision-métier-du-ticket).

Les bases où `a34611d90c52` est déjà appliquée nécessitent uniquement la nouvelle révision. Avant toute mise en service, valider le SQL puis, dans une fenêtre de déploiement approuvée, migrer d’abord la base de validation, exécuter les vérifications d’intégration sur une base de test dédiée, puis migrer la base principale sauvegardée et relancer les composants habituels.

```powershell
.venv/Scripts/python.exe -B -m alembic heads
.venv/Scripts/python.exe -B -m alembic upgrade a34611d90c52:b6c9e203f471 --sql
# Après sélection et vérification explicites de chaque base cible
.venv/Scripts/python.exe -m alembic current
.venv/Scripts/python.exe -m alembic upgrade b6c9e203f471
```

## Résultats définitifs de la validation locale

| Contrôle | Résultat |
|---|---|
| Tests SQLite ciblés | 93 réussis |
| Migration complémentaire `b6c9e203f471` | Appliquée avec succès sur `helpdesk_ia_a3_validation` et sur `helpdesk_ia` |
| Sauvegarde PostgreSQL | 104 996 octets, intégrité vérifiée par SHA-256 |
| Conservation des données | Compteurs inchangés pour les quatre tables contrôlées |
| Conteneurs | Reconstruits et démarrés |
| Endpoints | `/health`, `/plans` et `/public/organizations` vérifiés |
| OpenAPI | `business_version` présent et `expected_version` obligatoire sur 15 mutations |
| Installation neuve | Les 15 migrations ont été appliquées sur une nouvelle base PostgreSQL de test |
| Extension PostgreSQL | pgvector 0.8.7 confirmé |
| Publication concurrente sur PostgreSQL | `test_concurrent_publication_creates_one_snapshot_and_notice` réussi, `1 passed, 7 deselected` en 5,09 s |
| **Total** | **94 tests ciblés réussis sur SQLite et PostgreSQL** |

La suite SQLite couvre notamment la réaffectation, l’isolation au sein du tenant, le rejet des actions obsolètes et la protection des propositions. Le test PostgreSQL confirme qu’une double publication concurrente produit un seul instantané et une seule demande de notification.

## Suites et limites

- Les autres courses transactionnelles restent à vérifier, notamment la réaffectation ou la suspension d’un Agent pendant une opération et les transitions concurrentes.
- La suite d’intégration complète reste à exécuter, notamment avec Redis, Ollama, SMTP et une interruption réelle du worker.
- L’avertissement PostgreSQL relatif à la collation reste à traiter séparément.
- Les futures interfaces doivent adopter les nouveaux statuts, afficher l’état technique séparément et prévoir la validation, la publication, l’archivage et le rendu structuré.
