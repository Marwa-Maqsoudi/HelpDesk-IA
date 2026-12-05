# HelpDesk IA · Validation globale du backend

La troisième campagne a exécuté **414 tests avec 414 réussites**, en **74,79 s**, avec un code de sortie **0**. Le commit de référence est `45947df`. Le résultat final couvre ce commit et les cinq fichiers de correction détaillés ci-dessous.

## 1. Objectifs

Exécuter la suite backend complète après A6, réunir les tests SQLite, PostgreSQL et SMTP dans une même campagne, puis résoudre les régressions avant le démarrage du frontend React. Les trois campagnes successives ont chacune exécuté les mêmes 414 cas. Leurs résultats ne s’additionnent pas.

## 2. Environnement isolé

Chaque campagne a utilisé un projet Docker Compose dédié sous Windows, un volume PostgreSQL de campagne et une boîte Mailpit initialement vide. Les services étaient accessibles sur la boucle locale. Les processus `knowledge-worker` et `subscription-maintenance` sont restés arrêtés pour éviter qu’ils consomment les files, les emails ou le verrou de collecte A6.

| Service | Cible de test | Port hôte |
|---|---|---:|
| PostgreSQL 16 et pgvector 0.8.7 | `helpdesk_ia_test`, image `pgvector/pgvector:0.8.7-pg16-trixie` | 55432 |
| Redis | Service isolé, image `redis:7-alpine` | 16379 |
| Mailpit | SMTP local et interface HTTP de contrôle, sans relais externe | 11025 / 18025 |

La pile principale et sa base `helpdesk_ia` sur le port 5432 restent hors du périmètre. La recette utilise un fichier d’environnement Compose vide hors du dépôt et désactive le chargement Python du `.env` principal. Voir [Compose de test](../../compose.test.yaml) et [Compose Redis](../../compose.knowledge.yaml).

## 3. Dépendances

L’interpréteur de référence est **Python 3.13.9** dans `.venv`. Les versions de la suite proviennent de [requirements.txt](../../requirements.txt), dont pytest 9.1.1, et de [requirements-ai.txt](../../requirements-ai.txt) pour Redis 7.4.1, RQ 2.12.0, langdetect 1.0.9 et ReportLab 5.1.3. La procédure de reproduction inclut `pip check`.

Les tests d’indexation et de génération emploient des doublures. Les règles de classification et la détection de langue sont exercées sans charger les artefacts Joblib. Les bibliothèques Redis et RQ sont nécessaires, même lorsque certaines sondes utilisent un Redis simulé. La suite ne nécessite ni worker RQ actif, ni serveur FastAPI externe, ni instance Ollama, ni modèle MiniLM.

## 4. Validation des migrations

Les **17 migrations Alembic** ont réussi sur une base PostgreSQL neuve et ont abouti à **`e6a1c72d904b`**. La procédure vérifie l’URL effective, le nom de base et le rôle directement auprès du serveur avant toute migration. Elle contrôle ensuite la révision finale et la version de l’extension `vector` avant l’exécution de pytest. Les tests PostgreSQL A6 exercent notamment le refus d’`UPDATE`, de `DELETE` et de `TRUNCATE` sur le journal d’audit.

## 5. Comparaison des campagnes

| Campagne | Tests exécutés | Passed | Failed | Errors | Skipped | Deselected | Durée pytest | Code de sortie |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 · Référence | 414 | 405 | 9 | 0 | 0 | 0 | 85,41 s | 1 |
| 2 · Après les premiers correctifs | 414 | 413 | 1 | 0 | 0 | 0 | 62,11 s | 1 |
| 3 · Après correction du dernier scénario | 414 | 414 | 0 | 0 | 0 | 0 | 74,79 s | 0 |

Les durées proviennent de la synthèse terminal de `pytest.log`. Les décomptes ont été recoupés avec `pytest.xml`. Les trois synthèses terminal n’affichent pas de compteur d’avertissements. Ces durées décrivent la suite de tests et ne constituent pas une mesure de performance de l’application.

| Campagne | Dossier local sous `%TEMP%` |
|---|---|
| 1 | `helpdesk-ia-suite-aef1429c5e85` |
| 2 | `helpdesk-ia-suite-e86e615969e6` |
| 3 | `helpdesk-ia-suite-2a1025a3498e` |

Chaque dossier contient `pytest.log` et `pytest.xml`.

## 6. Analyse des neuf échecs initiaux

