# Phase 12A · Mission A5 — Notifications et emails FR/EN

## Architecture

Point de départ `5783e2b` sur `main`, tête Alembic `b6c9e203f471`. A5 ajoute une boîte interne `notifications`, une file `mail_dispatches` pour les anciens envois directs, et trois routes privées. PostgreSQL enregistre les notifications et les demandes d’envoi dans la transaction qui valide le fait métier. La boîte et la distribution email ne dépendent pas de Redis.

La migration additive `d51e79ac642b` crée les deux tables, un index destinataire/curseur, un index d’échéance SMTP et les contraintes uniques. `(event_key, recipient_id)` autorise plusieurs destinataires et une occurrence par destinataire. Les inserts utilisent le conflit d’unicité atomique. `mail_dispatches.event_key` identifie une révision d’invitation ou une décision à délivrer. Les données existantes et les migrations précédentes sont conservées. Aucun événement historique n’est rejoué. Les lignes A3 historiques d’audience Agent restent en base et n’ouvrent aucun canal email supplémentaire.

## Événements et visibilité

| Destinataires | Événements et données |
|---|---|
| Agent affecté | `ticket_assigned`, `ticket_reassigned`, `ai_proposal_available`, `ai_processing_failed` à la troisième tentative, `ticket_reopened`. Identifiant du ticket, aucun texte de réponse ou de proposition. |
| Admin et Owner | `ticket_confirmed` si affecté, `ticket_unassigned` lorsque la confirmation ou une réattribution laisse le ticket en file. `document_indexed` et `document_index_failed` contiennent l’identifiant documentaire, y compris quand la demande d’indexation échoue avant mise en file. |
| Owner | `invitation_created`, `invitation_resent`, `invitation_accepted`, `invitation_revoked`, changement d’adhésion ou de propriétaire, `quota_threshold`, `payment_success`, `payment_failed`, `subscription_activated`, `subscription_renewed`, `subscription_expired` et `subscription_reminder`. |
| Superadmin | Demandes d’organisation reçues, approuvées et refusées, désactivation d’organisation. Les notifications ne portent que les identifiants pertinents. |
| Personnel | Décision sur une demande d’organisation liée au compte. |
| Client externe | Confirmation, suivi, récupération, réouverture et publication dans les canaux A2/A3. Aucun compte interne ni notification in-app client. |

Le quota utilise les seuils 80 et 100 %, appréciés sur le compteur mensuel de tickets ou les ressources prises en compte par les règles d’abonnement. Une même combinaison mois UTC, organisation, plan, ressource, seuil et destinataire ne produit qu’une notification. Les rappels Owner arrivent à l’échéance de l’outbox si l’offre en cours le permet. Le service relit les droits au moment des lectures et mutations de la boîte. Un déplacement de ticket, un changement de rôle, une suspension ou une désactivation retirent les données devenues hors périmètre.

