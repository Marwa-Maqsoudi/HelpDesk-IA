# B6.22-B — Finitions de l’espace Owner et Admin

## Interfaces

| Interface | Retouche |
| --- | --- |
| Base de connaissances | KPI sémantiques, quota et pourcentage, import par dépôt ou sélection, progression du transfert, grille import/recherche et tableau compact avec statuts colorés. Les actions distinguent relance après échec et réindexation d’un document prêt. |
| Activité IA | Étapes fléchées, KPI sémantiques, dix tickets récents, noms issus de la projection de membres et colonnes distinctes pour l’état, l’étape et le résultat. |
| Statistiques et rapports | KPI communs, durée et échantillon explicites, graphiques avec thèmes existants et répartitions avec pourcentages calculés sur le total des lignes. Les graphiques Pro et les exports suivent les autorisations déjà en place. |
| Organisation | Identité, formulaire général, deux cartes de marque et de portail, quotas et propriété. Le QR encode toujours l’URL réelle. Les noms du propriétaire et des candidats proviennent de la projection autorisée. |
| Paramètres | Navigation horizontale sur toute la largeur pour Owner/Admin. Le composant Agent garde sa disposition et ses mécanismes existants. |

Les compteurs documentaires proviennent des statistiques de l’organisation. Le total couvre les documents actifs, les compteurs par statut couvrent les documents opérationnels. Le catalogue paginé ne propose pas de filtre serveur par nom. La recherche sémantique conserve son propre contrat.

Le pipeline conserve la dernière étape enregistrée quand le traitement se termine. Un traitement peut donc présenter l’état terminé, l’étape de génération et le résultat généré en même temps. L’interface affiche ces trois informations séparément. La publication reste soumise à la validation humaine prévue par le backend.

## Fichiers

- `frontend/src/features/organization/` contient les modifications dans `Account.tsx`, `AIActivity.tsx`, `Analytics.tsx`, `DashboardCharts.tsx`, `FilePicker.tsx`, `Knowledge.tsx`, `Metric.tsx`, `Organization.tsx`, `api.ts` et `workspace.css`.
- `frontend/src/features/agent/WorkspacePages.tsx` ajoute une option de présentation des paramètres, activée uniquement par l’espace organisation.
- Dictionnaires `organization.json` FR et EN, et ce rapport.

Les contrats, dépendances, migrations et données principales restent inchangés.

## Validation ciblée

- `npm run lint`, `npm run build`, `npm ls --all` et `git diff --check` réussis. Vite conserve son avertissement sur les modules d’entrée et de scène 3D dépassant 500 kB. Git signale les conversions LF/CRLF de fichiers déjà présents dans le diff.
- Parité FR/EN vérifiée avec les mêmes paramètres d’interpolation sur 215 clés Organisation et 239 clés Agent.
- Chrome avec API locale simulée. Owner Pro en anglais sombre et français clair, Admin Pro en mode Système et Owner Free en français sombre. Les cinq écrans ont été contrôlés à 1366 px, avec vérification de débordement à 768, 390 et 320 px. Les cartes côte à côte ont la même hauteur dans la recette desktop.
- Les scénarios vérifient le retrait d’un fichier sélectionné, l’envoi multipart d’un Markdown, la réindexation, les appels CSV/PDF, le contrôle Free, la présence du QR et la différence de permissions Owner/Admin. Les onglets ont été vérifiés au clavier. La langue, le mode Système et la sidebar réduite persistent après rechargement et reconnexion simulée.
- Les captures sont dans `frontend/node_modules/.cache/b622-b/`. Elles affichent des données fictives et sont ignorées par Git.

La campagne a validé la présentation et les appels du frontend. Le contenu des exports produits par FastAPI, l’indexation réelle des documents, la mutation du logo et le transfert de propriété restent à rejouer sur un environnement isolé si une recette bout en bout de ces changements est requise.

La relance en anglais sombre a aussi confirmé l’infobulle du donut avec son pourcentage et la transmission du filtre documentaire Ready. Le contrôle Agent a confirmé que ses paramètres restent en navigation verticale sur desktop.
