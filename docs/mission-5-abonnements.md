# Mission 5 · Abonnements Free et Pro

La phase 11 ajoute la gestion académique des abonnements au backend HelpDesk IA. La phase 12 est consacrée au frontend, la phase 13 aux essais PostgreSQL isolés et à la sécurité, puis la phase 14 au rapport et au livrable.

## Offres et limites

| Fonctionnalité | Free | Pro |
| --- | ---: | ---: |
| Prix mensuel fictif | 0 MAD | 99 MAD |
| Créations de tickets par mois UTC | 200 | 10 000 |
| Documents opérationnels | 20 | 500 |
| Owner | 1 | 1 |
| Admins opérationnels | 1 | 5 |
| Agents opérationnels (rôle `member`) | 1 | 20 |
| Classification, RAG, génération et validation humaine | Inclus | Inclus |
| Capacité de tableau de bord | Standard | Avancée |

Les dates de période sont en UTC. Un renouvellement ajoute un mois civil à l’échéance courante. Si le jour manque dans le mois suivant, la date est ramenée au dernier jour du mois. Par exemple, le 31 janvier 2028 donne le 29 février 2028, puis le 29 mars pour un renouvellement anticipé. Une réactivation après expiration démarre à l’instant du paiement réussi.

## Cycle de vie

```mermaid
stateDiagram-v2
    [*] --> Free: Approbation d’organisation ou reprise historique
    Free --> Pro: Paiement simulé réussi
    Free --> Free: Échec simulé
    Pro --> Pro: Renouvellement manuel réussi
    Pro --> ProAnnulation: Annulation par l’Owner
    ProAnnulation --> Pro: Reprise ou renouvellement réussi
    Pro --> Free: Échéance UTC
    ProAnnulation --> Free: Échéance UTC
```

Une organisation a une seule ligne d’abonnement effectif. L’approbation crée Free avec l’organisation et son Owner dans la même transaction. L’annulation programme la fin sans réduire les droits avant la date. Le renouvellement réussi retire une annulation planifiée. La route de renouvellement accepte une organisation Free qui a déjà bénéficié de Pro. Le passage Free à Pro conserve la consommation mensuelle. L’expiration est évaluée par les opérations qui en dépendent, même si la maintenance est en retard.

## Architecture et données

```mermaid
erDiagram
    ORGANIZATIONS ||--|| SUBSCRIPTIONS : souscrit
    PLANS ||--o{ SUBSCRIPTIONS : définit
    ORGANIZATIONS ||--o{ MONTHLY_USAGE : consomme
    SUBSCRIPTIONS ||--o{ SIMULATED_PAYMENTS : journalise
    SUBSCRIPTIONS ||--o{ SUBSCRIPTION_HISTORY : trace
    SIMULATED_PAYMENTS o|--o{ SUBSCRIPTION_HISTORY : référence
    SUBSCRIPTIONS ||--o{ SUBSCRIPTION_NOTIFICATIONS : planifie
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERS : possède
    ORGANIZATIONS ||--o{ KNOWLEDGE_DOCUMENTS : contient
```

`app/models/subscription.py` décrit les offres, l’état courant, la consommation mensuelle, les paiements, l’historique et la file persistante de notifications. Le service d’abonnement centralise la résolution de l’offre, la consommation, les vérifications et les sélections. Les repositories de tickets, membres et documents filtrent les ressources opérationnelles. Le contrôleur traduit le contrat REST et le service de maintenance reprend les échéances et les notifications.

Toute mutation de quota prend d’abord un verrou PostgreSQL sur l’organisation. Sous ce verrou, la vérification et la mutation sont atomiques. Les protections PostgreSQL complémentaires vérifient les écritures directes d’adhésions opérationnelles et de documents actifs non suspendus. Les scripts administratifs qui écrivent des tickets doivent passer par le service de création pour bénéficier du compteur et de l’affectation. Le compteur est stocké sous la clé organisation × premier jour du mois UTC.

## Migration

