# B6.21 — Harmonisation des espaces Owner, Admin et Agent

B6.21 conserve les routes B5/B6, les logos officiels, les contrôles d’accès et le fond inspiré de la Landing Page. La barre latérale et l’en-tête mutualisés utilisent les tokens de thème, les primitives Radix et les sélecteurs B1. La clé `helpdesk-ia.workspace.sidebar-collapsed` mémorise un booléen. Le tiroir mobile confine le focus, se ferme à la navigation et rend le focus au bouton à la fermeture par Échap.

## Écrans et décisions

| Écran | Réalisation | État du périmètre demandé |
| --- | --- | --- |
| Navigation | Barre rétractable, infobulles, menu de compte, avatar, compteur et tiroir accessible partagés avec Agent | Implémenté |
| Dashboard | Tableau des tickets récents, légende et axes des graphiques, distribution de statuts et jauges | Partiel. Plusieurs demandes de composition avancée restent ouvertes. |
| Tickets | Barre de vues regroupée, repères de couleur et compteurs de colonnes Kanban calculés sur la page | Partiel. Les filtres et paramètres serveur existants restent disponibles. |
| Équipe | Indicateurs par rôle, filtre d’état, tableau et dialogue d’ajout avec erreur serveur affichée | Partiel. Invitations et actions de rôle réutilisent les parcours de B6. |
| Base de connaissances | Indicateurs documentaires, jauge de quota, tableau des documents et actions existantes | Partiel. Le champ de fichier existant est conservé. |
| Activité IA | Icônes de workflow, KPI, tableau avec les états reçus du serveur | Partiel. La source reste limitée aux tickets récents. |
| Rapports | Quatre onglets, export dans l’en-tête, graphique de tendance et durée moyenne avec état indisponible | Partiel. Les répartitions secondaires utilisent des barres avec valeurs lisibles. |
| Organisation | Profil et portail en grille, quota intégré à la carte du plan, propriétaire sans profil inventé | Partiel. Le QR et les formulaires Owner existants restent en place. |
| Notifications | Réutilisation de l’écran B5.19, du compteur et des règles de visibilité | Écran conservé |
| Paramètres | Réutilisation de B5.19, accès direct au profil depuis le menu de compte | Écran conservé |

## Permissions et contrats

Les gardes de route vérifient toujours l’adhésion et le rôle. L’espace Owner/Admin vérifie aussi l’organisation active et la suspension projetée par l’abonnement. Les exports suivent le plan retourné par les statistiques. Les volumes historiques et les compteurs opérationnels proviennent des champs distincts de la réponse. Les appels de mutation et les versions attendues des tickets conservent leurs contrats B6.

`GET /organizations/{id}/members/` fournit les identifiants et attributs d’adhésion, sans nom ni email. `GET /users/{id}` est limité au compte lui-même ou à la plateforme. Les vues utilisent le nom réel connu pour le compte connecté et un libellé d’identification explicite pour les autres comptes. Une future projection tenant des profils dans la liste d’adhésions, avec champs d’exposition autorisés, permettrait d’enrichir les tableaux avec une lecture groupée. Aucun appel plateforme n’a été ajouté.

## Fichiers de la mission

- `frontend/src/components/common/WorkspaceShell.tsx`, `ProfileIdentity.tsx` et `workspace-shell.css`
- `frontend/src/features/agent/AgentLayout.tsx`, `PersonalCharts.tsx` et `WorkspacePages.tsx`
- `frontend/src/features/organization/Layout.tsx`, `Analytics.tsx`, `Tickets.tsx`, `Team.tsx`, `Knowledge.tsx`, `AIActivity.tsx`, `Organization.tsx` et `workspace.css`
- `frontend/src/locales/{en,fr}/organization.json`
- Ce rapport

Les modifications B6 déjà présentes, y compris l’ajout de la dépendance QR, font partie du même working tree mais précèdent B6.21.

## Recette locale

Les captures Chrome simulées sont dans `frontend/node_modules/.cache/b621/`. Le rapport B6 initial décrit la recette PostgreSQL et API réelle antérieure. Les simulations B6.21 utilisent une API de fixture locale en mémoire. La base principale et les services de test n’ont pas été sollicités pour des écritures.

Sur le site local, les destinations sont `/organization/dashboard`, `/organization/tickets`, `/organization/team`, `/organization/knowledge`, `/organization/ai-activity`, `/organization/analytics`, `/organization/profile`, `/organization/notifications` et `/organization/settings`. L’espace Agent reste sous `/agent`.

## Contrôles techniques et visuels

| Contrôle | Résultat |
| --- | --- |
| `npm run lint` | Code de sortie 0 |
| `npm run build` | Code de sortie 0. Vite signale les modules de 533,29 kB pour l’entrée et de 924,54 kB pour HeroScene. Le module de graphiques atteint 457,83 kB. Valeurs avant gzip. |
| `npm ls --all` | Code de sortie 0 |
| Parité FR/EN | 158 clés Organisation et 239 clés Agent, paramètres d’interpolation identiques |
| `git diff --check` | Code de sortie 0. Avis Git LF/CRLF sur plusieurs modifications B6 déjà présentes. |
| Chrome, Owner Pro | Neuf routes en anglais sombre et en français clair, avec captures desktop et mobile. |
| Chrome, Owner Free | Neuf routes en clair. Les exports CSV sont absents dans la simulation Free. |
| Chrome, Admin Pro | Neuf routes en anglais sombre. Relance seule réussie après un timeout du navigateur pendant une exécution parallèle. |
| Chrome, Agent | Six routes, puis refus de l’accès à une route Owner/Admin. |
| Responsive | Dashboard vérifié à 320, 390, 768, 1024, 1366 et 1920 px. Parcours réussis sans débordement global à 390 px sur leurs routes. |
| Clavier et tiroir | Menu compte ouvert au clavier, tiroir ancré au bord gauche, fermeture par Échap et retour du focus. Le décalage observé dans la première capture a été corrigé. |

Les parcours Owner simulent aussi les vues tableau, cartes et Kanban, l’ouverture du dialogue d’ajout, les onglets de rapports et la présence du QR. Les captures montrent des données fictives. Les opérations d’invitation, d’écriture documentaire, de réindexation et de téléchargement n’ont pas fait l’objet d’une nouvelle recette bout en bout sur PostgreSQL dans B6.21. Les interfaces ont été vérifiées sur des configurations de langue et de thème distinctes. Le suivi du thème système et la persistance après rechargement n’ont pas été rejoués dans cette campagne.
