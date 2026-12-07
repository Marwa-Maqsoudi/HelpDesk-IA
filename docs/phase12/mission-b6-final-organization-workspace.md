# B6.23 — Validation finale de l’espace Organisation

## Périmètre

B6 regroupe neuf écrans Owner/Admin sous `/organization`. Dashboard, Tickets, Team management, Knowledge base, AI activity, Analytics & reports, Organization, Notifications et Settings utilisent le shell rétractable et les préférences FR/EN et Light/Dark/System. Le périmètre du portail, les permissions d’adhésion et les quotas proviennent des contrats existants.

B6.23 affine le pipeline IA illustratif et le tableau des traitements. Les quatre étapes numérotées sont reliées par des connecteurs. Les badges, étapes et dates restent groupés à l’écran et les sujets longs restent accessibles via leur lien. Les initiales de l’avatar sont dérivées des caractères alphanumériques du nom. L’état d’exécution, la dernière étape et le résultat continuent d’être affichés séparément. La validation humaine demeure exigée avant publication.

## Pagination

| Écran ou liste | Stratégie |
| --- | --- |
| Dashboard | Sept tickets récents maximum. Le lien ouvre Tickets. Les agrégats de charge utilisent la stratégie locale décrite ci-dessous. |
| Tickets, vues liste, cartes et Kanban | Offset serveur et ligne témoin. Filtres transmis à chaque page. L’historique d’un ticket utilise un curseur. |
| Team management | Pagination locale des adhésions reçues en entier et des invitations retournées par le contrat, avec plage et total de la collection. L’écran revient à une page valide si la collection se réduit. |
| Knowledge base | Offset serveur, filtre par statut, dix lignes et une ligne témoin. La suppression de la dernière ligne d’une page ramène à la précédente. |
| AI activity | Offset serveur via GET /tickets/. Les dix lignes visibles déclenchent les lectures de traitement. La ligne témoin sert uniquement à activer Suivant. Aucun total approximatif. |
| Analytics | Pagination locale des agrégats et de la charge retournés par l’API. Le changement de période remet les listes à la première page. Le contrat plafonne les données de charge. Le total affiché concerne les lignes reçues. |
| Notifications | Curseurs, dix événements, remise à la première page au changement d’audience ou de filtre et au marquage en vue non lue. |
| Organization et Settings | Formulaires et données de synthèse. Aucun tableau paginable. |

Le composant partagé affiche les numéros et une plage quand la collection est connue. Les écrans à curseur ou offset sans total conservent les contrôles séquentiels. Le tri des tickets actifs et archivés ajoute l’identifiant décroissant comme critère secondaire, pour stabiliser les pages à dates égales. Les routes, paramètres et réponses restent compatibles. Une pagination offset peut se décaler quand des éléments sont ajoutés ou supprimés entre deux lectures.

## Fichiers

- Backend. `app/repositories/ticket_repository.py`.
- Frontend Organisation. `AIActivity.tsx`, `Analytics.tsx`, `Knowledge.tsx`, `Team.tsx` et `workspace.css`.
- Composants partagés. `ProfileIdentity.tsx` et `features/agent/shared.tsx`, avec les libellés FR/EN correspondants.
- Ce rapport.

## Recette isolée

Projet Docker `helpdesk-ia-suite-35e5c99405c0`. Cible confirmée avant toute écriture dans PostgreSQL `helpdesk_ia_test` sur le port 55432, avec schéma neuf, Redis et Mailpit isolés. Les 17 migrations atteignent `e6a1c72d904b` et le contrôle confirme pgvector 0.8.7.

Suite backend globale réussie avec **416 passed en 97,23 s**, code 0, aucun échec, aucune erreur, aucun ignoré et aucun désélectionné. Les rapports XML et texte sont conservés dans le dossier Git ignoré `frontend/node_modules/.cache/b623/helpdesk-ia-suite-35e5c99405c0/`.

