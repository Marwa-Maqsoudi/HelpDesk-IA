# B7 — Espace Super Admin et pagination

## Architecture et audit initial

Les services A4 à A6 fournissaient déjà les statistiques et exports de plateforme, les abonnements, les adhésions, les événements d’audit, les instantanés de monitoring et les notifications. Les approbations, refus, désactivations et réactivations restent gérés par les services métier existants. Les annuaires administratifs, l’historique des transactions et la liste des incidents justifiaient des lectures supplémentaires.

Le workspace réutilise le shell B1/B6, le routage protégé de B3, les composants de formulaire, les sélecteurs de langue et de thème, les composants Recharts et le composant Pager de B6.24. Le frontend charge les pages à la demande et isole les requêtes privées par compte de plateforme. FastAPI contrôle le rôle côté serveur.

## Écrans

| Écran | Données et actions |
| --- | --- |
| Dashboard | Indicateurs agrégés de plateforme et aperçus courts |
| Requests | Liste filtrée, consultation, approbation et refus motivé |
| Organizations | Annuaire incluant les organisations inactives, détail, désactivation et réactivation motivée |
| Users | Annuaire, statut du compte, détail, adhésions et actions administratives |
| Subscriptions | Abonnement, offre effective, limites et détail par organisation |
| Transactions | Historique des transactions simulées et détail |
| Analytics & Reports | Séries agrégées et exports CSV/PDF existants |
| System Health | Instantanés, état de fraîcheur, composants et incidents |
| Audit Logs | Événements filtrables, pagination par curseur et détail administratif |
| Notifications | Notifications de plateforme, compteur et marquage |
| Settings | Profil, sécurité et préférences existantes, sans contexte d’organisation |

## API et sécurité

Nouvelles lectures authentifiées, toutes réservées au Platform Admin.

| Route | Contrat |
| --- | --- |
| GET /admin/requests | Demandes, filtres, limit et skip |
| GET /admin/organizations | Organisations actives et inactives, recherche, filtres, limit et skip |
| GET /admin/organizations/{id} | Organisation, offre effective et effectif actif |
| GET /admin/users | Utilisateurs, recherche, filtres, limit et skip |
| GET /admin/users/{id} | Détail de compte administratif |
| GET /admin/transactions | Paiements simulés, filtres, limit et skip |
| GET /admin/monitoring/incidents | Incidents, filtre d’état, limit et skip |

Les schémas excluent les mots de passe et leurs empreintes, les tokens et le contenu privé des tickets et documents. Les routes existantes des tenants conservent leurs protections. Le journal d’audit et les mutations administratives réutilisent A6. Le GET du monitoring affiche l’état persisté. Aucune migration B7.

## Pagination

Les tableaux et listes B7 affichent jusqu’à dix entrées. Le composant partagé indique les déplacements possibles et l’index de page. La pagination serveur utilise skip/limit pour les nouvelles lectures et les curseurs pour les endpoints qui les exposent. Les filtres réinitialisent la navigation. Aucun total n’est déduit de la taille d’une page. Les vues agrégées paginent localement les collections complètes si nécessaire. Les Dashboard existants conservent leurs aperçus et le Dashboard plateforme garde un aperçu limité à sept demandes récentes.

## Validation automatisée

- Suite globale sur PostgreSQL isolé, Redis et Mailpit. Les 17 migrations ont abouti sur une base neuve à e6a1c72d904b. pgvector 0.8.7.
- 417 tests réussis en 80,33 s. Code de sortie 0. Aucun échec, erreur, test ignoré ou désélectionné.
- Le test ajouté couvre les protections des annuaires, les pages successives et les champs autorisés.
- Recette PostgreSQL complémentaire réussie pour les refus d’accès, les pages sans chevauchement, l’approbation et le refus, l’abonnement Free initial, les transitions d’organisation, les exports et la lecture d’un instantané de monitoring de test. La première tentative supposait que la troisième page ne contenait que les quatre dernières lignes de la fixture. La reprise vérifie les tailles et l’absence de doublons en tenant compte des données laissées par la suite.
- Lint, build et inventaire npm réussis. L’avertissement Vite de taille reste visible. Les principaux modules au-dessus du seuil sont index (545,40 kB) et HeroScene (924,54 kB). Le module des pages B7 est chargé à la demande (22,40 kB).
- Namespace plateforme FR et EN. Les 134 clés et paramètres d’interpolation ont été comparés.

