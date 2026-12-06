# Mission B5 — Espace Agent et Copilote IA

L’Agent dispose d’un espace de travail pour traiter les tickets qui lui sont affectés, consulter les connaissances de son organisation, relire les propositions IA et publier une réponse. Les écrans utilisent l’identité HelpDesk IA, les thèmes de B1 et la session B3. Le backend conserve l’autorité sur les permissions et les transitions.

## Périmètre et architecture

| Étape | Réalisation |
| --- | --- |
| B5.1 | Vérification des contrats Agent, statistiques, pipeline, réponses, connaissances et notifications. |
| B5.2 | Shell responsive avec logo officiel, navigation, profil en bas de la barre latérale, sélecteurs de langue et de thème, et changement d’organisation via B3 lorsqu’il est disponible. |
| B5.3 | Tableau de bord personnel avec quatre indicateurs, activité, répartition, priorités, décisions humaines et tickets récents. |
| B5.4 | Vues tableau, cartes et Kanban à partir du même résultat paginé. |
| B5.5 | Recherche et filtres côté serveur, navigation par page, actualisation et retour à la première page lors d’une recherche. |
| B5.6 | Détail, demande client, démarrage et clôture, historique et gestion des conflits. |
| B5.7 | État et provenance de la classification, scores bruts lorsqu’ils sont disponibles, correction et relance explicites. |
| B5.8 | Recherche de passages et présentation des sources rattachées aux propositions. |
| B5.9 | Demande de génération backend, progression et relance d’un traitement échoué. |
| B5.10 | Réponse manuelle, acceptation, édition, rejet et notes. Éditeur avec aperçu, contenu structuré, limite et protection des brouillons. |
| B5.11 | Validation et publication séparées, confirmation, historique des réponses et des événements. |
| B5.12 | Consultation de la base de connaissances et recherche de passages. |
| B5.13 | Activité personnelle, paramètres, changement de mot de passe et boîte de notifications. |
| B5.14 | Actualisation bornée du pipeline, erreurs récupérables et invalidation des données concernées. |
| B5.15 | Namespace `agent` FR/EN, réutilisation des traductions métier et préférences B1. |
| B5.16 | Vérifications techniques, recette Chrome et recette API isolée détaillées ci-dessous. |

La branche de routes Agent chargée à la demande dessert `/agent`, `/agent/dashboard`, `/agent/tickets`, `/agent/tickets/:ticketId`, `/agent/knowledge`, `/agent/activity`, `/agent/notifications` et `/agent/settings`. `RequireAuth` s’applique avant le contrôle de l’adhésion. `AgentLayout` vérifie l’adhésion active, le rôle `member` et la suspension éventuelle avant le montage de l’écran enfant. B3 reste responsable de l’expiration de session et du choix d’organisation.

Les primitives B1, les composants de présentation Agent, les conventions de navigation et la stratégie de cache peuvent être repris pour les futurs espaces B6 et B7 avec leurs propres contrôles de rôle et sources de données. Les graphiques Recharts sont chargés avec la route du tableau de bord. Le robot réutilise l’illustration SVG statique de la Landing Page. La référence visuelle a guidé la densité et la composition du tableau de bord, dont la navigation latérale, la répartition des graphiques et le tableau des tickets. Les chiffres, intitulés métier et séries proviennent des contrats et des données disponibles.

## Contrats et permissions