La révision `c4f6501d0ab1` prolonge `5abdaab39a71`. Elle ajoute six tables, les deux colonnes `quota_suspended` et les états de sélection. Elle attribue Free aux organisations historiques, écrit leur événement initial et agrège les tickets conservés par mois UTC, y compris les tickets supprimés logiquement. Les suppressions physiques antérieures ne peuvent pas être reconstituées. L’unique index fixe d’un Agent actif est remplacé par des contrôles dépendant de l’offre. L’unicité de l’Owner et de l’adhésion reste imposée.

La reprise marque tous les membres ou documents **de chaque catégorie excédentaire**, sans retenir arbitrairement un sous-ensemble. Les autres catégories gardent leurs accès. Le contenu privé, les historiques, les fragments et les embeddings sont conservés. Prévoir une fenêtre adaptée aux verrous DDL et au volume historique. Suspendre les écritures de l’ancienne API le temps de la sauvegarde, de la reprise des compteurs et du déploiement des contrôles afin d’éviter une création de ticket hors compteur.

## Paiements simulés

L’Owner fournit un en-tête `Idempotency-Key` et le résultat de simulation, `success` ou `failed`. Le backend fixe le prix à `99.00 MAD` avec un type décimal. Le mode `academic` identifie la simulation. Le schéma refuse les champs étrangers, y compris un prix ou des coordonnées bancaires. Aucun prestataire financier n’est utilisé.

Une clé est unique par organisation. La même action, le même résultat et le même initiateur retournent la même transaction. Une réutilisation incompatible donne `409` et `idempotency_conflict`. Une tentative échouée renvoie une transaction avec `status: failed` et `failure_code: simulated_payment_failed`. Elle laisse la période inchangée. Paiement réussi, changement d’offre, historique et préparation de notification sont écrits dans une transaction.

## Quotas et régularisation

- **Tickets.** Une création réussie consomme une place quelle que soit son origine. Une suppression logique ou un changement de statut ne restitue aucune place. Le ticket est affecté à l’Agent qui possède le moins de tickets ouverts ou en attente dans l’organisation. L’identifiant d’adhésion départage les égalités. Une organisation sans Agent opérationnel conserve la règle historique de refus de création.
- **Membres.** Les ajouts directs, réactivations d’adhésion, changements de rôle et transferts vérifient la place avant activation. Une invitation ouverte et valide compte dans le plafond d’émission du rôle. Elle ne réserve pas de place contre un ajout direct et l’acceptation vérifie à nouveau le plafond. Un transfert doit laisser une place d’Admin à l’ancien Owner. L’Admin de plateforme qui réactive un compte peut restaurer son accès global tandis qu’une adhésion excédentaire reste suspendue dans l’organisation concernée.
- **Documents.** Tous les états d’un document actif non suspendu occupent une place. Le retraitement conserve la place. La désactivation volontaire la libère. Quand la sélection est requise, la recherche est bloquée avec `compliance_required`. L’Owner peut voir les métadonnées, sélectionner les documents et continuer à administrer les documents conservés.
- **Suspension.** `is_active` décrit la désactivation volontaire ou administrative. `quota_suspended` décrit la restriction d’une adhésion ou d’un document par le plan. Les sélections peuvent être vides et portent sur des identifiants d’adhésion ou de document du tenant. Une montée à Pro restaure les catégories qui tiennent entièrement dans les plafonds. Les documents prêts conservent leurs embeddings. Un document dont l’indexation a été interrompue peut être retraité après son rétablissement.
- **IA.** Les deux plans partagent les moteurs existants. Les recherches et nouvelles propositions excluent les sources suspendues. Le worker revalide l’éligibilité documentaire et les permissions avant d’écrire. Les copies historiques des sources restent accessibles aux lecteurs autorisés. La réponse au client reste sous contrôle humain.

## Notifications et maintenance

Le processus `python -m app.services.subscription_maintenance` relève par défaut toutes les 60 secondes les échéances et la file persistante. L’activation, le renouvellement et l’expiration préparent immédiatement un email. Le rappel est dû trois jours avant l’échéance. Un renouvellement annule le rappel devenu obsolète. Les tentatives sont journalisées et les erreurs entraînent un délai de reprise borné.