## Limites

Les statistiques restent bornées aux agrégats fournis par le backend. La chronologie des transactions compte les opérations simulées. Les reçus demeurent disponibles dans les parcours Owner autorisés. Les notifications couvrent le périmètre plateforme et leur liste demeure simple. L’instantané de monitoring utilisé en recette est une fixture. La présence des artefacts IA, le comportement de l’inférence et la disponibilité réelle des services externes demandent leur propre recette. Les paiements restent simulés.

## Fichiers

- Backend et tests dans app/controllers/admin_controller.py et tests/test_administration_a6.py.
- Workspace dans frontend/src/features/admin, câblage dans frontend/src/routes/router.tsx, adaptations ciblées du shell et des paramètres partagés.
- Traductions dans frontend/src/locales/{en,fr}/platform.json et déclaration dans frontend/src/locales/resources.ts.

## Recette Chrome

Les onze écrans ont été parcourus dans Chrome avec une authentification réelle et le backend FastAPI sur la pile PostgreSQL isolée. Les données étaient fictives et persistées. La campagne a réussi en Dark/EN, Light/FR et System/FR. Les contrôles ont vérifié l’absence de débordement horizontal à 320, 390, 768, 1024, 1366 et 1920 px, ainsi que la fermeture du menu mobile avec Échap. Les demandes, organisations, abonnements, transactions et incidents ont été vérifiés sur les pages 1 et 2, avec retour à la page 1. Le Dashboard plateforme a été vérifié sans barre de pagination.

Les 33 captures sont disponibles localement dans frontend/node_modules/.cache/b7 au format platform-{dark,light,system}-{route}.png. Les journaux pytest, API et Chrome sont dans le sous-dossier helpdesk-ia-b7-394b9cd2c18d. L’inventaire npm complet a réussi.

## Inventaire et clôture

Les onze destinations correspondent à /admin/dashboard, /admin/requests, /admin/organizations, /admin/users, /admin/subscriptions, /admin/transactions, /admin/analytics, /admin/system-health, /admin/audit-logs, /admin/notifications et /admin/settings. Les deux annuaires proposent aussi une route de détail avec identifiant.

L’offset serveur couvre les demandes, organisations, utilisateurs, abonnements, transactions et incidents. Les adhésions d’un utilisateur, l’audit et les notifications suivent les curseurs retournés par l’API. La pagination locale s’applique aux collections complètes quand elles dépassent dix éléments. La nouvelle interface s’appuie sur B6.24. La recette Chrome B7 n’a pas rejoué les espaces Agent et Owner/Admin organisationnels, ni la dernière page et la remise à zéro des filtres pour chaque tableau.

Le projet Docker isolé a utilisé helpdesk_ia_test sur 127.0.0.1:55432. La campagne a vérifié la cible et exécuté les migrations uniquement sur cette base. Les services de la campagne ont été arrêtés et leurs volumes conservés. Aucune opération de la campagne n’a ciblé la base principale. Git diff --check est passé avec un avis de conversion LF/CRLF sur le fichier de tests. Aucun commit ni push.

Les parcours administratifs principaux sont disponibles pour la validation utilisateur. La clôture complète reste soumise à cette validation et à la couverture des vérifications restantes, notamment la pagination hors espace plateforme et la recette de monitoring avec des sondes réelles.

## B7.18 — Affinement du workspace Super Admin