Voir [les contrats frontend](api-contracts.md#contrats-livrés-en-a5) pour la pagination, le compteur non lu, les filtres et l’idempotence.

## Emails et reprise

Tous les emails envoyés par `EmailService` contiennent une partie texte et une partie HTML, avec échappement des contenus dynamiques. Les textes spécialisés existent en FR/EN pour les parcours du portail ainsi que les invitations et demandes d’organisation. Le portail réutilise la locale du dépôt ou du suivi. Le modèle User ne possède pas de préférence de langue. Les flux internes, demandes sans locale et lignes d’abonnement historiques utilisent le français. Seuls les liens construits par le service pour une origine autorisée reçoivent un bouton HTML. Les tokens du portail restent dans les fragments A2/A3. Les invitations gardent le contrat d’URL existant et la validation via hachage. Pour réessayer un envoi, le poller dérive le jeton depuis un nonce aléatoire et le secret d’application avec un domaine HMAC distinct. Le jeton brut n’est pas enregistré. Après rotation du secret, utiliser le renvoi pour les invitations encore en attente de livraison.

Le processus de maintenance traite les quatre files dans des boucles indépendantes, chacune avec des transactions de livraison séparées. Les emails clients continuent dans `portal_mail` et `ticket_notices`. Les emails de rappel et de paiement continuent dans `subscription_notifications`. Les demandes et invitations utilisent uniquement `mail_dispatches`. Le SMTP n’est plus appelé depuis les routes ni les transactions métier. Le poller traite un lot borné et verrouille la ligne de livraison. Les échecs réessaient avec délai exponentiel et s’arrêtent après cinq tentatives. Les courriels rendus obsolètes par révocation, changement de jeton ou décision sont ignorés. Les paiements sont explicitement présentés comme des simulations académiques. Une interruption après acceptation SMTP mais avant commit peut produire une redélivrance. SMTP reste **at-least-once**, avec un nombre d’essais borné.

## Validation et déploiement PowerShell

Depuis la racine du dépôt, vérifier d’abord la tête et générer le SQL hors ligne.

```powershell
.venv/Scripts/python.exe -B -m alembic heads
.venv/Scripts/python.exe -B -m alembic upgrade b6c9e203f471:d51e79ac642b --sql
.venv/Scripts/python.exe -B -m pytest -q tests/test_notifications_a5.py tests/test_organization_invitation_controller.py tests/test_organization_request_routes.py tests/test_public_portal.py tests/test_ticket_workflow.py tests/test_subscriptions.py tests/test_statistics_a4.py tests/test_knowledge_indexing.py --tb=short
git diff --check
```

Le test de concurrence PostgreSQL doit être exécuté sur `helpdesk_ia_test` déjà migrée. Il contrôle le nom dans l’URL et avec `current_database()` avant toute écriture. Il supprime ses comptes temporaires en fin de test.

```powershell
$env:A5_TEST_DATABASE_URL = Read-Host -MaskInput 'URL SQLAlchemy PostgreSQL de helpdesk_ia_test'
.venv/Scripts/python.exe -B -m pytest -q tests/test_notifications_a5_postgresql.py --tb=short
```

Après sauvegarde et validation sur une instance isolée, vérifier la cible, mettre à l’arrêt les composants concernés dans une fenêtre autorisée, appliquer la migration et relancer les processus habituels de l’API, du worker et de la maintenance.

```powershell
.venv/Scripts/python.exe -m alembic current
.venv/Scripts/python.exe -m alembic upgrade d51e79ac642b
.venv/Scripts/python.exe -m alembic current
```

Aucune nouvelle dépendance. Le secret JWT et les variables d’origines frontend existantes restent nécessaires. Les notifications de monitoring et le frontend restent hors périmètre.


## Fichiers et résultats réels

- **Créés**. `app/models/notification.py`, `app/schemas/notification.py`, `app/controllers/notification_controller.py`, `app/services/notification_service.py`, `app/services/email_templates.py`, `app/services/mail_dispatch_service.py`, `alembic/versions/d51e79ac642b_notifications.py`, `tests/test_notifications_a5.py`, `tests/test_notifications_a5_postgresql.py` et ce rapport.
- **Modifiés**. `app/main.py`, `app/models/__init__.py`, les contrôleurs d’invitation et de demandes d’organisation, les services de ticket, d’adhésion, d’invitation, d’organisation et de demande d’organisation, l’indexation et le service documentaire, la maintenance et le service d’abonnement, le service email et les mails du portail. Les contrats API et les tests de contrôleurs, demandes et abonnements ont été alignés sur l’envoi asynchrone.
- **Exécutés**. 80 tests ciblés SQLite et doubles de test ont réussi en 20,66 s, dont 10 scénarios A5. La première régression élargie a révélé qu’un test simulait l’horloge de l’ancien chemin d’abonnement. Le test cible maintenant l’horloge de la livraison et conserve ses assertions de reprise. OpenAPI expose 88 chemins. Alembic a produit le SQL PostgreSQL hors ligne avec `d51e79ac642b` en tête. `git diff --check` passe.
- **Validation réelle et déploiement**. Voir les résultats confirmés en fin de rapport.


## Revue finale ciblée

- **Compatibilité des invitations.** La migration ne change ni les empreintes, ni les statuts, ni les expirations A2/A3. Une invitation ancienne reste utilisable tant qu’elle est valide. La livraison verrouille l’invitation pendant le contrôle du hash et l’appel SMTP afin qu’un renvoi, une révocation ou une acceptation ne s’intercale pas entre ces étapes. Une demande restée en file après un changement est écartée et son nonce effacé. La clé de déduplication conserve l’empreinte du nonce pour que cet effacement retire aussi la possibilité de reconstruire le jeton à partir de la ligne. Un message déjà remis lorsque l’invitation est révoquée peut subsister dans la boîte du destinataire, mais son jeton ne permet plus d’accepter l’invitation. Les adaptations frontend et proxy liées à la query string figurent dans les contrats API. L’API FastAPI renvoie des erreurs de validation sans champ `input`.
- **Transactions et déduplication.** Les contraintes uniques PostgreSQL et `ON CONFLICT DO NOTHING` gardent une notification par événement et destinataire et un courriel par clé d’envoi. Un rollback métier annule les deux insertions. Les réaffectations ont des identifiants A3 distincts, les réindexations un identifiant par tentative, et les renvois d’invitation un nonce par version. La distribution A3 ne sélectionne et ne traite que les lignes d’audience client, ce qui laisse les anciennes lignes Agent intactes sans travail SMTP.
- **Visibilité.** La liste, le compteur et les deux marquages partagent le même filtre. La pagination ajoute seulement le curseur et les filtres de lecture à la liste. Les permissions sont réévaluées après changement de rôle, suspension, désactivation ou réaffectation. Les notifications personnelles liées aux demandes restent disponibles indépendamment des adhésions. Les événements plateforme exposent le type et l’identifiant de ressource concerné, sans sujet de ticket, email ou texte privé.
- **Livraison.** Les quatre files utilisent des lots de 25 et des verrous de ligne PostgreSQL `SKIP LOCKED`. Le timeout SMTP par opération socket est de 10 secondes. Chaque file dispose d’une boucle indépendante de la maintenance des abonnements et de l’envoi des jobs IA. Un serveur SMTP indisponible retarde sa file sans suspendre les autres boucles. Les échecs réessaient jusqu’à cinq tentatives avec délais exponentiels. L’expiration des invitations ou des jetons peut écourter la fenêtre. Le verrou d’invitation peut retarder une mutation sur cette invitation pendant un envoi. Après remise SMTP suivie d’une interruption avant commit, un deuxième envoi reste possible. La garantie reste **at-least-once**.
- **Langues et rendu.** La confirmation, le suivi, la récupération et les messages client de publication ou réouverture choisissent FR/EN depuis la locale A2. Les templates invitation et demande d’organisation existent en FR/EN, mais leur flux actuel utilise le français faute de préférence linguistique stockée. Les emails d’abonnement et de paiement sont actuellement en français. Les parties texte et HTML, les accents et l’échappement sont couverts par les tests MIME. Les boutons vers les seules URLs déclarées utilisent une origine HTTPS valide ou HTTP loopback et `rel="noreferrer noopener"`.
- **Migration et PostgreSQL.** `d51e79ac642b` ajoute deux tables, des références à des clés entières, des index, des contraintes uniques et des colonnes horodatées avec fuseau. Elle laisse les tables et les enregistrements A2/A3 intacts. Le test concurrent vérifie l’URL et `current_database()` avant création, insertion concurrente ou nettoyage. Ses identifiants et champs obligatoires respectent les tailles du modèle User. La connexion et l’attente de verrou sont bornées. Le test doit produire exactement une ligne par destinataire pour l’événement concurrent.

### Reproduire la validation SMTP avec Mailpit isolé

Ce scénario utilise une boîte Mailpit jetable, avec ports publiés uniquement sur loopback et sans option de relais. Le test crée ses données en SQLite mémoire, force SMTP sur `127.0.0.1:11025` et vérifie l’arrivée de deux courriels après deux passages des pollers. Exécuter les commandes depuis la racine du dépôt.

```powershell
docker run --rm -d --name helpdesk-a5-mailpit-validation -p 127.0.0.1:11025:1025 -p 127.0.0.1:18025:8025 axllent/mailpit:latest
try {
    $ready = $false
    for ($i = 0; $i -lt 20; $i++) {
        try {
            Invoke-RestMethod 'http://127.0.0.1:18025/api/v1/messages' -TimeoutSec 2 -ErrorAction Stop | Out-Null
            $ready = $true
            break
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    if (-not $ready) { throw 'Mailpit isolé indisponible sur le port 18025.' }
    $env:A5_RUN_MAILPIT = '1'
    .venv/Scripts/python.exe -B -m pytest -q tests/test_notifications_a5_mailpit.py --tb=short
} finally {
    Remove-Item Env:A5_RUN_MAILPIT -ErrorAction SilentlyContinue
}
# Après inspection du rendu à http://127.0.0.1:18025
docker stop helpdesk-a5-mailpit-validation
```

Attendus Mailpit. `1 passed`, deux messages, invitation FR et confirmation portail EN, chacun présent une seule fois. Vérifier les parties HTML et texte dans la boîte locale. Le lien d’invitation conserve `?token=` et le lien portail `#token=`. La commande PostgreSQL reste celle de la section Déploiement. Elle doit donner `1 passed` et laisser les comptes fixtures nettoyés. Les résultats réels figurent ci-dessous.

### Résultats de la revue ciblée

La dernière exécution a donné **61 tests réussis en 12,65 s** sur SQLite et avec SMTP simulé. Elle couvre les invitations antérieures à A5, les demandes remplacées, révoquées ou expirées, le rollback métier, les changements de rôle, la visibilité personnelle, les réaffectations successives et la neutralisation des origines ambigües. Le résultat complète le passage initial de 80 tests et n’est pas additionné à celui-ci.

```powershell
.venv/Scripts/python.exe -B -m pytest -q tests/test_notifications_a5.py tests/test_public_portal.py tests/test_subscriptions.py tests/test_organization_invitation_controller.py --tb=short
.venv/Scripts/python.exe -B -m pytest --collect-only -q tests/test_notifications_a5_postgresql.py tests/test_notifications_a5_mailpit.py
git diff --check
```

La revue a aussi confirmé la génération SQL PostgreSQL hors ligne. Les correctifs concernent les services de livraison et de templates, les tests A5 SQLite, PostgreSQL et Mailpit et la documentation A5.


## Résultats réels et déploiement A5

| Validation | Résultat confirmé |
|---|---|
| Suite ciblée initiale | 80 tests réussis en 20,66 s |
| Suite de revue finale | 61 tests réussis en 12,65 s |
| Déduplication concurrente sur PostgreSQL | `1 passed` en 1,69 s |
| Livraison SMTP réelle sur Mailpit isolé | `1 passed` en 3,37 s |
| Inspection visuelle des courriels | Invitation FR et confirmation EN validées |

Les deux suites ciblées se recouvrent et leurs résultats ne sont pas additionnés. Les premières tentatives Mailpit ont rencontré une variable d’activation absente et une boîte de test non vide. Le test final a réussi sans modification du code métier.

### Sauvegarde et migration principale

- Sauvegarde `helpdesk_before_A5_20261204-212756.dump`, **105 163 octets**. Le catalogue `pg_restore` contient **267 lignes**.
- SHA-256 mesuré côté conteneur : `dd3c1aa50dac5309811bed0948d79e5fdd3b8e36152e36717ebe81a4702ebf17`. L’égalité avec une empreinte locale reste à confirmer. La sauvegarde n’a pas été testée par une restauration réelle.
- Migration principale de `b6c9e203f471` vers `d51e79ac642b` réussie. Les tables `notifications` et `mail_dispatches` sont présentes.
- Compteurs relevés après migration : **2 utilisateurs, 0 organisation, 0 ticket et 0 adhésion**. Ils correspondent aux dernières valeurs connues. Les compteurs immédiatement avant migration n’ont pas été fournis, ce qui limite la comparaison à ces dernières valeurs connues.

### Services et API

- Reconstruction réussie de `knowledge-worker` et `subscription-maintenance` avec `compose.yaml`, `compose.knowledge.yaml` et `compose.subscriptions.yaml`.
- PostgreSQL, Redis et Mailpit principaux sont déclarés `healthy`. Le worker RQ **2.12.0** est actif sur les files `knowledge` et `ticket-ai`. Le processus de maintenance a démarré et aucune erreur n’était visible dans les logs consultés.
- FastAPI a démarré. `GET /health` renvoie **200 OK**. OpenAPI compte **88 chemins** et contient les trois endpoints A5.

### Limites restantes

SMTP conserve sa garantie **at-least-once**. Les courriels sans préférence de langue disponible utilisent le français. Les précautions liées aux jetons d’invitation et à leur présence dans la query string restent applicables. Les contrôles d’état Redis et RQ ne couvrent pas une validation complète de bout en bout. Les tests globaux restent prévus en phase 13.