- Recette API réelle. Profils réservés au tenant et aux rôles autorisés, accès anonyme refusé, refus Agent et inter-organisation, ajout par e-mail exact, droits de publication conservés, et trois pages de tickets sur un jeu stable de 24 lignes, sans doublon ni omission.
- Exports CSV et PDF récupérés par Owner et Admin Pro, avec type de contenu et période CSV vérifiés. Owner et Admin Free refusés.
- PDF et Markdown importés puis indexés avec le worker RQ et MiniLM sur pgvector. Réindexation des deux documents, recherche, refus du fichier invalide, isolation et désactivation vérifiés. Le chargement de MiniLM émet un avertissement de dépréciation de la méthode de lecture de dimension.
- Modification d’organisation, import et récupération du logo PNG, résolution du portail public, invitations, rejet des doublons, modification du rôle et désactivation vérifiés. Le transfert a été validé sur un tenant distinct, avec confirmation des droits du nouveau propriétaire et retrait des droits Owner de l’ancien.
- Les états du pipeline sont lus sur de vraies lignes PostgreSQL. Certaines lignes de référence ont été préparées pour la recette. Aucune mesure de qualité de génération ni recette d’Ollama réel n’est déduite de ces résultats.

## Contrôles statiques

`npm run lint`, `npm run build`, `npm ls --all` et `git diff --check` réussis. Parité FR/EN des clés et interpolations pour Organisation (215) et Agent (240). Vite conserve l’avertissement sur les modules de plus de 500 kB (entrée 537,43 kB, scène 3D 924,54 kB). Les avis Git LF/CRLF concernent des modifications de frontend déjà présentes.

## Chrome et sécurité

Les neuf écrans ont été parcourus contre FastAPI et PostgreSQL isolés pour Owner Pro (EN sombre), Admin Pro (FR clair), Owner Free (FR système) et Admin Free (EN sombre). Le parcours Agent depuis une session active reçoit le refus attendu, et l’accès sans session est redirigé vers la connexion. Les largeurs vérifiées sont 320, 390, 768, 1024, 1366 et 1920 px. Le tiroir mobile se ferme avec Échap. La préférence de sidebar et le thème restent présents après rechargement.

La recette Owner confirme les filtres combinés, leur réinitialisation et les trois vues Tickets. L’activité IA a présenté trois pages de 10, 10 et 4 tickets, avec 24 références distinctes et les noms des agents autorisés. Le navigateur a aussi décodé le QR, lu le lien copié et vérifié le téléchargement SVG. Le test du quota documentaire Free et la présence des bornes choisies dans le texte PDF ont réussi à la reprise. Les premiers échecs Chrome provenaient du harnais (fonction de recherche manquante et focus du presse-papiers). Les vérifications suivantes ont réussi.

Captures principales, sous `frontend/node_modules/.cache/b623/` :

- `owner-dark-dashboard.png`, `owner-dark-tickets.png`, `owner-dark-team.png`
- `owner-dark-knowledge.png`, `owner-dark-ai-activity-first.png`, `owner-dark-ai-collapsed.png`
- `owner-dark-analytics.png`, `owner-dark-profile.png`, `owner-dark-notifications.png`, `owner-dark-settings.png`
- Variantes mobiles Owner et variantes Admin et Free dans le même dossier.

Les tests de mutation ont visé exclusivement la base de test. Aucun changement de la base principale ou de ses secrets, aucun volume supprimé, aucun commit ni push. Git contient les modifications B6 préexistantes et les changements B6.23 dans le working tree. Aucun changement indexé.

### Limites de clôture

Les contrats de profils et d’invitations retournent la collection complète sans offset ni curseur. Les commandes paginent cette réponse exacte côté fenêtre, mais la taille des historiques inactifs peut croître au-delà des quotas opérationnels. Une pagination serveur de ces historiques demanderait d’étendre leurs contrats, ainsi que les usages partagés qui résolvent les noms. Les pages offset des tickets ne constituent pas un instantané en cas de modifications concurrentes.

La recette IA confirme la lecture des états et résultats persistés, y compris une ligne de traitement terminée. Une génération Ollama réelle de bout en bout n’a pas été déclenchée dans cette campagne.

### Derniers contrôles

- Retry documentaire réel. Un Markdown valide a été placé en état Failed dans le jeu isolé, puis relancé par un Admin. Le worker RQ et MiniLM l’ont ramené à Ready.
- États frontend. Le chargement et les données vides ont été observés pendant les parcours réels. Une panne HTTP 503 contrôlée côté fixture Chrome a confirmé l’affichage de l’erreur et la récupération via le bouton Réessayer. Cette panne constitue la portion simulée de la recette.
- Les conteneurs PostgreSQL, Redis et Mailpit créés pour la campagne ont été arrêtés avec conservation des volumes.