| Interface | Ajustements |
| --- | --- |
| Navigation et paramètres | Les paramètres sont accessibles par le menu de profil en bas de la sidebar et dans le menu mobile. Le menu redondant de la barre supérieure a été retiré. Le formulaire existant est conservé. |
| Dashboard | Six indicateurs compacts et une carte financière sur deux rangées, sélection de période UTC, état explicite des séries nulles, donut Free/Pro/abonnement manquant, santé système et aperçus récents sans pagination. |
| Requests | Indicateurs par statut, portée expliquée, demandeur regroupé, logos ou initiales et actions compactes. Les confirmations et motifs restent obligatoires selon l’action. |
| Organizations | Identités avec logo, filtres, badges d’offre et détails. La fiche associe l’abonnement, ses quotas et le propriétaire. Les adhésions présentent les noms et états disponibles. |
| Users | Recherche serveur par nom ou courriel, sélection d’organisation par recherche, rôles d’adhésion distincts du rôle plateforme et fiche avec adhésions paginées. |
| Subscriptions | Recherche par organisation, filtre d’offre effective et d’état de facturation, badges, noms, logos et absence d’expiration explicite. |
| Transactions | Montants réels des opérations simulées dans la période des indicateurs, références courtes dans la liste, détail complet avec copie et statut. |
| Analytics | Périodes prédéfinies de 7, 30, 90 et 365 jours, période personnalisée de 1 à 366 jours, quatre onglets, séries et exports liés à la même période. |
| System Health | KPI, fraîcheur, groupes de services, icônes, filtres d’incident et libellés FR/EN. Le rafraîchissement relit l’instantané. |
| Audit Logs | Actions traduites, filtres par identités et ressources, identités résolues par page, codes secondaires repliables. « Système » est réservé aux événements de type système. |
| Notifications | Cartes regroupées par date, titres traduits, point non lu, liens internes autorisés et synchronisation du compteur après mutation. |

### Contrats et périmètre

Les réponses administratives enrichissent les demandes, paiements, événements d’audit et adhésions avec le nom et le logo public de l’organisation quand elle est identifiable. Les adhésions et l’audit exposent le nom de l’utilisateur associé. L’e-mail du propriétaire est obtenu via la fiche administrative autorisée. L’annuaire des utilisateurs enrichit ses résultats avec les rôles de ses adhésions actives et accepte nom ou courriel dans le même filtre. Les lectures d’identités se font par jointure ou par lot borné à la page.

GET /admin/subscriptions accepte search et status. Il retourne également organization et billing_status. Le champ status existant continue à provenir de la projection d’abonnement. Les actions, droits des tenants, reçus, contrats métier et protections du journal restent en place. Aucun changement de schéma ni nouvelle migration.

Les agrégats des pages Requests et Transactions portent sur les 30 derniers jours calendaires UTC. Les filtres de leurs tableaux sont indépendants et leur portée est indiquée. Sur Dashboard et Analytics, les demandes, tickets et paiements suivent la période sélectionnée. Les quantités d’organisations, d’utilisateurs actifs et d’offres restent des instantanés. L’absence de barres dans une période sans création provenait des valeurs à zéro produites par la série quotidienne. Cet état est présenté explicitement.

Les logos sont servis selon les règles du portail public. Une organisation inactive ou une image indisponible utilise des initiales. La liste des abonnements contient les lignes d’abonnement existantes. Le KPI Missing compte les organisations sans ligne d’abonnement. Les notifications restent dans le périmètre plateforme.

### Fichiers B7.18

- Frontend dans features/admin/Pages.tsx, Layout.tsx et admin.css. Le shell commun gère le profil inférieur, Panel accepte un titre enrichi et les libellés résident dans les deux fichiers platform.json.
- API dans app/controllers/admin_controller.py, app/controllers/subscription_controller.py et app/schemas/administration.py.
- Régression dans tests/test_administration_a6.py, avec recherche combinée, logos, adresses non exposées dans les adhésions et distinction acteur humain/système.

### Validation backend et frontend