Le destinataire est l’Owner actif au moment de la livraison. Les clés d’événement uniques et le verrou coordonnent les exécutions concurrentes. SMTP reste un protocole de livraison au moins une fois. Un arrêt entre acceptation SMTP et commit du marqueur peut provoquer un renvoi. Ce risque concerne le mail et ne répète aucun paiement ni changement d’offre.

## API et permissions

Les permissions suivent l’organisation et l’adhésion courantes, y compris avec un JWT délivré avant une suspension. Un membre suspendu conserve la lecture des informations minimales d’abonnement, de consommation et de régularisation. L’Owner voit les candidatures détaillées de son organisation. Le Platform Admin supervise tous les abonnements, historiques et paiements en lecture.

| Méthode | Route | Accès |
| --- | --- | --- |
| GET | `/plans`, `/plans/{code}` | Public |
| GET | `/organizations/{id}/subscription`, suffixes `/usage` et `/compliance` | Membre de l’organisation ou Platform Admin |
| GET | Suffixes `/history`, `/payments` | Owner ou Platform Admin, pagination et filtre |
| POST | Suffixes `/upgrade`, `/renew`, `/cancel`, `/resume` | Owner |
| PUT | Suffixes `/member-selection`, `/document-selection` | Owner |
| GET | `/admin/subscriptions`, `/admin/subscriptions/{id}` | Platform Admin, liste paginée et filtrable par offre |

Exemple d’activation pour l’organisation 42 dans Swagger. Ajouter l’en-tête `Idempotency-Key: demo-pro-001` et envoyer le corps suivant à `POST /organizations/42/subscription/upgrade`.

```json
{"result":"success"}
```

La réponse contient notamment `operation: upgrade`, `status: success`, `mode: academic`, `amount: "99.00"`, `currency: MAD` et une référence unique. La réponse ci-dessous illustre une création de ticket bloquée avec HTTP 409.

```json
{"detail":{"code":"ticket_quota_reached","message":"Quota mensuel de tickets atteint.","limit":200}}
```

Sélection de deux catégories dans une seule transaction avec `PUT /organizations/42/subscription/member-selection`.

```json
{"admin_ids":[12],"agent_ids":[13]}
```

Un seul champ peut être envoyé pour sélectionner une catégorie. Pour les documents, envoyer `{"document_ids":[101,102]}` à `/document-selection`. Une sélection étrangère ou incomplète au regard du schéma est refusée. Les principales erreurs exposées sont `ticket_quota_reached`, `document_quota_reached`, `admin_quota_reached`, `agent_quota_reached`, `already_pro`, `invalid_renewal`, `membership_suspended`, `compliance_required`, `invalid_member_selection`, `invalid_document_selection`, `forbidden`, `organization_not_found` et `idempotency_conflict`.

## Démonstrations Swagger sur instance isolée

1. **Free.** Approuver une organisation, vérifier l’abonnement et la consommation à zéro.
2. **Pro.** Faire un upgrade simulé comme Owner. Vérifier les nouvelles limites, la référence et le mail dans Mailpit.
3. **Échec.** Envoyer `result: failed` sur une organisation éligible avec une nouvelle clé. Vérifier le paiement échoué et la période.
4. **Équipe Pro.** Ajouter deux Admins et deux Agents. Vérifier l’affectation par charge et l’atteinte des plafonds.
5. **Expiration.** Utiliser l’horloge contrôlée des tests ou une fixture PostgreSQL isolée. Vérifier la suspension, la sélection par l’Owner et le filtrage des documents.
6. **Retour à Pro.** Confirmer un paiement, vérifier les rétablissements et les désactivations volontaires.
7. **Renouvellement et annulation.** Renouveler avant échéance, annuler, puis retirer l’annulation. Vérifier l’historique et la désactivation du rappel précédent.
8. **Isolation.** Vérifier les deux situations d’un même utilisateur dans une organisation Free et une organisation Pro. Vérifier qu’un identifiant documentaire étranger est refusé.

## Instructions PowerShell pour l’équipe

