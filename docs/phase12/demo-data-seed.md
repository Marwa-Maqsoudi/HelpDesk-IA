# Données de démonstration locales

Le script `scripts/seed_helpdesk_demo.py` prépare TechNova Solutions et ShopEase sur Pro, puis EduConnect sur Free. La base ciblée est `helpdesk_ia` sur localhost:5432, à la révision `e6a1c72d904b`. Le script vérifie la cible et l’existence d’un Platform Admin actif. Il exige une sauvegarde récente au format PostgreSQL custom et son SHA-256. Une transaction et un verrou consultatif sérialisent les exécutions. Les trois organisations sont identifiées par leurs noms, leurs slugs et un marqueur de démonstration. Une collision avec une organisation existante interrompt l’opération.

Les comptes fictifs sont regroupés dans `data/helpdesk-demo-access.json`, ignoré par Git. Chaque compte reçoit un mot de passe aléatoire propre, haché par le mécanisme de l’application. Les comptes existants conservent leurs identifiants.

| Organisation | Offre | Owner | Admins | Agents |
| --- | --- | --- | --- | --- |
| TechNova Solutions | Pro | `owner1@technova-solutions.example.com` | `admin1` à `admin2` sur le même domaine | `agent1` à `agent6` sur le même domaine |
| ShopEase | Pro | `owner1@shopease.example.com` | `admin1` à `admin2` sur le même domaine | `agent1` à `agent5` sur le même domaine |
| EduConnect | Free | `owner1@educonnect.example.com` | `admin1@educonnect.example.com` | `agent1@educonnect.example.com` |

Pour B5, utilisez `agent1@technova-solutions.example.com`. Les clients sont des contacts externes fictifs sans compte utilisateur. Les demandes historiques sont réparties sur environ 90 jours, avec une concentration sur la dernière semaine. Les propositions et les classifications historiques portent une provenance synthétique et la recherche documentaire utilise de vrais vecteurs MiniLM stockés dans pgvector. La relance d’une classification ou d’une génération depuis B5 passe par le pipeline habituel.

Les invitations en attente peuvent être renvoyées depuis l’interface pour produire un lien exploitable. Pour tester un parcours client complet, soumettez une nouvelle demande depuis `/support` puis utilisez la boîte Mailpit locale. Les anciens tickets ont un dossier de suivi et une référence. Leurs liens initiaux ont expiré et peuvent être renouvelés via la récupération habituelle. Le seed n’envoie aucun email et ne lance aucune inférence Ollama.

## Résultat vérifié

Le seed a créé 20 comptes fictifs, 40 contacts externes, 150 tickets, 25 documents Markdown prêts, 1 122 événements, 138 réponses dont 72 publications, 60 notifications, 8 invitations, 5 demandes d’organisation et 10 paiements simulés. PostgreSQL compte 54 tickets sur les 7 derniers jours, 81 sur les 30 derniers jours et 150 sur les 90 derniers jours. Le nombre de comptes est passé de 3 à 23, dont un Platform Admin actif avant et après.

Les contrôles SQL ont trouvé zéro affectation invalide, publication incohérente, source rattachée à un autre tenant ou écart de quota mensuel. PostgreSQL utilise pgvector 0.8.7. Le rejeu a renvoyé `already_seeded` avec les mêmes compteurs. Chrome a confirmé l’annuaire des trois organisations sur le frontend habituel et 34 tickets affectés à l’Agent principal.

La vérification via le proxy Vite a confirmé les connexions représentatives Owner, Admin et Agent, les séries et décisions humaines Pro ainsi que la recherche RAG. La première recherche a dépassé le délai du client d’essai lors du chargement initial de MiniLM. La requête suivante a renvoyé des passages de TechNova. Deux tentatives initiales du seed ont été annulées par PostgreSQL avant la correction de l’ordre de sauvegarde de la période Pro. Les compteurs finaux et le rejeu confirment l’absence de lignes dupliquées.

## Sauvegarde et restauration

La sauvegarde avant insertion est `data/backups/helpdesk_before_demo_20261206-172430.dump`, 124 713 octets. Le catalogue `pg_restore` compte 317 lignes. Les deux empreintes SHA-256, côté Windows et côté conteneur, correspondent à `62f1210d172543b1f93c07fe0d3b0acfe7557f05382224ccf9abe5f7aab93802`. La vérification porte sur la copie et le catalogue.

Pour tester une restauration sans remplacer la base principale, utilisez un nom de base neuf. `createdb` échoue si ce nom existe. Les commandes suivantes utilisent la sauvegarde locale. Elles n’ont pas été exécutées.

```powershell
$dump = 'data/backups/helpdesk_before_demo_20261206-172430.dump'
$expected = '62f1210d172543b1f93c07fe0d3b0acfe7557f05382224ccf9abe5f7aab93802'
if ((Get-FileHash -Algorithm SHA256 $dump).Hash -ne $expected) { throw 'Empreinte incorrecte' }
$target = 'helpdesk_ia_restore_' + (Get-Date -Format 'yyyyMMddHHmmss')
$containerDump = "/tmp/$target.dump"
docker cp $dump "helpdesk-postgres:${containerDump}"
if ($LASTEXITCODE) { throw 'Copie impossible' }
docker exec helpdesk-postgres sh -c 'createdb -U "$POSTGRES_USER" "$1"' sh $target
if ($LASTEXITCODE) { throw 'Création de la base de vérification impossible' }
docker exec helpdesk-postgres sh -c 'pg_restore -U "$POSTGRES_USER" --exit-on-error --single-transaction -d "$1" "$2"' sh $target $containerDump
if ($LASTEXITCODE) { throw 'Restauration échouée' }
docker exec helpdesk-postgres sh -c 'psql -X -U "$POSTGRES_USER" -d "$1" -Atc "select current_database(), version_num from alembic_version"' sh $target
if ($LASTEXITCODE) { throw 'Vérification de la restauration échouée' }
```

Une restauration complète récupère l’état PostgreSQL au moment du dump. Elle n’inclut pas le stockage documentaire sous `data/private-knowledge` et les changements postérieurs au dump exigent une stratégie de conservation séparée.

## Relancer le script

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
.venv/Scripts/python.exe -B -m scripts.seed_helpdesk_demo --backup data/backups/helpdesk_before_demo_20261206-172430.dump --sha256 62f1210d172543b1f93c07fe0d3b0acfe7557f05382224ccf9abe5f7aab93802
```

La commande accepte une sauvegarde vérifiée de moins de 24 heures. Les exécutions suivantes détectent le jeu existant et affichent son état sans ajouter de doublons. Les plages de dates et les abonnements conservent leur évolution normale en fonction de la date réelle.