| Groupe | Cas | Cause racine |
|---|---:|---|
| Transfert de propriété | 3 | L’appel à `record_audit` référençait `current_user_id`, absent de la méthode. Le `NameError` survenait avant le commit et faisait annuler le transfert. |
| Génération des invitations | 4 | Les mocks visaient `organization_invitation_service.secrets.token_urlsafe`. Depuis A5, le nonce et le jeton dérivé sont produits par `mail_dispatch_service`. Le patch du symbole inexistant échouait avant l’exécution du scénario. |
| Renvoi d’une invitation expirée en présence d’un doublon | 1 | La fixture ne fixait pas `quota_suspended`. Le `MagicMock` correspondant était évalué comme vrai, donc le contrôle A6 refusait légitimement l’adhésion avec `403 membership_suspended` avant la vérification du doublon. |
| Approbation concurrente avec une désactivation | 1 | Le test interceptait `Session.execute` alors que le `SELECT … FOR UPDATE` du demandeur passe par `Session.scalar`. Le signal attendu ne pouvait pas être émis par ce crochet. |

### Échec restant après les premiers correctifs

Après rétablissement du transfert, le scénario séquentiel a effectivement atteint la désactivation volontaire. Le transfert conserve l’adhésion de l’ancien Owner active sous le rôle Admin. Lors de la désactivation, le service relit les rôles sous verrou et constate que l’utilisateur ne possède plus l’organisation. Il désactive ensuite ses adhésions encore actives, incrémente la version d’authentification et désactive son compte. L’organisation et le nouvel Owner restent actifs. L’ancienne assertion attendait à tort une adhésion active après cette opération, à la différence du scénario concurrent correspondant.