- Première campagne isolée sur schéma neuf à e6a1c72d904b. 417 tests réussis et 1 échec en 76,84 s. Le DTO d’abonnement recevait deux valeurs pour status. Le nouveau champ a été renommé billing_status pour préserver le contrat existant.
- Seconde campagne sur un autre projet isolé et une base neuve. 418 tests réussis en 111,72 s, code de sortie 0, sans erreur, test ignoré ni désélectionné. Les 17 migrations existantes ont été appliquées uniquement en recette.
- La recette API avec données persistées a vérifié les refus d’accès anonyme et tenant, les noms et logos, les filtres combinés sur les abonnements, les pages successives, les transitions d’organisation et les exports. La série Organizations created a été vérifiée sur une fenêtre avec créations et une fenêtre à zéro.
- Les sondes PostgreSQL, pgvector, Redis et SMTP ont interrogé les services réels de la pile isolée. L’interface System Health et l’historique ont utilisé un instantané et des incidents de fixture. Les workers RQ, modèles IA et services externes demandent une recette dédiée.
- Lint, build, npm ls --all et check Git réussis. Les 233 clés FR/EN et leurs paramètres d’interpolation concordent. Le dernier build affiche 37,11 kB pour le module Pages, 555,12 kB pour index et 924,54 kB pour HeroScene. L’avertissement Vite est conservé.

La campagne ciblée autonome interrompue ne contribue à aucun total. Le test de régression B7.18 a réussi dans la suite globale. Le working tree comprend les changements B7 préexistants et les retouches B7.18. La base principale, le fichier .env et ses secrets ont été préservés. Aucun commit, push ni suppression de volume.

### Recette Chrome B7.18

Les onze interfaces ont été parcourues en Dark/EN, Light/FR et System/FR avec une session réelle et le backend FastAPI sur PostgreSQL isolé. Les contrôles couvrent 320, 390, 768, 1024, 1366 et 1920 px. Ils incluent la sidebar ouverte et réduite à 1366 px, l’accès aux paramètres par le profil mobile et la fermeture par Échap. Les détails d’organisation et d’utilisateur et les dialogues de transaction et d’audit ont été ouverts. Le graphique des créations et son état vide ont été observés avec deux périodes distinctes, sans simulation de l’API.

La recette a contrôlé le passage de la première à la deuxième page et le retour sur les principales listes. Le parcours utilisateurs a atteint la dernière page et vérifié la remise à zéro. Les premières tentatives Chrome ont rencontré un sélecteur invalide dans le script et une limite de parcours trop courte pour le volume de données accumulées dans la recette. Les trois passages corrigés ont réussi. Les confirmations de demandes ont été vérifiées par l’API. Les erreurs réseau et états de chargement n’ont pas fait l’objet d’une campagne navigateur exhaustive.

Les 57 captures, comprenant des vues mobiles et les états de période vide, se trouvent dans frontend/node_modules/.cache/b718. Les journaux détaillés sont sous helpdesk-ia-b718-8c2d15966816. La parité des traductions a également été contrôlée sur l’ensemble du frontend, avec 12 namespaces et 1 226 clés par langue.

Le workspace est disponible pour la revue visuelle utilisateur. Les limites fonctionnelles documentées restent applicables et la clôture attend cette revue.

Les parcours Chrome Owner et Agent ont également réussi avec 14 tickets valides sur la pile isolée. Les deux listes ont affiché 10 puis 4 lignes et sont revenues à la première page. Le Dashboard Owner a conservé ses sept tickets récents. Les premières tentatives tenant ont révélé des données de fixture à aligner sur les quotas, le canal obligatoire et la validation des adresses. Ces corrections n’ont concerné que le script temporaire de recette. Les services Docker de test ont été arrêtés et leurs volumes conservés.

## B7.19 — Intégrité des données et retouches ciblées

Le schéma OpenAPI lu sur le backend habituel à localhost:8000 exposait encore l’ancien AuditItem, sans objets actor ni organization. Les schémas PlatformRequest, PlatformUserListItem et PlatformSubscription du code local B7.18 étaient absents. Le frontend lisait donc des enrichissements que le processus actif ne servait pas. Le passage au backend à jour rétablit les contrats de rôles, d’abonnements, de paiements et d’audit, sans variation du schéma PostgreSQL.