| Besoin | Contrat backend et périmètre |
| --- | --- |
| Adhésion | `GET /organizations/{id}/members/{user_id}`, contrat utilisé par B3. L’Agent utilise son propre identifiant. |
| Liste et détail | `GET /tickets/` et `GET /tickets/{id}` dans `ticket_controller.py`. L’organisation est obligatoire et le serveur impose l’affectation à l’Agent. Le détail peut rester accessible pour un ticket archivé affecté. |
| Statuts et classification | `PATCH /tickets/{id}/status`, `PUT /tickets/{id}` et `POST /tickets/{id}/classify`. Démarrage depuis `pending` et clôture depuis `resolved`. La publication produit la résolution. |
| Pipeline et sources | `GET /tickets/{id}/processing`, `POST /tickets/{id}/processing/retry`, `GET /tickets/{id}/retrieval` et `GET /tickets/{id}/events`. La recherche et la relance sont explicites. Le navigateur communique seulement avec FastAPI. |
| Réponses | `GET /tickets/{id}/answers`, `POST …/answers/generate`, `POST …/answers/manual`, `GET …/answers/{answer}/reviews` et les actions `accept`, `correct`, `reject`, `validate`, `publish` dans `ticket_answer_controller.py`. |
| Statistiques | `GET /me/ticket-statistics`, contrôlé pour le rôle Agent. Les bornes sont des dates UTC et la borne de fin est exclusive. |
| Connaissances | `GET /organizations/{id}/knowledge/documents` et `POST /organizations/{id}/knowledge/search`. Les droits de chargement, modification et indexation relèvent des superviseurs. |
| Notifications | `GET /notifications`, `PATCH /notifications/{id}/read`, `POST /notifications/read-all`. Le serveur détermine la visibilité et le compteur. Le frontend affiche les métadonnées utiles et ignore les données libres. |
| Paramètres | Profil de session B3, langue et thème B1, `PATCH /users/{id}` pour le nom affiché et `PATCH /users/{id}/password` pour le compte courant. Le changement de mot de passe impose une reconnexion. |

### Métriques

- Les cartes, le donut et les barres de priorité utilisent `operational_tickets`. Ces indicateurs comptent les tickets actuellement affectés et excluent les archives. Le sélecteur de période agit sur les métriques historiques.
- Les séries historiques reçus et résolus utilisent `advanced.timeline`. L’histogramme utilise `advanced.ai.accepted`, `corrected` et `rejected`. Le plan Free affiche l’indisponibilité des statistiques avancées. Les archives restent présentes dans les compteurs et séries historiques selon les règles A4.
- Les tickets récents proviennent d’une requête limitée sur la liste Agent, ordonnée par création par le backend. Le tableau Kanban se limite à la page courante. Le contrat de liste ne fournit pas de total de recherche.
- La durée moyenne de résolution et la taille de son échantillon viennent de `advanced.resolution`. Les scores RAG sont des mesures de similarité documentaire. Les éventuels scores ML affichés sont ceux explicitement marqués comme non calibrés.

### Concurrence, cache et confidentialité

- Toute mutation sensible transmet `expected_version` avec la version métier affichée. Un HTTP 409 entraîne la relecture des informations et laisse l’utilisateur décider s’il souhaite réutiliser le brouillon avec la nouvelle version. Le dialogue de publication conserve la version affichée à son ouverture.
- Les requêtes sont indexées par organisation et utilisateur sous `private`. B3 annule les appels et nettoie les requêtes privées au changement de périmètre ou à la déconnexion. Les réponses, brouillons et filtres métier restent en mémoire. Le stockage local sert aux préférences existantes de langue et de thème.
- L’actualisation du pipeline s’effectue toutes les trois secondes pendant les états actifs, pendant environ deux minutes au premier plan. Un résultat terminal déclenche une relecture des données visibles. L’Agent peut actualiser manuellement.
- Les contenus libres sont rendus comme texte React. L’éditeur envoie du texte ou les blocs définis par `RichBlock`, selon la mise en forme. Les liens acceptent HTTPS sans identifiants. Le bouton de publication exige une réponse validée et une confirmation explicite.
- La stratégie JWT de B3 conserve sa limite de révocation côté serveur. La déconnexion supprime la session du navigateur. Les droits courants restent vérifiés par les endpoints.

## Recette réelle isolée

Un projet Docker temporaire B5 a été utilisé avec une base neuve `helpdesk_ia_test` sur 55432, Redis sur 16379 et Mailpit sur 11025 et 18025. La cible a été vérifiée dans la configuration, les ports publiés et les résultats de `current_database()`, `current_user` et `inet_server_port()`. La pile neuve a reçu les 17 migrations existantes jusqu’à `e6a1c72d904b`. Le stockage documentaire a été isolé, les artefacts MiniLM et ML ont été lus localement et les emails de recette sont restés dans Mailpit.

