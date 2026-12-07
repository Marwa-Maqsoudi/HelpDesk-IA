# B6.22-A — Dashboard, Tickets et gestion d’équipe

## Changements

- Dashboard. Quatre indicateurs avec icônes et couleurs distinctes. Les graphiques Pro affichent tendances, statuts et décisions humaines sur une rangée à largeur desktop. La répartition prioritaire est réservée aux statistiques détaillées. Le tableau des tickets récents utilise au plus sept lignes et conserve les références `TK-000001`. La charge compare le nombre de tickets actifs au maximum observé parmi les agents affichés.
- Tickets. Recherche et filtres regroupés, sélecteurs de catégorie et de langue, profils réels pour le filtrage et l’affectation. Les onglets, les trois modes d’affichage, la pagination et les mises à jour versionnées restent en place.
- Équipe. Indicateurs par rôle, tableau avec noms et emails autorisés, recherche limitée au tenant, états d’adhésion et menu d’actions. Le formulaire ajoute un compte par email exact. Les invitations restent réservées au propriétaire et affichent des états et dates traduits. Le lien du Dashboard ouvre l’onglet Charge des agents.
- Identité visuelle. Le shell B6.21, la navigation Agent et les thèmes B1 continuent de s’appliquer. Les teintes des indicateurs et des badges se déclinent selon le thème.

## Contrats API

| Contrat | Comportement |
| --- | --- |
| `GET /organizations/{organization_id}/members/profiles` | Owner ou Admin opérationnel. Charge les adhésions et les profils du tenant via une jointure groupée. Retourne uniquement les données d’adhésion, le nom, l’email, l’état actif du compte et l’éligibilité calculée à la réactivation. Cache HTTP privé désactivé. |
| `POST /organizations/{organization_id}/members/by-email` | Ajout par adresse exacte, comparée sans distinction de casse. L’Admin peut ajouter un Agent. Le service historique applique les verrous, les contrôles de rôle et de quota, la déduplication, l’audit et la transaction. Les refus dépendant du compte visé retournent un 400 générique. Une création autorisée réussie révèle l’existence du compte par la nouvelle adhésion. |
| `GET /tickets/filter-categories?organization_id=…` | Owner ou Admin opérationnel. Renvoie les catégories enregistrées dans les tickets non archivés du tenant, indépendamment de la pagination. Le frontend fusionne ces valeurs avec les onze catégories Bitext documentées dans `evaluation/bitext-metrics.json`. |
| `GET /organizations/{organization_id}/statistics` | La projection des tickets récents ajoute `subject`, `assigned_to` et `updated_at`. Le Dashboard envoie `limit=7` et peut afficher le tableau sans appels individuels de détail. |

Les routes historiques d’adhésion restent disponibles. Les profils enrichis ne sont accessibles ni aux Agents ni aux personnes hors du tenant. Une adhésion inactive, un compte inactif et une suspension de quota restent des états distincts. Les permissions, quotas et états sont revérifiés côté serveur lors des mutations. Aucun changement de schéma Alembic.

## Fichiers

- Backend. `app/controllers/{organization_member,ticket}_controller.py`, `app/services/{organization_member,statistics}_service.py`, `app/schemas/{organization_member,statistics}.py`.
- Frontend. `frontend/src/features/organization/{Analytics,DashboardCharts,Metric,Team,Tickets}.tsx`, `api.ts`, `workspace.css`, le composant `frontend/src/components/common/ProfileIdentity.tsx` et les dictionnaires `organization.json` FR/EN.
- Tests. `tests/test_organization_member_controller.py`. Deux scénarios ajoutés couvrent les permissions du contrat de profils, les champs retournés, la portée du tenant, les quotas et l’ajout exact sans exposer les causes de refus liées au compte cible.

## Procédure de validation

Le dossier ignoré `frontend/node_modules/.cache/b622/` accueille les captures et le scénario local. La recette PostgreSQL est limitée au projet `helpdesk-ia-b6-3eedcd1cdffc`, à la base `helpdesk_ia_test` et au port local 55432. Elle contrôle également `current_database()`, le compte de test et la révision `e6a1c72d904b` avant les écritures. Les données de test utilisent des comptes fictifs, des identifiants aléatoires et des organisations isolées.