La sauvegarde et la migration de la base principale exigent une validation explicite. Exécuter ces étapes depuis la racine, avec les conteneurs existants et une destination de sauvegarde privée à accès restreint.

```powershell
# Créer et inspecter l’archive dans le conteneur, puis copier en mode binaire.
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d helpdesk_ia -Fc -f /tmp/helpdesk-phase11.dump'
docker compose exec -T db pg_restore --list /tmp/helpdesk-phase11.dump
$BackupDir = Join-Path $env:USERPROFILE 'HelpDesk-IA-backups'
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$BackupFile = Join-Path $BackupDir ("helpdesk-phase11-{0}.dump" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
docker compose cp db:/tmp/helpdesk-phase11.dump $BackupFile
docker compose exec -T db sha256sum /tmp/helpdesk-phase11.dump
Get-FileHash -Algorithm SHA256 -LiteralPath $BackupFile

# Dépendances et configuration.
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m pip check
docker compose -f compose.yaml -f compose.subscriptions.yaml config --quiet
.venv/Scripts/python.exe -m alembic upgrade 5abdaab39a71:c4f6501d0ab1 --sql

# Seulement après autorisation et vérification de l’archive et de la base cible.
.venv/Scripts/python.exe -c "from app.database import engine; from sqlalchemy import text; c=engine.connect(); print(c.scalar(text('select current_database()')))"
.venv/Scripts/python.exe -m alembic current
.venv/Scripts/python.exe -m alembic upgrade c4f6501d0ab1
docker compose -f compose.yaml -f compose.subscriptions.yaml up -d --no-deps --build subscription-maintenance
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Contrôles locaux.
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/plans
git status --short
git diff --check
```

