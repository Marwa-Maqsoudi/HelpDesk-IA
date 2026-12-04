# Phase 12A · Mission A4 — Statistiques, exports et reçus

## Architecture et périmètre

Le point de départ est `b40e3e0` sur `main`. A4 utilise les tables A3 et les droits d’adhésion et d’abonnement existants. Le contrôleur enregistre six routes GET. Les schémas valident les résultats et le service calcule les agrégats en SQL, avec fenêtres et tailles de réponse bornées. CSV et PDF réutilisent les mêmes données validées que JSON. Le rendu s’effectue après libération de la transaction. Aucun modèle existant, aucune migration et aucun mécanisme A5 n’ont été ajoutés ou modifiés.

| Fichier | Rôle |
|---|---|
| `app/main.py` | Enregistrement du routeur |
| `app/controllers/statistics_controller.py` | Fenêtres, rôles et routes |
| `app/schemas/statistics.py` | DTO des trois périmètres |
| `app/services/statistics_service.py` | Agrégats SQL, plan effectif et sélection du reçu |
| `app/services/statistics_export.py` | CSV neutralisé, PDF paginé et en-têtes |
| `tests/test_statistics_a4.py` | Tests HTTP sur SQLite en mémoire et analyse des fichiers générés |
| `docs/phase12/api-contracts.md` | Contrats A4 |

## Définitions et périmètres

Les dates sont des jours UTC. La période `[start, end)` est bornée à 366 jours, et couvre par défaut les 30 derniers jours dont le jour courant. Les jours vides valent zéro et les moyennes sans échantillon valent `null`.

- **Organisation Free et Pro.** `tickets` couvre les tickets créés dans la période, archives comprises. Les ventilations par statut, affectation et urgence reflètent les valeurs enregistrées à la consultation. `operational_tickets` couvre le stock non archivé à la consultation, indépendamment des dates de création. La liste récente exclut les archives et reste filtrée par date de création. Les membres et les documents sont des instantanés. Les membres opérationnels ont un compte et une adhésion actifs et ne sont pas suspendus. Les documents actifs suspendus sont comptés séparément. Le quota des tickets vient du compteur courant et se renouvelle le premier du mois suivant à minuit UTC. L’archivage ne restitue pas de quota.
- **Historique Pro.** La série des entrées utilise `Ticket.created_at`. Celle des résolutions compte les publications par date, avec un point par cycle publié, archives comprises. Les distributions sélectionnent les tickets créés dans la fenêtre. Les catégories et langues sont limitées aux 30 valeurs les plus fréquentes avec regroupement du reliquat. La charge actuelle compte les tickets actifs affectés. La colonne historique compte les tickets distincts par auteur de publication et par fenêtre. Un même ticket peut compter pour deux Agents si chacun a publié lors d’un cycle différent. Le tableau renvoie jusqu’à 50 Agents, ordonnés par charge puis identifiant.
- **Durées.** La première réponse est mesurée de la création à la première publication explicite du ticket. La résolution est mesurée par cycle, depuis la création pour le cycle initial et depuis l’événement de réouverture pour les cycles suivants. La sélection repose sur la date de publication dans la période. Les publications avec données manquantes ou ordre de dates incohérent sont exclues. Chaque moyenne fournit le nombre d’échantillons. Les anciennes réponses finales sans publication A3 ne sont pas datées artificiellement.
- **IA.** L’activité utilise les événements du pipeline. Les propositions et les abstentions enregistrées utilisent la date de création de la proposition. Les abstentions sans proposition utilisent l’événement de terminaison. Les tentatives échouées sont comptées depuis les événements A3 `processing_failed`. Pour un traitement avec trois tentatives, l’événement du troisième échec compte aussi comme un traitement épuisé. Les propositions avec l’état `failed` forment un compteur distinct. Le service ne fait aucune somme entre ces compteurs. Les décisions humaines utilisent la date de revue. Le taux est `acceptées / (acceptées + corrigées + rejetées)`. Il décrit les décisions humaines sur les propositions revues durant la période. Il vaut `null` si aucune proposition n’a été revue.
- **Agent.** Attribution actuelle et organisation sélectionnée pour la vue personnelle. L’activité récente concerne ses propres actions sur ses tickets non archivés. Les publications et les décisions avancées sont attribuées à leurs auteurs historiques dans ce périmètre. Les événements automatiques sans acteur ne sont pas imputés à un Agent.
- **Plateforme.** Comptes, organisations, adhésions, plan et états courants sont des instantanés. Les demandes, tickets et paiements sont filtrés par création. La série couvre les créations de ces objets et des organisations. Les offres distinguent Pro en cours, Free effectif et lignes manquantes. Les états de souscription distinguent période active, annulation en fin de période, période échue encore stockée et absence de ligne. Les expirations enregistrées sont aussi comptées par date de fin de période. Le volume de tickets inclut les archives, avec compteur séparé. Le stock opérationnel exclut les archives et ignore la fenêtre de création. Les montants somment les transactions simulées réussies en MAD.

## Téléchargements et permissions

L’API réutilise l’identité JWT, l’adhésion active, les restrictions d’abonnement et le rôle plateforme. Les exports tenant requièrent Pro. Les exports plateforme ne contiennent ni identifiants de tickets ni contenu privé. Les listes récentes d’organisation exposent seulement identifiant technique du ticket, statut, urgence et création. Les exports sont limités à 3 000 lignes et 2 Mio. Le CSV est UTF-8 avec BOM et neutralise les préfixes de formule. Le PDF pagine les tableaux, répète les en-têtes et numérote les pages.