Une réactivation ultérieure est une opération distincte. Pour un compte ordinaire volontairement désactivé, le parcours par invitation vérifie l’éligibilité du compte, le mot de passe, l’adresse et le quota du rôle avant de réactiver une adhésion. La désactivation volontaire conserve la ligne et son identifiant historique. Voir [désactivation du compte](../../app/services/user_service.py#L305) et [acceptation d’invitation](../../app/services/organization_invitation_service.py#L314).

## 7. Corrections livrées

| Fichier | Correction |
|---|---|
| [organization_member_service.py](../../app/services/organization_member_service.py#L430) | L’audit utilise `current_owner_id`, fourni par le contrôleur authentifié et validé en tant qu’Owner sous verrou. Les permissions, les verrous et le commit restent inchangés. |
| [test_organization_member_service.py](../../tests/test_organization_member_service.py#L575) | Le scénario de transfert contrôle la persistance de l’audit, l’identification de l’ancien Owner comme acteur et l’adhésion du nouvel Owner comme ressource. |
| [test_organization_invitation_service.py](../../tests/test_organization_invitation_service.py#L806) | Les fixtures représentent un Owner opérationnel et un abonnement Free. Le succès contrôle le nonce, la dérivation du jeton, son empreinte stockée et la demande d’envoi. Les refus conservent les assertions de rollback et d’absence de génération. |
| [test_invitation_deactivation_concurrency.py](../../tests/test_invitation_deactivation_concurrency.py#L329) | La synchronisation observe le verrou du demandeur via `Session.scalar`. Une exception du thread remonte directement. Le test vérifie toujours le blocage PostgreSQL, puis la reprise et la cascade, avec les mêmes délais. |
| [test_owner_deactivation_transfer_concurrency.py](../../tests/test_owner_deactivation_transfer_concurrency.py#L137) | Le scénario séquentiel vérifie l’adhésion active après le transfert puis inactive après la désactivation, avec le même identifiant. Il contrôle le rejet du JWT antérieur avec `401`, l’accès Owner du successeur, l’état actif de l’organisation et la conservation de l’audit. |

Aucun cas n’a été supprimé, exclu ou marqué `skip` ou `xfail` pour obtenir le résultat final.

## 8. Périmètre effectivement exécuté

Les **414 scénarios** incluent les tests unitaires et SQLite, les tests d’API via `TestClient`, les tests PostgreSQL réels sur la base migrée et le test SMTP A5 contre Mailpit. Le périmètre couvre notamment l’authentification, l’isolation tenant et les rôles, les organisations et adhésions, les invitations, les quotas et abonnements, le portail public, le workflow des tickets, les exports et reçus, les notifications, l’audit et le monitoring. Les scénarios PostgreSQL A4 à A6 incluent les agrégations, la déduplication et les verrous. Le scénario Mailpit contrôle l’arrivée de deux courriels dans une boîte initialement vide. Les sondes de monitoring testées avec des doublures ne valent pas validation de l’ensemble des services réels à partir d’un même instantané.

## 9. Procédure de reproduction sous PowerShell

Utiliser le même état de code que la campagne 3, soit `45947df` avec les corrections de la section 7, ou le commit qui les intègre. Exécuter depuis la racine du dépôt. Chaque membre de l’équipe doit disposer de son propre environnement, ou attendre la libération des ports de campagne sur une machine partagée. Les noms de projet et de volume sont propres à chaque exécution.

### Préparer Python et le projet Docker

```powershell
$ErrorActionPreference = 'Stop'
if (-not (Test-Path '.venv/Scripts/python.exe')) {
    py -3.13 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Création du venv en échec.' }
}
$py = (Resolve-Path '.venv/Scripts/python.exe').Path
& $py -B -c "import sys; raise SystemExit(0 if sys.version_info[:3] == (3,13,9) else 'Python 3.13.9 requis')"
if ($LASTEXITCODE -ne 0) { throw 'Version Python incorrecte.' }
& $py -m pip install -r requirements.txt redis==7.4.1 rq==2.12.0 langdetect==1.0.9 reportlab==5.1.3
if ($LASTEXITCODE -ne 0) { throw 'Installation en échec.' }
& $py -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dépendances incompatibles.' }

$project = 'helpdesk-ia-suite-' + [guid]::NewGuid().ToString('N').Substring(0, 12)
$runDir = Join-Path $env:TEMP $project
New-Item -ItemType Directory -Path $runDir | Out-Null
$envFile = Join-Path $runDir 'compose.empty.env'
New-Item -ItemType File -Path $envFile | Out-Null
@('PYTEST_ADDOPTS','PYTEST_PLUGINS','PYTEST_DISABLE_PLUGIN_AUTOLOAD','PYTHONOPTIMIZE',
  'PGHOSTADDR','PGSERVICE','PGSERVICEFILE','PGOPTIONS','OLLAMA_URL',
  'A4_TEST_DATABASE_URL','A5_TEST_DATABASE_URL','A6_TEST_DATABASE_URL') |
    ForEach-Object { Remove-Item "Env:$_" -ErrorAction SilentlyContinue }
$env:PYTHON_DOTENV_DISABLED = '1'
$env:POSTGRES_HOST = '127.0.0.1'
$env:POSTGRES_PORT = '55432'
$env:POSTGRES_DB = 'helpdesk_ia_test'
$env:POSTGRES_USER = 'helpdesk_suite'
$env:POSTGRES_PASSWORD = [guid]::NewGuid().ToString('N')
$env:JWT_SECRET_KEY = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$env:JWT_ALGORITHM = 'HS256'
$env:PORTAL_TOKEN_KEY = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$env:PORTAL_FRONTEND_URL = 'http://localhost:5173'
$env:FRONTEND_URL = 'http://localhost:5173'
$env:HELPDESK_REDIS_PORT = '16379'
$env:REDIS_URL = 'redis://127.0.0.1:16379/0'
$env:SMTP_HOST = '127.0.0.1'
$env:SMTP_PORT = '11025'
$env:SMTP_FROM_EMAIL = 'helpdesk-suite@example.invalid'
$env:A5_RUN_MAILPIT = '1'
$env:PORTAL_LOGO_DIR = Join-Path $runDir 'logos'
$env:KNOWLEDGE_STORAGE_DIR = Join-Path $runDir 'knowledge'
$env:CLASSIFICATION_MODEL_DIR = Join-Path $runDir 'classifiers'
$env:EMBEDDING_MODEL_DIR = Join-Path $runDir 'embeddings'
New-Item -ItemType Directory -Path $env:PORTAL_LOGO_DIR,$env:KNOWLEDGE_STORAGE_DIR,$env:CLASSIFICATION_MODEL_DIR,$env:EMBEDDING_MODEL_DIR | Out-Null

$compose = @('--env-file', $envFile, '-p', $project, '-f', 'compose.test.yaml', '-f', 'compose.knowledge.yaml')
docker compose @compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Configuration Compose invalide.' }
docker compose @compose up -d --wait --wait-timeout 90 db redis mailpit
if ($LASTEXITCODE -ne 0) { throw 'Démarrage de la pile isolée en échec.' }
$mapping = docker compose @compose port db 5432
if ($LASTEXITCODE -ne 0 -or $mapping -ne '127.0.0.1:55432') { throw 'Port PostgreSQL inattendu.' }
$redis = docker compose @compose exec -T redis redis-cli ping
if ($LASTEXITCODE -ne 0 -or $redis -ne 'PONG') { throw 'Redis isolé indisponible.' }
docker compose @compose images
```

### Vérifier la cible, migrer et exécuter la suite

```powershell
$runner = @'
import json
import os
from urllib.request import ProxyHandler, build_opener

from sqlalchemy import text
from app.database import engine

url = engine.url
if (url.drivername, url.host, url.port, url.database, url.username) != (
    "postgresql+psycopg", "127.0.0.1", 55432, "helpdesk_ia_test", "helpdesk_suite"
):
    raise SystemExit("URL PostgreSQL hors cible")

mode = os.environ["HELPDESK_SUITE_STAGE"]
with engine.connect() as conn:
    target = conn.execute(text(
        "SELECT current_database(), current_user, inet_server_port()"
    )).one()
    if tuple(target) != ("helpdesk_ia_test", "helpdesk_suite", 5432):
        raise SystemExit("PostgreSQL ne confirme pas la cible")
    if mode == "preflight":
        if conn.scalar(text(
            "SELECT count(*) FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
        )) != 0:
            raise SystemExit("Le schéma de campagne doit être neuf")
    elif mode == "run":
        revisions = conn.scalars(text("SELECT version_num FROM alembic_version")).all()
        vector = conn.scalar(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
        if revisions != ["e6a1c72d904b"] or vector != "0.8.7":
            raise SystemExit("Révision Alembic ou version pgvector inattendue")
    else:
        raise SystemExit("Étape inconnue")

if mode == "preflight":
    print("Cible PostgreSQL isolée et schéma neuf confirmés")
    raise SystemExit(0)

opener = build_opener(ProxyHandler({}))
with opener.open("http://127.0.0.1:18025/api/v1/messages", timeout=5) as response:
    if json.load(response)["messages"]:
        raise SystemExit("La boîte Mailpit isolée doit être vide")

for phase in ("A4", "A5", "A6"):
    os.environ[f"{phase}_TEST_DATABASE_URL"] = url.render_as_string(hide_password=False)

import pytest

raise SystemExit(pytest.main([
    "-q", "-ra", "--tb=short", "-p", "no:cacheprovider",
    "--durations=10", "--junitxml", os.environ["HELPDESK_SUITE_XML"],
]))
'@

$env:HELPDESK_SUITE_STAGE = 'preflight'
$runner | & $py -B -
if ($LASTEXITCODE -ne 0) { throw 'Cible PostgreSQL non confirmée.' }
& $py -B -m alembic upgrade e6a1c72d904b
if ($LASTEXITCODE -ne 0) { throw 'Migration isolée en échec.' }

$env:HELPDESK_SUITE_STAGE = 'run'
$env:HELPDESK_SUITE_XML = Join-Path $runDir 'pytest.xml'
$log = Join-Path $runDir 'pytest.log'
$runner | & $py -B - 2>&1 | Tee-Object -FilePath $log
$pytestExit = $LASTEXITCODE
"Code de sortie pytest : $pytestExit"
"Rapports : $runDir"
Get-Content -LiteralPath $log -Tail 20
docker compose @compose stop db redis mailpit
```

N’utiliser aucun filtre de sélection ni parallélisation. Partager le commit, l’état des correctifs, la version Python, les identifiants d’images, la révision de base et la synthèse pytest. Mailpit et Redis utilisent des tags susceptibles d’évoluer. Comparer les identifiants d’images entre postes pour distinguer un changement d’environnement d’une régression. Conserver les rapports localement et les relire avant tout partage. L’arrêt indiqué conserve les volumes et ne vise que le nouveau projet.

## 10. Limites et conclusion

La campagne valide les comportements couverts par les tests sur le code corrigé et l’environnement isolé décrit ici. Elle ne constitue ni une certification de sécurité, ni un test de charge, ni une validation de la qualité des modèles IA en conditions réelles. L’application des migrations sur une base neuve ne valide pas la restauration d’une sauvegarde ni la reprise de tous les jeux de données historiques. Mailpit valide le dépôt SMTP local, tandis que la délivrabilité externe et les garanties de reprise de bout en bout des workers restent hors périmètre.

Avec **414 réussites, aucun échec, aucune erreur, aucun test ignoré ou désélectionné et un code de sortie 0**, le critère de validation globale du backend fixé après A6 est atteint.