| Contrôle | Résultat constaté |
| --- | --- |
| PostgreSQL | Base fraîche sur l’image PostgreSQL 16 et pgvector 0.8.7, migration complète et recherche vectorielle réussies. |
| Accès et statistiques | Connexion, affectation, statistique personnelle Pro, refus pour un collègue non affecté et pour un autre tenant, refus de l’administration plateforme. |
| MiniLM et RAG | Indexation de Markdown, recherche de passages et exécution du pipeline de récupération dans RQ isolé. |
| Classification réelle | Ticket anglais classé, version ML réelle différente du mode règles. |
| Ollama | Modèle local `qwen2.5:1.5b` déjà installé, traitement terminal `completed / generated`. |
| Validation humaine | Correction d’une proposition réelle, refus de mutation obsolète et refus de publication avant validation. |
| Publication et B4 | Rejeu idempotent à version inchangée, absence de brouillon dans le suivi public, réponse publiée visible via le suivi B4. |
| Mailpit | Courriels de confirmation, de suivi et de réponse publiée vérifiés. |

Les services temporaires ont été arrêtés et leurs volumes conservés. Après la recette, les cinq conteneurs principaux étaient actifs et le `GET /health` du FastAPI principal a répondu 200. La recette a exercé un scénario d’inférence représentatif avec données fictives. Elle ne mesure ni la qualité générale du modèle ni la performance en charge.

## Validation frontend et captures

- `npm run lint`, `npm run build`, `npm ls --depth=0`, `git diff --check` et contrôle de la parité FR/EN des clés et paramètres réussis. La vérification des espaces en fin de ligne a également couvert les nouveaux fichiers.
- Chrome avec API simulée a vérifié le garde d’authentification, le tableau de bord à 320, 390, 768, 1024, 1366 et 1920 px, les trois vues de tickets, la récupération de sources et l’absence de résultats, les états de génération et d’échec, le conflit 409, puis le parcours manuel jusqu’à la publication. Le scénario a vérifié l’absence de chargement du Hero 3D et de données de réponse dans le stockage local.
- Chrome contre le FastAPI de recette a vérifié la connexion, le dashboard, le détail résolu, le chargement du document indexé, la notification liée à la proposition, les paramètres et la déconnexion. La recette du suivi public B4 a vérifié le contrat FastAPI après publication.
- Les 18 captures simulées utilisent exclusivement des données fictives. Elles se trouvent dans `frontend/node_modules/.cache/b5/`, hors des fichiers suivis. Les fichiers `dashboard-dark.png`, `dashboard-light.png`, `dashboard-mobile-light.png`, `tickets-list.png`, `tickets-cards.png`, `tickets-kanban.png`, `ticket-published.png` et `ticket-mobile.png` couvrent les principaux écrans. Les captures `copilot-*.png` montrent les sources et les états de traitement.
- Le build Vite place le tableau de bord et Recharts dans un module différé d’environ 459 kB avant gzip et 129 kB compressés. L’entrée est d’environ 513 kB avant gzip. Le module Hero 3D reste séparé, à environ 925 kB avant gzip.

Les fichiers frontend créés se trouvent dans `src/features/agent/` et dans les deux répertoires de traduction. Les fichiers existants modifiés sont le routeur, le registre des traductions et le README frontend. Le backend, les versions des dépendances et les logos officiels gardent leurs fichiers existants.

## Limites

- Le filtre temporel agit sur les statistiques historiques. Les chiffres opérationnels représentent l’état courant des affectations.
- L’éditeur applique le format choisi aux lignes du brouillon. La mise en forme par sélection, la collaboration et la persistance distante des brouillons restent hors périmètre.
- L’API Agent expose la réponse publiée courante et les événements de publication. Elle ne propose pas un catalogue dédié de tous les instantanés historiques.
- La recette Chrome est ciblée. Les combinaisons de permissions, de thèmes, de largeurs et d’états du pipeline n’ont pas toutes été croisées. La suite globale backend n’a pas été relancée.
- Les avertissements de taille Vite pour l’entrée principale et le Hero 3D sont conservés. L’avertissement de dépréciation MiniLM observé pendant la recette concerne le backend existant.

## B5.17 — Refonte visuelle de l’espace Agent

L’audit a relevé une palette pastel héritée des tokens génériques, des cartes disproportionnées, un profil trop large, des graphiques difficiles à comparer et une hiérarchie insuffisante entre les actions, les données et les états. La palette, les bordures et les surfaces ont été ajustées à l’intérieur du shell Agent. Les écrans reprennent le bleu profond, les couleurs fonctionnelles et la densité de la référence. Les logos et l’illustration statique existants sont réutilisés.