Contrôler les codes de sortie avant de passer à la commande suivante. `pg_restore --list` vérifie la lisibilité et le catalogue de l’archive. Tester une restauration pour valider exhaustivement la sauvegarde exige un environnement isolé autorisé. Comparer les deux empreintes SHA-256 et protéger l’accès au dossier de sauvegarde. Consulter [Swagger](http://127.0.0.1:8000/docs) et [Mailpit](http://127.0.0.1:8025).

## Tests et limites

`tests/test_subscriptions.py` couvre en mémoire la période et les années bissextiles, les paiements et leurs rejeux, la conservation et le rollback de la consommation, les limites de tickets et de documents, les suspensions et sélections, les permissions API et les reprises SMTP simulées. Les tests historiques concernés sont adaptés au plafond par plan et à l’affectation par charge.

Les nouveaux tests PostgreSQL de `tests/test_subscription_concurrency.py` sont à exécuter après migration sur `helpdesk_ia_test` et autorisation de démarrer la pile isolée.

| Test | Objectif |
| --- | --- |
| `test_concurrent_tickets_cannot_share_last_place` | Un seul ticket consomme la dernière place |
| `test_concurrent_document_uploads_reserve_one_place` | Un seul import réserve la dernière place |
| `test_concurrent_member_additions_cannot_exceed_free` | Deux ajouts directs ne dépassent pas Free |
| `test_concurrent_role_changes_cannot_exceed_pro` | Deux changements de rôle ne dépassent pas Pro |
| `test_concurrent_repeat_payment_has_one_reference` | Une clé répétée produit une seule transaction |
| `test_postgres_trigger_rejects_direct_quota_bypass` | Le garde-fou SQL rejette une écriture directe hors quota |

La suite PostgreSQL historique couvre également les modèles et services de membres et d’invitations, la connexion et les anciennes courses d’invitations, d’ajouts, de désactivation et de transfert de propriété. SQLite valide les règles métier et les réponses REST. Les verrous, les triggers PostgreSQL, la migration appliquée à des données réelles et la livraison Mailpit restent à vérifier de bout en bout.

## Fichiers et préparation du commit

- **Créés**. Migration `alembic/versions/c4f6501d0ab1_subscriptions.py`, modules `app/models/subscription.py`, `app/schemas/subscription.py`, `app/controllers/subscription_controller.py`, `app/services/subscription_service.py`, `app/services/subscription_maintenance.py`, `compose.subscriptions.yaml`, `Dockerfile.subscriptions`, `Dockerfile.subscriptions.dockerignore`, `tests/test_subscriptions.py`, `tests/test_subscription_concurrency.py` et ce bilan.
- **Modifiés**. Contrôleurs organisation et ticket, point d’entrée FastAPI, modèles membre et connaissance, repositories membre, ticket et connaissance, schémas membre et connaissance, services d’approbation, invitations, membres, utilisateurs, tickets, réponses, génération et indexation documentaire. Les tests historiques membres, invitations, concurrence membres et tickets ont été adaptés. Le README, les bilans de l’inscription et de la génération, et `.env.example` décrivent les nouvelles règles.
- **Supprimés**. Aucun fichier.

Message proposé `feat: implement Free and Pro subscriptions with simulated payments and quota management`.

## Liste exacte des fichiers pour le futur commit

- `.env.example`
- `Dockerfile.subscriptions`
- `Dockerfile.subscriptions.dockerignore`
- `README.md`
- `alembic/versions/c4f6501d0ab1_subscriptions.py`
- `app/controllers/organization_controller.py`
- `app/controllers/subscription_controller.py`
- `app/controllers/ticket_controller.py`
- `app/main.py`
- `app/models/__init__.py`
- `app/models/knowledge.py`
- `app/models/organization_member.py`
- `app/models/subscription.py`
- `app/repositories/knowledge_repository.py`
- `app/repositories/organization_member_repository.py`
- `app/repositories/ticket_repository.py`
- `app/schemas/knowledge.py`
- `app/schemas/organization_member.py`
- `app/schemas/subscription.py`
- `app/services/knowledge_indexing.py`
- `app/services/knowledge_service.py`
- `app/services/organization_invitation_service.py`
- `app/services/organization_member_service.py`
- `app/services/organization_request_service.py`
- `app/services/subscription_maintenance.py`
- `app/services/subscription_service.py`
- `app/services/ticket_answer_service.py`
- `app/services/ticket_generation_service.py`
- `app/services/ticket_service.py`
- `app/services/user_service.py`
- `compose.subscriptions.yaml`
- `docs/mission-1-inscription.md`
- `docs/mission-4-reponses.md`
- `docs/mission-5-abonnements.md`
- `tests/test_organization_invitation_service.py`
- `tests/test_organization_member_concurrency.py`
- `tests/test_organization_member_service.py`
- `tests/test_subscription_concurrency.py`
- `tests/test_subscriptions.py`
- `tests/test_tickets.py`

## Inventaire des tests PostgreSQL désélectionnés

Ces tests ont été collectés. Leur exécution exige la migration sur la base isolée autorisée.

```text
tests/test_database.py::test_connexion_postgresql
tests/test_invitation_deactivation_concurrency.py::test_acceptance_commits_first_then_deactivation_retries_discovery
tests/test_invitation_deactivation_concurrency.py::test_deactivation_commits_first_then_acceptance_rejects_inactive_user
tests/test_invitation_deactivation_concurrency.py::test_approval_commits_first_then_deactivation_retries_and_cascades
tests/test_invitation_deactivation_concurrency.py::test_deactivation_commits_first_then_approval_rolls_back_organization
tests/test_organization_invitation_concurrency.py::test_two_simultaneous_acceptances
tests/test_organization_invitation_concurrency.py::test_accept_and_revoke_simultaneously
tests/test_organization_invitation_service.py::test_owner_can_create_invitation
tests/test_organization_invitation_service.py::test_cannot_create_second_pending_member_invitation
tests/test_organization_invitation_service.py::test_cannot_invite_member_when_active_member_exists
tests/test_organization_invitation_service.py::test_token_is_hashed
tests/test_organization_invitation_service.py::test_email_is_normalized
tests/test_organization_invitation_service.py::test_invitation_expires_after_seven_days
tests/test_organization_invitation_service.py::test_admin_cannot_create_invitation
tests/test_organization_invitation_service.py::test_member_cannot_create_invitation
tests/test_organization_invitation_service.py::test_can_invite_registered_user
tests/test_organization_invitation_service.py::test_cannot_create_duplicate_pending_invitation
tests/test_organization_invitation_service.py::test_expired_invitation_can_be_replaced
tests/test_organization_invitation_service.py::test_invalid_invitation_role
tests/test_organization_invitation_service.py::test_accept_invitation_success
tests/test_organization_invitation_service.py::test_accept_invitation_with_admin_role
tests/test_organization_invitation_service.py::test_cannot_accept_invalid_token
tests/test_organization_invitation_service.py::test_cannot_accept_invitation_twice
tests/test_organization_invitation_service.py::test_cannot_accept_invitation_with_wrong_email
tests/test_organization_invitation_service.py::test_expired_invitation_cannot_be_accepted
tests/test_organization_invitation_service.py::test_accept_invitation_reactivates_membership
tests/test_organization_invitation_service.py::test_cannot_accept_if_already_active_member
tests/test_organization_invitation_service.py::test_cannot_accept_member_invitation_when_place_is_occupied
tests/test_organization_invitation_service.py::test_cannot_reactivate_member_invitation_when_place_is_occupied
tests/test_organization_invitation_service.py::test_owner_can_revoke_invitation
tests/test_organization_invitation_service.py::test_admin_cannot_revoke_invitation
tests/test_organization_invitation_service.py::test_cannot_revoke_accepted_invitation
tests/test_organization_invitation_service.py::test_cannot_revoke_twice
tests/test_organization_invitation_service.py::test_revoked_invitation_cannot_be_accepted
tests/test_organization_invitation_service.py::test_owner_can_get_invitations
tests/test_organization_invitation_service.py::test_admin_can_get_invitations
tests/test_organization_invitation_service.py::test_member_cannot_get_invitations
tests/test_organization_invitation_service.py::test_non_member_cannot_get_invitations
tests/test_organization_invitation_service.py::test_inactive_admin_cannot_get_invitations
tests/test_organization_invitation_service.py::test_invitations_are_isolated_by_organization
tests/test_organization_invitation_service.py::test_resend_invitation_owner_success
tests/test_organization_invitation_service.py::test_resend_invitation_admin_forbidden
tests/test_organization_invitation_service.py::test_resend_expired_invitation_duplicate_pending
tests/test_organization_invitation_service.py::test_resend_invitation_invalid_status[accepted]
tests/test_organization_invitation_service.py::test_resend_invitation_invalid_status[revoked]
tests/test_organization_invitation_service.py::test_resend_invitation_cooldown
tests/test_organization_member.py::test_creation_organization_member[owner]
tests/test_organization_member.py::test_creation_organization_member[admin]
tests/test_organization_member.py::test_creation_organization_member[member]
tests/test_organization_member.py::test_empecher_adhesion_en_double
tests/test_organization_member.py::test_empecher_deux_owners_dans_une_organisation
tests/test_organization_member.py::test_utilisateur_dans_plusieurs_organisations
tests/test_organization_member.py::test_desactiver_adhesion
tests/test_organization_member.py::test_reactiver_adhesion
tests/test_organization_member.py::test_refuser_role_invalide
tests/test_organization_member.py::test_transfert_propriete_organisation
tests/test_organization_member.py::test_un_seul_owner_reste_actif
tests/test_organization_member.py::test_date_adhesion_automatique
tests/test_organization_member_concurrency.py::test_concurrent_adds_never_create_two_active_members
tests/test_organization_member_concurrency.py::test_concurrent_member_invitations_leave_one_pending
tests/test_organization_member_repository.py::test_create_membership
tests/test_organization_member_repository.py::test_database_rejects_second_active_member_for_organization
tests/test_organization_member_repository.py::test_get_by_id
tests/test_organization_member_repository.py::test_get_by_user_and_organization
tests/test_organization_member_repository.py::test_get_by_organization
tests/test_organization_member_repository.py::test_get_by_user
tests/test_organization_member_repository.py::test_update_membership
tests/test_organization_member_repository.py::test_deactivate_membership
tests/test_organization_member_service.py::test_owner_add_member
tests/test_organization_member_service.py::test_owner_add_admin
tests/test_organization_member_service.py::test_admin_add_member
tests/test_organization_member_service.py::test_admin_cannot_add_another_admin
tests/test_organization_member_service.py::test_member_cannot_add_member
tests/test_organization_member_service.py::test_add_nonexistent_user
tests/test_organization_member_service.py::test_add_member_already_active
tests/test_organization_member_service.py::test_owner_cannot_add_second_active_member
tests/test_organization_member_service.py::test_inactive_global_member_does_not_use_an_operational_place
tests/test_organization_member_service.py::test_reactivate_inactive_membership
tests/test_organization_member_service.py::test_cannot_reactivate_member_when_another_member_is_active
tests/test_organization_member_service.py::test_user_cannot_add_themselves
tests/test_organization_member_service.py::test_get_members_returns_only_active_members
tests/test_organization_member_service.py::test_non_member_cannot_get_members
tests/test_organization_member_service.py::test_get_membership_success
tests/test_organization_member_service.py::test_get_membership_rejects_inactive_target
tests/test_organization_member_service.py::test_owner_can_deactivate_member
tests/test_organization_member_service.py::test_admin_can_deactivate_member
tests/test_organization_member_service.py::test_admin_cannot_deactivate_another_admin
tests/test_organization_member_service.py::test_owner_can_deactivate_admin
tests/test_organization_member_service.py::test_cannot_deactivate_owner
tests/test_organization_member_service.py::test_transfer_ownership_success
tests/test_organization_member_service.py::test_non_owner_cannot_transfer_ownership
tests/test_organization_member_service.py::test_cannot_transfer_ownership_to_inactive_member
tests/test_organization_member_service.py::test_owner_can_update_member_role
tests/test_organization_member_service.py::test_owner_cannot_promote_admin_when_member_slot_is_occupied
tests/test_organization_member_service.py::test_admin_cannot_update_member_role
tests/test_organization_member_service.py::test_owner_cannot_update_own_role
tests/test_organization_member_service.py::test_cannot_assign_owner_role_with_update
tests/test_owner_deactivation_transfer_concurrency.py::test_deactivation_after_completed_transfer_does_not_deactivate_organization
tests/test_owner_deactivation_transfer_concurrency.py::test_deactivation_holding_organization_lock_makes_transfer_fail
tests/test_owner_deactivation_transfer_concurrency.py::test_transfer_first_is_revalidated_before_deactivation_cascade
tests/test_owner_deactivation_transfer_concurrency.py::test_inactive_user_cannot_receive_ownership
tests/test_subscription_concurrency.py::test_concurrent_tickets_cannot_share_last_place
tests/test_subscription_concurrency.py::test_concurrent_document_uploads_reserve_one_place
tests/test_subscription_concurrency.py::test_concurrent_member_additions_cannot_exceed_free
tests/test_subscription_concurrency.py::test_concurrent_repeat_payment_has_one_reference
tests/test_subscription_concurrency.py::test_postgres_trigger_rejects_direct_quota_bypass
tests/test_subscription_concurrency.py::test_concurrent_role_changes_cannot_exceed_pro
```

## Résultat des vérifications locales

- Branche inspectée `main`, commit de référence `409baa3`, arbre de travail initial propre.
- 347 cas recensés. 240 exécutés et réussis, 0 échec, 0 ignoré. Les 107 cas PostgreSQL ci-dessus ont été désélectionnés.
- 19 nouveaux cas locaux ont réussi. Les six nouveaux cas PostgreSQL sont préparés pour l’instance isolée.
- Vérifications réussies pour les imports et le schéma OpenAPI, la compilation Python, `pip check`, le SQL Alembic hors ligne, les configurations Compose principale et isolée, et `git diff --check`.
- Aucun accès à PostgreSQL pendant la mission. Aucune migration appliquée, création de base, opération de paiement réel, activation du service de maintenance, ni écriture Git.

Commande de la suite locale.

```powershell
.venv/Scripts/python.exe -m pytest -q --tb=short tests -k 'not concurrency and not test_database and not test_organization_invitation_service and not test_organization_member_repository and not test_organization_member_service and not test_organization_member.py'
```