Un second problème concernait les demandes. Les visiteurs laissent un instantané applicant_name/applicant_email. Les demandes d’un compte existant reposent sur requested_by et peuvent laisser ces deux champs vides, même après approbation. GET /admin/requests fournit désormais un objet applicant résolu par jointure, avec priorité à l’instantané visiteur. La recherche par nom et e-mail couvre aussi les demandes liées à un compte. Les demandes historiques sans source d’identité affichent un libellé FR/EN explicite. Aucun historique n’a été réécrit. Les KPI Requests portent toujours sur les 30 derniers jours calendaires UTC, indépendamment des filtres du tableau.

Users, Transactions et Audit partagent un champ de sélection avec recherche serveur, résultats avec identité, sélection clavier et réinitialisation du filtre. Les rôles d’adhésion sont affichés en badges distincts du rôle plateforme. Les notifications réutilisent les styles de cartes Agent, avec regroupement par date, heure, action compacte et lien contextuel. La pagination par curseur et l’invalidation commune des compteurs restent en place. Le Dashboard reste inchangé.

Fichiers concernés par B7.19. app/controllers/admin_controller.py, tests/test_administration_a6.py, frontend/src/features/admin/{Pages.tsx,api.ts,admin.css}, frontend/src/locales/{en,fr}/platform.json et ce rapport. Les logos gérés restent soumis à la visibilité du portail public. Les organisations inactives et les images indisponibles peuvent donc encore afficher des initiales. Les actions d’audit restent append-only et les lectures enrichies restent réservées au Platform Admin.

Pour valider sur l’environnement habituel, relancer le processus FastAPI qui écoute sur localhost:8000 s’il sert encore l’ancien OpenAPI, puis actualiser le navigateur. Vite en développement applique les changements via HMR. Si le frontend sert un build statique, le reconstruire et servir le nouveau build. Aucun service principal, fichier .env, secret ou donnée principale n’a été modifié pendant cette intervention.

Le contrôle via le proxy de l’interface habituelle, localhost:5173/api/openapi.json, confirme le même décalage. Les quatre routes concernées répondent dans OpenAPI mais les enrichissements B7.18 ne sont pas déclarés. Après relance du backend, contrôler ce schéma via le même proxy.

### Validation B7.19

La campagne globale sur PostgreSQL isolé a réussi avec 419 tests en 152,41 s, code 0. Le test ajouté couvre une demande historique liée à un compte, un instantané visiteur prioritaire, un historique sans identité, la recherche combinée et l’absence d’empreinte de mot de passe dans la réponse. La recette PostgreSQL a confirmé les noms et logos, les rôles multiples, les identités d’audit ainsi que les permissions et les exports.

Chrome a parcouru les onze routes avec l’API réelle en Dark/EN, Light/FR et System/FR. Les scénarios incluent le clavier sur les combobox, les logos dans les résultats, le filtrage et la remise à zéro, les détails et la pagination, ainsi que le marquage d’une notification avec mise à jour des deux compteurs. Les contrôles responsive incluent 1366 et 390 px. Les captures et journaux locaux se trouvent dans frontend/node_modules/.cache/b719.

Lint, build, inventaire npm complet et comparaison des 1 235 clés FR/EN avec leurs paramètres ont réussi. Git diff --check est passé avec l’avis de conversion de fin de ligne déjà signalé. L’avertissement Vite sur les bundles volumineux reste visible. Les changements restent dans le working tree pour la revue visuelle.

Les trois passages Chrome ont également réussi sur le build final, avec recherche d’acteur et filtre combiné d’audit. Le premier passage Dark de cette reprise a recherché l’ancien nom du compte de fixture après son changement de profil. Le script a été corrigé et Dark/EN a réussi au passage suivant. 75 captures sont disponibles. La pile de recette a été arrêtée et ses volumes conservés.
