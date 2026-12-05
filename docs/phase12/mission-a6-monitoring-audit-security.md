# Phase 12A · Mission A6 — Monitoring, audit et sécurité Superadmin

## Périmètre et contrôles

A6 part de `aa32287`, avec la révision `d51e79ac642b` et 88 chemins. L’API expose quatre nouveaux chemins, détaillés dans [les contrats API](api-contracts.md#contrats-livrés-en-a6). Le privilège de plateforme conserve ses périmètres existants. Les quatre chemins administratifs d’invitation vérifient une adhésion opérationnelle. Le détail d’une organisation hors tenant renvoie 404. Les GET d’abonnement, de conformité et des indicateurs A4 utilisent une projection sans matérialiser l’expiration ni émettre d’audit ou de notification. L’expiration demeure traitée par la maintenance ou une mutation métier.

## Journal et migrations

`e6a1c72d904b` ajoute `audit_events`, `monitoring_snapshots`, `monitoring_heartbeats` et `monitoring_incidents`. Elle conserve les migrations et données existantes. Aucun historique rétroactif. Les événements sont écrits dans la transaction métier, avec acteur humain ou système, identifiants historiques, provenance et valeurs autorisées. Les actions couvrent les demandes, organisations, comptes, invitations, adhésions, sélections de conformité, abonnements et paiements. `result=success` décrit l’enregistrement de l’opération, et `payment_failed` précise le résultat financier simulé. Les identifiants d’audit restent lisibles lorsque la ressource change ou disparaît, sans relation destructive avec les entités métier.

L’API du journal est seulement en lecture. SQLAlchemy refuse les mises à jour et suppressions ORM. Le trigger PostgreSQL refuse UPDATE, DELETE et TRUNCATE, y compris les opérations SQL directes où le trigger est actif. Un propriétaire de table ou superutilisateur qui désactive le trigger ou modifie le schéma peut contourner cette protection. En exploitation, utiliser un rôle de migration distinct du rôle applicatif et réserver au second SELECT et INSERT sur le journal, avec le droit d’usage de la séquence. Le code ne crée et ne modifie aucun rôle de production.

## Réactivation et récupération sécurisée

L’activation utilise le verrou de la ligne d’organisation et vérifie l’Owner actif et opérationnel sous verrou. Une propriété non rétablie impose `409 owner_recovery_required`. L’activation n’opère aucun transfert, ne rétablit aucun compte ou adhésion désactivés et conserve les suspensions. L’expiration Pro peut appliquer les limites Free et les suspensions nécessaires. L’API ne relance aucun lot IA lors de cette activation.

Les sessions et liens publics antérieurs sont expirés. Les dépôts non confirmés expirent. Les demandes de livraison de liens et les mentions client A3 en attente devenues obsolètes sont neutralisées. Les invitations internes encore en attente sont révoquées et leurs envois pendants sont écartés. Le client existant peut demander un nouveau lien A2 avec sa référence et son email vérifié. Les tickets, publications, documents, paiements et compteurs restent en base. L’annuaire et le logo suivent le nouvel état actif. Les messages déjà remis avant la décision peuvent demeurer dans une boîte email avec des liens désormais expirés. Le journal et la notification plateforme sont écrits dans la transaction. La clé de notification repose sur l’identifiant d’audit et distingue les cycles successifs.

## Monitoring partagé

La maintenance lance un collecteur indépendant des requêtes HTTP. Chaque cycle s’exécute dans un sous-processus à délai global borné, avec au plus quatre sondes simultanées. Un verrou transactionnel consultatif PostgreSQL et le contrôle de fraîcheur évitent la collecte concurrente. Une interruption libère le verrou avec la connexion. Le GET utilise la dernière ligne partagée avec des codes et compteurs filtrés. Il ne produit ni sonde, ni écriture, ni alerte. La vivacité publique reste statique.

| Réglage | Défaut et sens |
|---|---|
| `MONITOR_INTERVAL_SECONDS` | 30 s entre cycles programmés après la collecte, minimum 10 s. |
| `MONITOR_TIMEOUT_SECONDS` | 2 s par opération réseau, configurable entre 1 et 2 s. |
| `MONITOR_BUDGET_SECONDS` | 12 s pour le sous-processus, entre 5 et 25 s. Les résultats manquants passent à `unknown` si une collecte partielle peut être publiée. |
| `MONITOR_STALE_SECONDS` | 90 s avant péremption de l’instantané. Le seuil de retard utilise aussi cette valeur. |
| `MONITOR_API_ORIGIN` | Origine de l’API joignable par la maintenance, à configurer au déploiement. Sans valeur, FastAPI est `unknown` dans l’instantané. |

PostgreSQL et pgvector sont vérifiés par requêtes minimales. Redis utilise PING et les files RQ utilisent les enregistrements de workers et l’âge du premier job. La fraîcheur des workers tient compte du TTL RQ pour éviter de déclarer un worker au repos injoignable. Une file vide desservie par un worker récent est saine. Si Redis manque, l’état RQ est `unknown`. Les boucles de maintenance exposent date d’observation et dernier succès. Les erreurs déjà gérées par élément dans les pollers restent visibles via les compteurs de files et les logs.

Le superviseur `monitoring_worker` conserve les files `knowledge` et `ticket-ai`. Dans le conteneur worker, il vérifie la présence et la lisibilité des fichiers MiniLM et classificateurs, et interroge uniquement le catalogue Ollama. Il ne charge ni modèle ni artefact sérialisé et ne lance aucune inférence. SMTP utilise EHLO/QUIT, sans message réel. Les compteurs distinguent tâches dues, âge de retard, échecs A5 à cinq tentatives et état terminal A3, ce dernier pouvant aussi signifier un destinataire devenu inéligible.

Une ouverture d’incident exige trois états problématiques consécutifs avec le même code. La résolution exige deux observations saines. `unknown` rompt la série et ne clôt pas un incident ouvert. Les files dépendantes de Redis ou SMTP sont neutralisées quand la dépendance explique leur état. Les notifications A5 sont transactionnelles avec l’état d’incident et dédupliquées par destinataire. Si PostgreSQL est indisponible, le système ne peut pas persister d’incident ni publier via A5. Aucun rattrapage d’observations manquantes n’est inventé. Le contrôle externe de `/health` reste nécessaire.

## Validation et déploiement après autorisation

Commande de vérification hors ligne et suite locale ciblée.

```powershell
.venv/Scripts/python.exe -B -m alembic heads
.venv/Scripts/python.exe -B -m alembic upgrade d51e79ac642b:e6a1c72d904b --sql
.venv/Scripts/python.exe -B -m pytest -q tests/test_administration_a6.py tests/test_notifications_a5.py tests/test_subscriptions.py tests/test_statistics_a4.py tests/test_public_portal.py tests/test_ticket_workflow.py tests/test_organization_request_routes.py tests/test_organization_invitation_controller.py tests/test_user_service.py --tb=short
git diff --check
```

La revue finale confirme l’ordre organisation → compte Owner → ressources invalidées. La désactivation du compte verrouille d’abord ses organisations dans l’ordre de leurs identifiants. Les pollers A2 et A5 verrouillent leur demande de livraison avant de traiter les données associées. L’activation neutralise les demandes sous le même verrou de ligne. Un message parti avant l’activation peut donc arriver ensuite, avec un lien expiré. Un ancien envoi ne peut pas rétablir cet accès après activation. La récupération A2 reste possible. L’audit des mutations administratives réussies est transactionnel. Les refus d’autorisation et les usages en lecture ne constituent pas des entrées d’audit.

Le collecteur est désormais arrêté et attendu sur SIGTERM ou à échéance. PostgreSQL limite également la durée d’inactivité de la transaction du collecteur à son budget plus cinq secondes. Ce dernier garde-fou couvre une transaction abandonnée même en cas d’arrêt brutal du superviseur. Le worker RQ dispose d’un délai Compose de 20 s pour l’arrêt du superviseur, qui accorde 10 s à RQ. Un job encore actif à l’échéance dépend des mécanismes de reprise RQ.

### Recette PostgreSQL et monitoring sous PowerShell

Depuis la racine du dépôt, dans une nouvelle session PowerShell. Utiliser le compte du volume PostgreSQL **de test** existant. Les mots de passe PostgreSQL doivent être compatibles avec l’URL construite par l’application. Le fichier d’environnement temporaire ci-dessous contient uniquement la configuration et les deux clés de test. Compose lit le login PostgreSQL de cette session.

```powershell
$py = (Resolve-Path .venv/Scripts/python.exe).Path
$env:POSTGRES_USER = Read-Host 'Utilisateur PostgreSQL du volume isolé'
$pgSecret = Read-Host 'Mot de passe PostgreSQL du volume isolé' -AsSecureString
$env:POSTGRES_PASSWORD = ([pscredential]::new($env:POSTGRES_USER, $pgSecret)).GetNetworkCredential().Password
$env:POSTGRES_DB = 'helpdesk_ia_test'
$env:POSTGRES_HOST = '127.0.0.1'
$env:POSTGRES_PORT = '55432'
$env:HELPDESK_REDIS_PORT = '16379'
$env:REDIS_URL = 'redis://127.0.0.1:16379/0'
$env:SUBSCRIPTION_REDIS_URL = 'redis://redis:6379/0'
$env:OLLAMA_WORKER_URL = ''
$env:SMTP_HOST = '127.0.0.1'
$env:SMTP_PORT = '11025'
$env:PYTHON_DOTENV_DISABLED = '1'
$env:JWT_SECRET_KEY = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$env:PORTAL_TOKEN_KEY = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$env:MONITOR_API_ORIGIN = 'http://host.docker.internal:18000'
$env:HELPDESK_ENV_FILE = Join-Path $env:TEMP ("helpdesk-a6-" + [guid]::NewGuid().ToString('N') + ".env")
$runtimeDir = Join-Path $env:TEMP ("helpdesk-a6-data-" + [guid]::NewGuid().ToString('N'))
$env:HELPDESK_KNOWLEDGE_HOST_DIR = Join-Path $runtimeDir 'knowledge'
$env:KNOWLEDGE_STORAGE_DIR = $env:HELPDESK_KNOWLEDGE_HOST_DIR
$env:PORTAL_LOGO_DIR = Join-Path $runtimeDir 'logos'
New-Item -ItemType Directory -Path $env:KNOWLEDGE_STORAGE_DIR,$env:PORTAL_LOGO_DIR | Out-Null
@(
    "JWT_SECRET_KEY=$env:JWT_SECRET_KEY"
    "PORTAL_TOKEN_KEY=$env:PORTAL_TOKEN_KEY"
    "MONITOR_API_ORIGIN=$env:MONITOR_API_ORIGIN"
    "PYTHON_DOTENV_DISABLED=1"
) | Set-Content -LiteralPath $env:HELPDESK_ENV_FILE -Encoding ascii
$compose = @('--env-file', $env:HELPDESK_ENV_FILE, '-p', 'helpdesk-ia-test',
    '-f', 'compose.test.yaml', '-f', 'compose.knowledge.yaml', '-f', 'compose.subscriptions.yaml')
docker compose @compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Configuration de test invalide' }
docker compose @compose up -d --wait db mailpit redis
if ($LASTEXITCODE -ne 0) { throw 'Démarrage de la pile de test en échec' }

$guard = @'
from app.database import engine
from sqlalchemy import text
if (engine.url.host, engine.url.port, engine.url.database) != ("127.0.0.1", 55432, "helpdesk_ia_test"):
    raise SystemExit("URL PostgreSQL hors cible")
with engine.connect() as conn:
    if conn.scalar(text("SELECT current_database()")) != "helpdesk_ia_test":
        raise SystemExit("Base PostgreSQL hors cible")
    revision = conn.scalar(text("SELECT version_num FROM alembic_version"))
    if revision not in ("d51e79ac642b", "e6a1c72d904b"):
        raise SystemExit(f"Revision de depart inattendue : {revision}")
print(engine.url.render_as_string(hide_password=False))
'@
$dsn = $guard | & $py -B -
if ($LASTEXITCODE -ne 0) { throw 'Cible PostgreSQL non confirmée' }
& $py -B -m alembic upgrade e6a1c72d904b
if ($LASTEXITCODE -ne 0) { throw 'Migration isolée en échec' }
& $py -B -m alembic current

$env:A6_TEST_DATABASE_URL = $dsn
try {
    & $py -B -m pytest -q tests/test_administration_a6_postgresql.py --tb=short
    if ($LASTEXITCODE -ne 0) { throw 'Tests PostgreSQL en échec' }
} finally {
    Remove-Item Env:A6_TEST_DATABASE_URL
    Remove-Variable dsn
}
```

Attendre la révision `e6a1c72d904b (head)` et **3 tests réussis**. Le test de concurrence vérifie la désactivation administrative de l’organisation et celle du compte Owner dans le même scénario. Exécuter les tests avec la maintenance isolée arrêtée. Si elle tourne déjà, utiliser `docker compose @compose stop subscription-maintenance` avant les tests.

Pour le monitoring, créer une seule fois un Platform Admin de démonstration, ou reprendre l’identifiant de test déjà provisionné.

```powershell
$adminEmail = 'a6-monitoring@example.org'
# À omettre si cet administrateur de test existe déjà.
& $py -B -m scripts.create_demo_admin $adminEmail

$api = Start-Process -FilePath $py -ArgumentList '-B','-m','uvicorn','app.main:app','--host','0.0.0.0','--port','18000' -WindowStyle Hidden -PassThru
docker compose @compose up -d --build knowledge-worker subscription-maintenance
if ($LASTEXITCODE -ne 0) { throw 'Démarrage des workers isolés en échec' }
docker compose @compose ps
docker compose @compose logs --tail 40 knowledge-worker subscription-maintenance
Invoke-RestMethod 'http://127.0.0.1:18000/health'
$adminSecret = Read-Host 'Mot de passe Platform Admin de test' -AsSecureString
$adminPassword = ([pscredential]::new($adminEmail, $adminSecret)).GetNetworkCredential().Password
$login = Invoke-RestMethod 'http://127.0.0.1:18000/auth/login' -Method Post -ContentType 'application/x-www-form-urlencoded' -Body @{username=$adminEmail;password=$adminPassword}
Remove-Variable adminPassword
Start-Sleep -Seconds 75
$headers = @{Authorization="Bearer $($login.access_token)"}
Invoke-RestMethod 'http://127.0.0.1:18000/admin/monitoring' -Headers $headers | ConvertTo-Json -Depth 8
```

Ports hôte de la pile isolée : PostgreSQL `55432`, Redis `16379`, SMTP Mailpit `11025`, interface Mailpit `18025` et FastAPI `18000`. Les conteneurs utilisent `db:5432`, `redis:6379` et `mailpit:1025`. Depuis la maintenance Docker Desktop, l’origine API est `http://host.docker.internal:18000`. Pour une maintenance lancée directement sous Windows, l’origine équivalente est `http://127.0.0.1:18000`.

Attendre un instantané récent et les états `available` pour FastAPI, PostgreSQL, pgvector, Redis et SMTP. Les files RQ doivent signaler le worker sur `knowledge` et `ticket-ai`. Les sondes d’artefacts reflètent les répertoires montés. Ollama est `unknown` sans URL dédiée. Pour tester une instance Ollama de validation lancée sous Windows et accessible depuis Docker, définir `$env:OLLAMA_WORKER_URL = 'http://host.docker.internal:11434'` avant de démarrer les workers, avec le port et le modèle réellement configurés pour cette instance. La sonde vérifie le catalogue. Elle ne lance aucune inférence. Contrôler également un GET sans jeton, puis vérifier que deux lectures consécutives utilisent le même instantané entre deux collectes.

```powershell
Stop-Process -Id $api.Id
docker compose @compose stop subscription-maintenance knowledge-worker redis mailpit db
Remove-Item -LiteralPath $env:HELPDESK_ENV_FILE
```

La recette conserve les volumes isolés. Les résultats confirmés de l’environnement principal sont consignés ci-dessous.

## Validation finale sur l’environnement principal

- **PostgreSQL `helpdesk_ia`.** Le compteur après migration était de deux utilisateurs. L’initialisation ultérieure d’un Platform Admin principal actif a volontairement porté ce compteur à trois. Cette création a eu lieu hors du workflow API et du journal d’audit A6. Le script temporaire utilisé pour cette création a été supprimé.
- **Docker et FastAPI.** Les deux workers principaux ont été reconstruits avec succès et les cinq conteneurs sont démarrés. `GET /health` a répondu avec succès et OpenAPI expose **92 chemins**. L’authentification du Platform Admin a réussi.
- **Monitoring.** L’ajout de `MONITOR_API_ORIGIN=http://host.docker.internal:8000` dans le `.env` principal, suivi de la recréation de `subscription-maintenance` sans reconstruction de son image, a rétabli la sonde FastAPI. L’instantané final du **5 décembre 2026** à `2026-12-05T01:17:15.080441Z` indique **13 composants disponibles sur 13** et `stale=False`.

### Démarrage de FastAPI pour une sonde depuis Docker Desktop

Sur Windows, démarrer FastAPI depuis la racine du dépôt avec une écoute accessible à Docker Desktop sur le port configuré. Pour la pile principale, utiliser le port `8000`.

```powershell
.venv/Scripts/python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Dans le fichier d’environnement chargé par `subscription-maintenance`, renseigner `MONITOR_API_ORIGIN=http://host.docker.internal:8000`. Depuis le conteneur, `host.docker.internal` désigne l’hôte Windows. Après un changement de cette variable, recréer le conteneur de maintenance pour qu’il recharge son environnement.

```powershell
docker compose -f compose.yaml -f compose.knowledge.yaml -f compose.subscriptions.yaml up -d --no-deps --no-build --force-recreate subscription-maintenance
Invoke-RestMethod 'http://127.0.0.1:8000/health'
```

Attendre le cycle de collecte suivant et vérifier l’état de FastAPI dans `GET /admin/monitoring` avec un compte Platform Admin. Pour la pile isolée, conserver son fichier d’environnement dédié et utiliser le port `18000` avec l’origine `http://host.docker.internal:18000`, selon la recette ci-dessus.

### Limites de la validation

Aucune restauration réelle de la sauvegarde PostgreSQL n’a été effectuée. La présence et la lisibilité des artefacts ML ne constituent pas un test d’inférence. La disponibilité d’Ollama et du modèle dans son catalogue ne garantit pas la qualité de génération.

## Fichiers de la mission

| Groupe | Fichiers |
|---|---|
| Créés · API | `app/controllers/admin_controller.py`, `app/schemas/administration.py`, `app/services/admin_queries.py` |
| Créés · état et logique | `app/models/administration.py`, `app/services/audit_service.py`, `app/services/organization_activation.py`, `app/services/monitoring_probe.py`, `app/services/monitoring_state.py`, `app/services/monitoring_worker.py` |
| Créés · migration, tests et rapport | `alembic/versions/e6a1c72d904b_administration.py`, `tests/test_administration_a6.py`, `tests/test_administration_a6_postgresql.py`, ce rapport |
| Modifiés · API et modèles | `app/controllers/organization_controller.py`, `app/controllers/subscription_controller.py`, `app/controllers/user_controller.py`, `app/main.py`, `app/models/__init__.py` |
| Modifiés · intégrations | `app/services/organization_invitation_service.py`, `app/services/organization_member_service.py`, `app/services/organization_request_service.py`, `app/services/organization_service.py`, `app/services/public_portal_service.py`, `app/services/statistics_service.py`, `app/services/subscription_maintenance.py`, `app/services/subscription_service.py`, `app/services/user_service.py` |
| Modifiés · Compose, tests et contrats | `compose.knowledge.yaml`, `compose.subscriptions.yaml`, `tests/test_user_service.py`, `docs/phase12/api-contracts.md` |

Les sondes RQ lisent les champs de heartbeat et d’horodatage des jobs, sans charger le payload des jobs ni nettoyer le registre Redis. Le sondage lit jusqu’à 200 heartbeats par file et conserve uniquement des compteurs. Les droits et l’état d’éligibilité restent traités par les services métier.

## Résultats exécutés

### Correctif du manifeste de classification

La validation réelle a révélé un faux état `degraded / artifacts_invalid` pour le manifeste de classification d’environ 109 Ko. La sonde lit désormais au plus 1 Mio plus un octet, rejette explicitement tout dépassement avant l’analyse JSON et exige toujours que `version` et `scikit_learn` soient des chaînes. Pour les fichiers Joblib, la sonde vérifie uniquement leur lisibilité, sans désérialisation.

La suite ciblée A6 a donné **19 tests réussis en 16,94 s**, dont six cas de régression sur les manifestes. Le relevé final de l’environnement principal confirme la disponibilité des composants de classification.

La suite ciblée finale a donné **128 tests réussis en 46,97 s**, sans échec ni test ignoré, dont **11 scénarios A6**. Les autres tests couvrent les régressions directement concernées des comptes, invitations, demandes d’organisation, abonnements, portail, tickets, statistiques et notifications. Les tests A6 vérifient la récupération du suivi après activation, le journal et le rollback incluant l’inbox, les droits, les lectures sans mutation, les quatre états, la péremption, le délai du sous-processus et les sondes factices sans inférence ni envoi.

Lors de la revue avant déploiement, OpenAPI comptait **92 chemins**. Alembic reconnaissait `e6a1c72d904b` comme tête et a généré le SQL PostgreSQL hors ligne. Les **3 tests PostgreSQL A6** ont été collectés sans exécution et `git diff --check` a réussi.

Après les corrections de revue, **90 tests ciblés SQLite et mocks ont réussi en 35,91 s**. Ce rejeu recouvre la campagne initiale et comprend les deux cas de nettoyage du collecteur. Les **3 tests PostgreSQL** ont été collectés en **2,94 s**. Le rendu statique de Compose confirme la cible `helpdesk_ia_test`, les ports isolés et l’origine de FastAPI injectée dans la maintenance. Aucun conteneur n’a été démarré.

Les séries de 128, 90 et 19 tests se recouvrent. Leurs résultats sont présentés par campagne, sans total cumulé. La collecte des tests PostgreSQL reste un résultat distinct de la validation technique sur l’environnement principal.