Le tableau de bord présente des KPI différenciés, deux séries datées, le total et la légende du donut, des barres de priorité rapportées à l’ensemble des tickets affectés et les décisions humaines du Copilote. Les trois vues My Tickets gardent leurs filtres et leur page lors du changement de présentation. Le Kanban indique la portée de la page. Le détail réunit une timeline et trois onglets Copilote. Le contenu de l’éditeur reste monté lors du passage entre onglets. La base documentaire et les notifications utilisent des lignes compactes. Les paramètres séparent profil, apparence, langue et sécurité. La confirmation du mot de passe reste locale.

| Collection | Pagination |
| --- | --- |
| Tickets, documents et réponses | Offset de dix et une ligne témoin pour déterminer l’existence d’une page suivante. |
| Notifications et événements du ticket | Pages de dix et pile de curseurs pour revenir en arrière. |
| Activité personnelle | Dix événements récents. Le contrat fournit une limite sans offset ni curseur. |

Les listes ne renvoient aucun total filtré fiable. La pagination affiche le numéro courant et le nombre d’éléments affichés. La recherche de passages reste limitée aux résultats classés par le serveur. Les catégories et les langues, définies comme chaînes libres dans le contrat de liste, restent des champs de saisie.

`Panel`, `Pager`, `TicketTable`, le shell Agent, les cartes statistiques, les lignes documentaires et les conventions de timeline constituent des bases réutilisables pour les futurs espaces. Les fichiers concernés se trouvent dans `src/features/agent/` et les deux traductions `agent.json`. La référence et les captures de validation restent hors Git dans `frontend/node_modules/.cache/b517/`.

Chrome sur `localhost:5173` a vérifié les six largeurs demandées sur le tableau de bord, les trois vues de tickets, le passage à la deuxième page et le retour à la première, le filtre de statut et sa réinitialisation, les onglets au clavier, la liste documentaire, l’activité, les notifications et les paramètres. La recette a capturé les écrans en anglais sombre et français clair ainsi que les vues mobiles du tableau de bord, du Kanban, du ticket et des paramètres. `before-dashboard.png` conserve la capture antérieure. Les données de démonstration ont été consultées sans modifier les tickets, documents, notifications ou paramètres utilisateur.

Les vérifications techniques comprennent le lint, le build, l’arbre des dépendances, la parité FR/EN et `git diff --check`. Le build conserve l’avertissement Vite sur les gros modules. Aucun parcours d’écriture de la recette visuelle n’utilise la base principale.

Le scénario de non-régression avec une API simulée a confirmé le refus d’une version obsolète, la conservation du brouillon au changement d’onglet et la distinction entre enregistrement, validation et confirmation de publication.

## B5.18 — Refonte finale UX/UI

Le shell Agent reprend les surfaces neutres du projet et réserve le bleu, le violet et le rouge aux actions, aux éléments actifs et aux graphiques. Les couleurs sémantiques restent attachées aux statuts et aux priorités. Les changements sont isolés aux vues Agent. La référence `TK-000001` est un format d’affichage déterministe de l’identifiant privé. Elle ne sert ni de clé API ni de jeton du portail public.

| Interface | Changements |
| --- | --- |
| Dashboard | Références formatées, donut agrandi, curseur de survol adapté au thème, équivalents textuels accessibles des graphiques et explication de l’effet de la période. La liste récente suit l’ordre de création décroissant du backend. |
| Mes tickets | Barre de filtres compacte, recherche temporisée à 350 ms et navigation cohérente entre tableau, cartes et Kanban. Le statut, la priorité et le canal utilisent les valeurs réelles. La catégorie et la langue restent libres conformément au contrat. |
| Bibliothèque | Grille de documents et badge d’indexation, recherche sémantique et dialogue de métadonnées. L’API autorise les métadonnées du document et les extraits renvoyés par le RAG. Elle ne fournit aucun accès Agent au fichier complet. |
| Activité | Indicateurs et deux graphiques personnels Pro chargés à la demande. Timeline avec filtres locaux limités aux dix événements reçus. L’enrichissement du sujet passe par le détail Agent autorisé. |
| Ticket et Copilote | Navigation de retour, rafraîchissement en en-tête, progression fondée sur la réponse backend, sources persistées séparées d’une nouvelle recherche et historique de brouillons repliable. La barre d’outils envoie les blocs existants. La mise en forme porte sur les lignes du brouillon. |
| Notifications | Groupes par date, accent rouge de non-lecture, texte pour les types connus, compteur global des deux périmètres dans le shell et compteur du périmètre sélectionné dans la page. Le marquage global cible le périmètre affiché. L’API ne fournit aucun filtre par type. |
| Paramètres | Onglets profil, préférences et sécurité. Cartes d’aperçu Light, Dark et System, sélecteur de langue existant et boutons de visibilité dans les champs. |