| Contrôle | Résultat |
| --- | --- |
| PostgreSQL isolé | Garde URL, nom effectif, utilisateur de test et révision validés. Recette additionnelle sur les contrats, les autorisations, les données récentes, les catégories et les filtres réussie. |
| Régressions PostgreSQL | 32 tests réussis en 5,68 s, dont statistiques A4, concurrence d’adhésion et service d’adhésion. |
| Tests de contrôleur | 19 tests réussis en 6,53 s, dont les nouveaux cas d’autorisation, d’isolation, de repli générique et d’éligibilité à la réactivation. Les tests d’intégration du contrôleur utilisent des fixtures SQLite en mémoire. |
| Lint, build et dépendances | `npm run lint`, `npm run build` et `npm ls --all` réussis. Vite signale encore l’entrée de 535,90 kB et HeroScene de 924,54 kB avant gzip. |
| Parité FR/EN | 198 clés Organisation et 239 clés Agent, avec les mêmes paramètres d’interpolation. |
| Git | `git diff --check` réussi. Git signale les conversions de fins de ligne LF vers CRLF pour certains fichiers déjà présents dans le diff. |

La première tentative de lancement du lot de services utilisait la fixture PostgreSQL globale. Elle a été interrompue. L’accès TCP par défaut au port principal est bloqué par le sandbox. Les résultats PostgreSQL retenus proviennent uniquement de la recette avec garde explicite sur la base isolée.

### Chrome avec l’API réelle et PostgreSQL isolé

Six parcours réussis avant l’arrêt des services isolés. Owner Pro en sombre anglais, en clair français et en mode Système, Admin Pro en sombre, Owner Free en clair et Agent authentifié avec refus de l’espace Owner/Admin. Une première tentative avait contrôlé la route Agent après un rechargement complet et testait ainsi la redirection de session. La relance a déclenché la navigation dans la session active et a confirmé le 403.

- À 1366 px avec sidebar ouverte, les trois graphiques Pro partagent la même rangée. Le Dashboard a affiché sept tickets avec leur vrai profil assigné et aucun bloc Priority.
- Survol vérifié pour la courbe d’activité et le donut avec pourcentage. Les trois barres de décisions ont été affichées à partir de décisions humaines persistées dans les fixtures.
- Lien « Voir tous les tickets », filtres catégorie et langue combinés, réinitialisation, tableau de dix lignes, cartes et Kanban vérifiés. L’API a également vérifié le filtre combiné par Agent.
- Vue Équipe, permissions de l’onglet Invitations, accès à la charge depuis le Dashboard et identité des membres vérifiés. Le mode Système a suivi un changement de préférence système en cours de session.
- Dashboard, Tickets et Équipe sans débordement global à 390 px. Équipe également vérifiée à 320 et 768 px.

Captures de référence dans `frontend/node_modules/.cache/b622/` sous les noms `owner-dark-dashboard.png`, `owner-dark-tickets.png`, `owner-dark-team.png`, leurs variantes `owner-light-*` et les variantes mobiles. Les captures des infobulles sont dans `owner-dark-chart-detail.png` et `owner-dark-status-tooltip.png`.

Les gestes tactiles et l’ensemble des mutations du menu Équipe et des invitations n’ont pas été rejoués dans Chrome. Les profils, ajouts, quotas et refus ont été vérifiés par les tests de contrat et de service. Le scénario garde les données fictives dans le volume de test. PostgreSQL et Redis de test ont été arrêtés à la fin. La pile principale et ses volumes sont hors du périmètre des validations et aucun déploiement n’a été effectué.

### Retouche typographique finale

- Le tableau des tickets récents utilise 13 px pour les références, sujets et noms, et 12 px pour les en-têtes, dates et badges. Les cellules ont un espacement vertical réduit et restent alignées. Les sujets et noms longs passent à la ligne, tandis que les badges restent sur une ligne et que le défilement des colonnes est localisé au tableau.
- Les règles de police, de graisse et de hauteur de ligne sont communes au français et à l’anglais. Les libellés français et les formats de date localisés peuvent occuper davantage de place. Les champs de filtre ont été ajustés dans les écrans Organisation pour absorber ces écarts. Les styles partagés et l’espace Agent sont conservés.
- Les changements concernent `frontend/src/features/organization/Analytics.tsx` et `frontend/src/features/organization/workspace.css`. La retouche ne nécessite aucun changement de contrat.
- Validation Chrome sur fixtures locales pour les trois écrans dans les quatre combinaisons FR/EN et Light/Dark. Taille, famille, graisse et interligne calculés identiques entre les langues pour les éléments comparés. Contrôle sans débordement horizontal global à 768, 390 et 320 px, et captures à 1366 px avec des sujets et noms longs. Les 12 captures sont dans `frontend/node_modules/.cache/b622-polish/`.
- `npm run lint`, `npm run build` et `git diff --check` réussis. L’avertissement Vite sur les gros modules reste présent.