Le reçu est réservé à l’Owner opérationnel pour un paiement académique simulé réussi du tenant. Il inclut le nom de l’organisation, la référence, la date de confirmation ou la date enregistrée de transaction si nécessaire, le plan, le montant, la devise et le statut. Le montant provient de la transaction. Le plan provient de l’historique lié au paiement. En l’absence d’historique, il est affiché comme indisponible. Le nom d’organisation reflète le nom courant, car aucun instantané du nom n’est conservé avec le paiement. Aucun reçu bancaire ou comptable réel n’est produit.

Voir [les contrats API](api-contracts.md#contrats-livrés-en-a4).

## Déploiement local

ReportLab 5.1.3 figure déjà dans `requirements-ai.txt`. Vérifier sa présence dans l’environnement de **l’API**, même si le worker l’utilise déjà. Si nécessaire, installer la version épinglée dans cet environnement, puis relancer l’API avec son mode habituel. Aucune migration, modification de configuration ou reconstruction des conteneurs principaux n’est requise par le code A4.

```powershell
.venv/Scripts/python.exe -c "import reportlab; print(reportlab.Version)"
# Si nécessaire, dans l’environnement Python de l’API
.venv/Scripts/python.exe -m pip install reportlab==5.1.3
.venv/Scripts/python.exe -B -m pytest -q tests/test_statistics_a4.py tests/test_public_portal.py tests/test_ticket_workflow.py --tb=short
git diff --check
```

## Limites de validation

Les mesures reflètent les données disponibles dans A3, y compris les lacunes historiques. Les agrégats évoluent avec les opérations concurrentes, et deux requêtes successives JSON et export peuvent refléter des instantanés différents. Les mesures de performance sur données représentatives restent à effectuer sur une base dédiée. Les tests globaux et les intégrations Redis, SMTP et Ollama relèvent de la phase 13.


## Revue PostgreSQL et validation finale

Les bornes UTC sont appliquées directement aux colonnes horodatées. PostgreSQL groupe par date après conversion explicite en UTC, indépendamment du fuseau de session. SQLite utilise les timestamps UTC du projet. PostgreSQL extrait les secondes des intervalles par `EXTRACT(EPOCH)`. SQLite utilise les jours juliens. Les événements de réouverture et les publications sont ordonnés par fonction fenêtre au sein de chaque ticket. Les dates manquantes sont exclues des durées. Les catégories et langues placent explicitement les valeurs nulles en dernier à égalité de volume. Les compteurs utilisent des agrégats SQL, avec zéro pour les groupes vides. Les montants restent en `Decimal` jusqu’à la sérialisation.

Le [test PostgreSQL dédié](../../tests/test_statistics_a4_postgresql.py) vérifie les bornes UTC avec une session en fuseau non UTC, les réouvertures, les archives, deux organisations, la lecture JSON des événements et les montants décimaux. La fixture vérifie le nom de base dans l’URL puis dans `SELECT current_database()` avant toute écriture. La session s’ouvre dans un savepoint afin qu’un échec de `flush()` laisse la transaction externe intacte. Le nettoyage annule cette transaction si elle est encore active. La référence du paiement de test est générée avec `str(uuid4())`, comme dans le service métier. Elle est unique et tient dans `VARCHAR(36)`. L’ancienne référence concaténait le préfixe `receipt-` et 32 caractères hexadécimaux, soit 40 caractères.

```powershell
$env:A4_TEST_DATABASE_URL = Read-Host -MaskInput 'URL SQLAlchemy PostgreSQL de helpdesk_ia_test'
.venv/Scripts/python.exe -B -m pytest -q tests/test_statistics_a4_postgresql.py::test_postgresql_utc_archives_reopening_tenant_and_decimal --tb=short
```

Le bilan définitif est de **25 tests ciblés réussis**. Les 24 tests SQLite ont réussi en 57,39 s (six scénarios A4 et dix-huit régressions A2/A3). Le test PostgreSQL a réussi sur `helpdesk_ia_test`, port `55432`, à la révision Alembic `b6c9e203f471` (`1 passed in 2.54s`, sans avertissement). La suite couvre notamment l’invariance des volumes historiques et du quota après archivage, les compteurs IA séparés, la neutralisation CSV après espaces Unicode et caractères de contrôle, les reçus sans plan historique et les permissions Free/Pro, inter-tenant et plateforme.

Le PDF normalise les accents en NFC, échappe les textes et représente par `?` les caractères hors WinAnsi. Les accents et les signes `<`, `>` et `&` ont été contrôlés sur le reçu et le rapport rendus avec Poppler. Les quatre pages du rapport et la page du reçu ont été inspectées. Poppler a signalé des polices de substitution absentes. Aucune police externe n’a été ajoutée. L’export CSV conserve le texte Unicode.

`git diff --check` passe. Aucune migration, reconstruction Docker, modification de `.env`, opération de commit ou push n’a été réalisée pendant la finalisation du rapport. Les mesures de performance sur données représentatives, la couverture Unicode PDF étendue au-delà de WinAnsi et la suite globale de la phase 13 restent hors de cette validation ciblée.