Le formatage des références, la pagination, les panneaux, les graphiques personnels, les dialogues et les primitives d’onglets sont réutilisables. Les listes paginables gardent dix éléments par page. La pagination disparaît lorsqu’une première page est complète et qu’aucune suivante n’est disponible. L’activité récente ne fournit ni curseur ni total. Les statistiques et les sujets restent en cache privé par utilisateur et organisation.

La vérification de l’OpenAPI locale a confirmé les routes de liste et détail des tickets, traitement, métadonnées documentaires, statistiques et notifications. Les captures avant et après sont conservées sous `frontend/node_modules/.cache/b518/`, ignoré par Git. Les changements sont concentrés dans `src/features/agent/`, les deux fichiers `agent.json` et ce rapport.

Lint, build, `npm ls --depth=0`, parité FR/EN des clés et paramètres, et `git diff --check` ont réussi. Vite signale encore les modules supérieurs à son seuil. Chrome a couvert les sept interfaces principales, le survol du graphique sombre, les trois vues des tickets, la seconde page puis le retour, le filtre de statut et la navigation clavier dans les onglets. Le tableau de bord a été contrôlé à 320, 390, 768, 1024, 1366 et 1920 px. Les captures principales existent en français clair et en anglais sombre.

Sur le backend principal, la recette a consulté les métadonnées d’un document, les sources persistées d’une suggestion et les résultats d’une recherche RAG. Sur l’API simulée, le parcours a vérifié le conflit de version, la conservation du brouillon entre onglets, son enregistrement, sa validation et la confirmation de publication. Les contrôles de lecture ont utilisé les comptes fictifs existants. Aucun commit ni push n’a été effectué. L’étape reste en attente de validation visuelle.

## B5.19 — Notifications et paramètres

Le centre de notifications distingue les périmètres organisation et personnel, ainsi que les filtres Toutes et Non lues. Les cartes sont regroupées par date et associent le type, l’heure, le statut de lecture et le ticket. Le lien et le sujet sont affichés après une lecture autorisée du détail du ticket. La lecture individuelle et la lecture globale réutilisent les mutations existantes. L’invalidation du cache met à jour les compteurs dans la page, la barre latérale et l’en-tête. La pagination reste limitée à dix cartes et suit le curseur serveur.

Les paramètres utilisent une navigation secondaire verticale sur ordinateur et horizontale sous 640 px. Le profil permet de modifier le nom et présente l’adresse e-mail et l’organisation en lecture seule. Les préférences affichent des miniatures CSS/SVG et les deux langues via les stores existants. La sécurité valide la confirmation localement, conserve les contraintes de longueur et la reconnexion requise, et empêche les soumissions concurrentes. Les mots de passe restent dans les champs du formulaire et dans la requête prévue par le contrat.

Les fichiers concernés sont `WorkspacePages.tsx`, `agent-account.css`, les traductions `agent.json` et le présent rapport. Les captures avant/après sont dans `frontend/node_modules/.cache/b519/`, ignoré par Git.

La recette réelle de Chrome utilise les comptes de démonstration existants pour consulter les deux périmètres, les filtres, la seconde page, le détail autorisé et les paramètres. Les vérifications de mutation utilisent une API simulée en mémoire. Elles ont confirmé le marquage individuel et collectif, les compteurs, l’absence de lien pour un ticket refusé, la sauvegarde du nom, le rejet d’une confirmation différente, le traitement de l’erreur API et la redirection de reconnexion.

Chrome a vérifié les modes clair, sombre et système, le changement FR/EN et les largeurs de 320, 375, 768, 1024, 1366 et 1920 px. La navigation vers le tableau de bord, les tickets, la bibliothèque et l’activité a également été vérifiée. Le lint, le build, l’arbre de dépendances, la parité FR/EN et `git diff --check` ont réussi. L’avertissement Vite sur les gros modules demeure.

L’API ne fournit pas de total ni de navigation directe vers une page numérotée. Les notifications personnelles étaient vides pour le compte de la recette réelle. B5.19 reste en attente de validation visuelle.
