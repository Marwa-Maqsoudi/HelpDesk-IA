# HelpDesk IA · B2 — Landing Page

## B2.1 · Architecture et direction artistique

B2 démarre après la publication de B1 au commit `fcdb12e`. Le point d’entrée de la Landing Page est désormais [LandingPage.tsx](../../frontend/src/features/landing/LandingPage.tsx), chargé à la demande sur `/`. Il conserve l’accueil temporaire et son lien vers la galerie `/design-system`. La construction des sections et la scène 3D restent à valider pour les étapes suivantes.

### Direction artistique

L’interface présente HelpDesk IA comme un espace de travail pour équipes support. La composition doit privilégier une hiérarchie lisible, un rythme régulier et des détails tirés du produit, comme les cartes de ticket et de revue. Utiliser uniquement les [logos officiels](../../frontend/src/assets/branding) et les [tokens B1](../../frontend/src/styles/index.css).

Les fondations visuelles sont les fonds `#101116` et `#F4F6FA`, les surfaces `#1C2029` et `#FFFFFF`, le bleu `#2563EB` et l’accent rouge `#FF1744`. Le dégradé signature bleu-violet-rouge ponctue un CTA ou une séparation. Plus Jakarta Sans structure les titres et Inter les contenus. Les icônes Lucide partagent un gabarit et un trait cohérents. Les surfaces et bordures délimitent les cartes avec des ombres légères. Les emojis décoratifs, les aplats néon et les gradients répétés sont écartés.

### Hero prévu

| Colonne | Contenu prévu |
|---|---|
| Gauche | Badge « AI-Powered Helpdesk Platform », titre « Smarter Support. Greater Productivity. », description concise et CTA « Join HelpDesk IA » et « Explore Platform ». Le texte explique que l’équipe valide les réponses proposées avant leur envoi. |
| Droite | Assistant robotique professionnel entouré de quatre cartes « Support Ticket », « AI Classification », « Knowledge Base » et « Human Review ». L’illustration représente l’assistance apportée aux équipes. La validation humaine reste une étape explicite du workflow. |

Le concept du cerveau neuronal est retiré. Le futur visuel doit afficher une alternative statique légère dans le même cadre dès le premier rendu. Charger la scène 3D ultérieurement, à la demande, si WebGL est disponible et si l’expérience reste compatible avec le mouvement réduit. Garder l’alternative en cas d’échec de chargement, de perte du contexte WebGL ou de préférence de mouvement réduit. Réserver le cadre avec un ratio stable pour éviter les sauts de mise en page. Les quatre intitulés peuvent être du texte HTML indépendant du rendu 3D, afin de rester lisibles et traduisibles. Les éléments purement décoratifs sont exclus de l’arbre d’accessibilité. Aucun visuel ni dépendance 3D n’est ajouté à B2.1.

## Architecture modulaire

Seul le module `frontend/src/features/landing/LandingPage.tsx` est nécessaire à B2.1. Ajouter les dossiers suivants au moment où le premier fichier réel les justifie.

| Emplacement prévu | Responsabilité |
|---|---|
| `features/landing/LandingPage.tsx` | Composer les sections dans l’ordre, sans logique de tarification ni d’authentification. |
| `features/landing/sections/` | Sections autonomes, chacune avec son titre, son contenu et, si nécessaire, son identifiant d’ancre stable. |
| `features/landing/components/` | Éléments propres à la Landing Page, par exemple le futur `LandingNavbar`, les cartes du visuel et le pied de page. Les primitives partagées restent dans B1. |
| `features/landing/hooks/` | À ouvrir si le rendu 3D ou une interaction locale nécessite une logique réutilisable. Les ancrages natifs ne nécessitent pas de hook. |
| `features/landing/assets/` | À ouvrir pour les visuels réels du Hero ou de la démonstration. Les logos restent dans `src/assets/branding/`. |

| Ordre | Composant | Responsabilité |
|---:|---|---|
| 1 | LandingNavbar | Marque, ancres visibles, CTA et groupe commun langue/thème. |
| 2 | HeroSection | Présenter la proposition de valeur, deux CTA et le visuel avec son alternative statique. |
| 3 | BenefitsStrip | Résumer des bénéfices qualitatifs, sans chiffres commerciaux. |
| 4 | FeaturesSection | Décrire les capacités réellement disponibles et leurs limites. |
| 5 | WorkflowSection | Expliquer ticket, classification, recherche de connaissances et validation humaine. |
| 6 | InteractiveDemoSection | Montrer une séquence publique, isolée et identifiée comme fictive. Utiliser des données locales sans mutation, document privé ni appel tenant. |
| 7 | SecuritySection | Décrire les contrôles vérifiables dans le produit, sans certification ni promesse non démontrée. |
| 8 | PricingSection | Afficher le catalogue public et les limites confirmées. Traiter les états de chargement et d’indisponibilité. |
| 9 | FAQSection | Répondre aux questions d’accès, d’usage de l’IA, d’offres et de paiement simulé. |
| 10 | FinalCTASection | Résumer le parcours d’accès et orienter vers le parcours réel lorsqu’il sera disponible. |
| 11 | LandingFooter | Références utiles, navigation de fin de page et identité de marque. |

Réutiliser `Logo`, `Button`, `Badge`, `Card`, `Separator`, `Tooltip`, `LoadingSpinner`, `Skeleton` et `ErrorState` selon les sections. Les contrôles `LanguageSelector`, `ThemeSelector` et `ThemeToggle` conservent les préférences de B1. Le [namespace landing](../../frontend/src/locales/en/landing.json) et son [équivalent français](../../frontend/src/locales/fr/landing.json) regroupent l’accueil temporaire et les libellés prévus du Hero. Ajouter les futures clés dans les deux langues à mesure que les sections sont implémentées. L’anglais reste la langue initiale et de secours.

### Navigation, thèmes et responsive

[RootLayout](../../frontend/src/layouts/RootLayout.tsx) reste propriétaire du lien d’évitement, de l’en-tête et du `main`. À l’étape de construction du `LandingNavbar`, sélectionner cet en-tête pour la route index à partir de la configuration des routes. Réutiliser le même groupe de sélecteurs dans l’en-tête actif et afficher un seul groupe par écran. La galerie et les autres routes conservent leur navigation actuelle. Les sections de la Landing Page restent dans l’Outlet, à l’intérieur du `main` existant.

Prévoir les ancres `#features`, `#workflow`, `#demo`, `#security`, `#pricing`, `#faq` et `#join`. Les identifiants restent stables en FR et EN. Publier un lien seulement quand sa cible existe. Le CTA secondaire peut pointer vers `#features`. Le CTA principal peut pointer vers `#join` quand cette section décrit le parcours réellement disponible. Utiliser des liens natifs pour l’historique et les liens profonds. Prévoir le décalage de défilement d’un éventuel en-tête fixe, des cibles accessibles au clavier et un indicateur de focus visible.

- **Desktop.** Hero en deux colonnes avec une largeur de lecture bornée. Le visuel reçoit les quatre cartes sans masquer les CTA.
- **Tablette.** Réduire l’écart et remettre les cartes dans le flux lorsque la largeur disponible devient insuffisante, y compris avec les libellés français.
- **Mobile.** Texte et CTA d’abord, visuel statique ensuite. Navigation compacte avec cibles tactiles. Les grilles passent en une colonne sans défilement horizontal.
- **Thèmes et mouvement.** Conserver l’ordre, le contenu et les proportions dans les deux thèmes. Les surfaces changent via les tokens. Le mouvement réduit supprime les déplacements décoratifs et le défilement animé.

## Contrats backend pour les étapes suivantes

- **Tarifs.** `GET /plans` fournit le catalogue public. `GET /plans/{code}` fournit le détail de `free` ou `pro`. Le schéma expose notamment `code`, `name`, `price` (décimal), `currency`, `tickets`, `documents`, `admins`, `agents`, `owners`, `dashboard` et les capacités. Utiliser le client Axios et TanStack Query de B1 pour une lecture publique. Garder le montant reçu et sa devise MAD et localiser leur affichage sans conversion. En cas d’indisponibilité, afficher un état d’erreur ou laisser la comparaison indisponible. Voir [contrôleur des abonnements](../../app/controllers/subscription_controller.py#L27) et [schéma PlanResponse](../../app/schemas/subscription.py#L20).

  | Quota par organisation | Free | Pro |
  |---|---:|---:|
  | Prix mensuel | 0 MAD | 99 MAD |
  | Créations de tickets par mois UTC | 200 | 10 000 |
  | Documents | 20 | 500 |
  | Admins | 1 | 5 |
  | Agents | 1 | 20 |
  | Owner | 1 | 1 |

  Ces valeurs correspondent aux [règles d’abonnement](../mission-5-abonnements.md). Le paiement Pro est **simulé dans le cadre académique**. L’upgrade exige un Owner authentifié et reste hors de la Landing Page.

- **Join HelpDesk IA.** Pour une organisation candidate, le contrat existant est `POST /organization-requests/visitor`. Il répond `202` avec un accusé de réception, puis la demande passe par une décision de plateforme. Préparer un lien uniquement lorsque la page correspondante existe. Aucun formulaire, envoi ni stockage d’identifiants n’est ajouté à B2.1. Voir [contrôleur des demandes](../../app/controllers/organization_request_controller.py#L46).
- **Explore Platform.** Parcours de lecture par ancre. Aucun appel API nécessaire pour la démonstration fictive. Le portail public de support est un parcours distinct. La connexion éventuelle utilisera le contrat `POST /auth/login` dans la phase d’authentification. Voir [contrats API](api-contracts.md).

## Limites et prochain jalon

B2.1 livre le point d’entrée, les premières traductions et cette direction. La galerie B1 reste disponible. La Landing Page finale, les composants de section, la scène 3D, l’affichage dynamique du catalogue et les parcours de demande sont à venir. B2.2 commence après validation de cette architecture et de cette direction artistique.

## B2.2 · Préparation de l’environnement 3D

### Dépendances et compatibilité

L’environnement relevé avant installation est **Node.js 26.14.0**, **npm 11.21.3**, **React et React DOM 19.3.1**, **TypeScript 6.0.3** et **Vite 8.4.1**.

| Dépendance | Version exacte | Périmètre et rôle |
|---|---|---|
| `three` | `0.187.0` | Production. Géométries, matériaux, éclairage et rendu WebGL. |
| `@react-three/fiber` | `9.8.2` | Production. Rendu Three.js déclaratif et cycle de vie dans React. |
| `@react-three/drei` | `10.7.9` | Production. Primitives de scène ciblées, notamment la caméra utilisée par le test. |
| `@types/three` | `0.187.0` | Développement. Déclarations TypeScript alignées sur la version de Three.js. |

Les métadonnées npm ont été vérifiées avant installation. Fiber 9.8.2 accepte React et React DOM `>=19 <19.4` et Three.js `>=0.156`. Les modules Expo et React Native relèvent des dépendances homologues optionnelles. Drei 10.7.9 demande React et React DOM `^19`, Fiber `^9.0.0` et Three.js `>=0.159`. L’installation a utilisé `--strict-peer-deps`, sans `--force` ni `--legacy-peer-deps`. Aucune version existante dans le lockfile n’a changé. Voir [installation de React Three Fiber](https://r3f.docs.pmnd.rs/getting-started/installation) et [introduction à Drei](https://drei.docs.pmnd.rs/getting-started/introduction).

`npm ls` ne signale aucun conflit. L’arbre contient une copie transitive de Three.js 0.170.0 sous `stats-gl`, apporté par Drei. Le renderer du test utilise Three.js r187. Les primitives d’instrumentation de Drei restent hors du périmètre de la future scène. Aucun module supplémentaire de physique, particules ou post-traitement n’a été ajouté comme dépendance directe.

### Architecture de chargement et budget de rendu

- **Chargement différé.** Garder les CTA, les cartes HTML et le visuel statique dans le flux du Hero. Placer les imports Three.js, Fiber et Drei dans le futur module de scène, chargé via `import()` après vérification de l’éligibilité et à proximité du viewport. Aucun préchargement depuis l’entrée générale ou `/design-system`.
- **Éligibilité.** Tester WebGL 2 au moment où la scène est candidate au montage. Libérer le contexte de la sonde après le test, car le canvas applicatif aura son propre renderer. Conserver la version statique si WebGL n’est pas disponible, si la création du renderer échoue ou si la préférence de mouvement réduit est active. Garder le même cadre et les mêmes cartes dans les deux versions.
- **Erreurs et perte de contexte.** Encadrer le chargement par une limite d’erreur et écouter `webglcontextlost` sur le canvas. En cas de perte, arrêter le rendu, démonter le canvas et afficher le visuel statique. Toute tentative de récupération doit être bornée. Retirer les écouteurs au démontage.
- **Mobile et résolution.** Démarrer avec un DPR plafonné à **1,5** sur grand écran et **1** sur mobile. Utiliser en priorité la version statique si les conditions de rendu sont défavorables. Limiter les géométries, matériaux et lumières. Les plafonds sont des valeurs de départ à mesurer avec le robot final.
- **Visibilité et ressources.** Privilégier `frameloop="demand"` et invalider une image uniquement à la suite d’un changement. Suspendre animations et invalidations si le Hero sort du viewport ou si l’onglet est masqué. Au démontage, annuler les boucles et observateurs. Laisser Fiber disposer les ressources déclaratives et libérer explicitement les géométries, matériaux ou textures créés hors de son arbre lorsque le module en est propriétaire.

### Direction artistique du futur assistant

Employer des géométries simples avec un corps blanc ou gris clair, un visage en verre sombre, un casque bleu et une expression accueillante et professionnelle. La plateforme flottante reste sobre. Limiter les accents bleu-violet-rouge à quelques détails. Écarter les halos intenses et les modèles externes lourds. Préserver l’équilibre visuel sur les deux thèmes.

Les quatre cartes HTML utilisent le namespace `landing` pour « Support Ticket », « AI Classification », « Knowledge Base » et « Human Review ». Elles restent lisibles en mode statique et suivent l’ordre du workflow. Le robot représente l’assistance à l’équipe, qui valide les réponses proposées avant publication.

### Validations et limites

| Contrôle | Résultat |
|---|---|
| Imports et TypeScript | Entrée temporaire compilée avec une couleur Three.js, un canvas Fiber et une caméra perspective Drei. |
| Vite, entrée temporaire | Build réussi. Le JavaScript de cette entrée de test totalise **1 140 041 octets minifiés**, avec React et le moteur 3D. Cette mesure ne prédit pas le poids du futur module différé. |
| WebGL réel | Chrome headless **158.0.8127.108** avec SwiftShader. Un cube éclairé a été dessiné. Le renderer r187 a signalé un appel de dessin et la lecture du pixel central a retourné `34,96,214,255`. |
| Frontend de production | `npm run build` réussi. L’entrée initiale est identique à B2.1, soit **447,07 kB minifiés / 142,11 kB gzip**. Le graphe des sept chunks JavaScript ne contient aucun module Three.js, Fiber ou Drei. |
| Dépendances et lint | `npm ls --depth=0` et le contrôle de l’arbre 3D réussis. Le premier lint a croisé la suppression du profil Chrome temporaire. La relance après nettoyage a validé le frontend. |
| Git | `git diff --check` et `git status --short` exécutés sans indexation. |

Le test temporaire et son profil ont été supprimés. Aucun canvas n’est conservé sur l’accueil ou la galerie. Le test navigateur confirme un rendu WebGL par logiciel sur ce poste. La fluidité GPU, les appareils mobiles, les pertes de contexte en conditions réelles, l’alternative statique intégrée et le poids de la scène finale restent à mesurer. B2.3 attend la validation de cette préparation.

## B2.3 · Navbar flottante et responsive

### Graphisme et intégration

[LandingNavbar](../../frontend/src/features/landing/components/LandingNavbar.tsx) est chargée à la demande avec la route index. Le [routeur](../../frontend/src/routes/router.tsx) fournit l’en-tête de cette route par son handle. [RootLayout](../../frontend/src/layouts/RootLayout.tsx) rend un seul en-tête de navigation et conserve le lien d’évitement ainsi que le `main`. La galerie garde l’en-tête B1 et ses propres contrôles.

La barre reste sticky, centrée et alignée sur la largeur maximale des sections. Elle reprend les tokens de surface et de bordure, avec une légère transparence, un flou d’arrière-plan modéré et l’ombre de panneau B1. Le logo horizontal suit le thème appliqué. Le gradient est réservé au CTA principal. Après les ajustements visuels, le point de rupture est passé de 1 360 à **1 280 px** au zoom de référence de 100 %. En dessous, le logo et le bouton de menu restent visibles. Le dialogue regroupe la navigation, les préférences et les actions, avec un seul ensemble de sélecteurs monté dans l’en-tête actif.

### Navigation et accessibilité

L’accueil est la destination active de la navbar. Les libellés Features, How it works, Pricing et FAQ préfigurent respectivement `#features`, `#workflow`, `#pricing` et `#faq`. Get support, Sign in et Join HelpDesk IA préfigurent `/support`, `/login` et `/join`. Les destinations futures sont affichées comme indisponibles sans attribut `href`. Le CTA est désactivé. La feuille de [styles](../../frontend/src/styles/index.css) réserve un décalage de **7 rem** aux futures sections avec identifiant.

Le menu réutilise le dialogue Radix de B1. Le titre reçoit le focus à l’ouverture. Cela évite qu’une infobulle déclenchée par le focus sur le sélecteur de thème intercepte le premier Échap. Le focus revient au bouton à la fermeture et au logo en cas de passage en disposition desktop. La fermeture est également déclenchée lors de la navigation. Une seule écoute de media query, nettoyée au démontage, gère le changement de disposition. Les transitions utilisent les styles B1 sensibles à la préférence de mouvement réduit.

L’étape ajoute onze libellés au namespace `landing` dans [en/landing.json](../../frontend/src/locales/en/landing.json) et [fr/landing.json](../../frontend/src/locales/fr/landing.json). Les stores de langue et de thème sont réutilisés. La navbar ne charge aucune bibliothèque 3D et aucune dépendance n’a été ajoutée.

### Recette B2.3

- `npm run lint`, `npm run build`, la parité des **156 clés FR/EN** et de leurs paramètres, `git diff --check` et `git status --short` ont été vérifiés.
- Chrome headless a contrôlé **20 combinaisons**, aux largeurs de 1 440, 1 360, 768, 390 et 320 px, en anglais et en français, en Light et Dark. Les contrôles ont confirmé l’absence de débordement horizontal, un seul en-tête de navigation, un seul groupe de sélecteurs visible et aucun lien actif vers une destination future.
- Les essais clavier ont contrôlé l’ouverture avec Entrée, la boucle de focus par Tab, la fermeture avec Échap, le retour du focus, la fermeture par le lien d’accueil et le passage à la disposition desktop avec le menu ouvert.
- La galerie `/design-system` a été contrôlée par le lien de l’accueil et par accès direct. Elle conserve son en-tête B1. Le serveur de recette sert le build statique et simule l’indisponibilité de la sonde API sans appeler le backend.

La recette ne remplace pas une validation visuelle sur des appareils physiques. Les destinations futures restent indisponibles et le Hero demeure temporaire. B2.4 attend la validation visuelle de cette navbar.

### Ajustements après recette visuelle Light et Dark

[ThemeSelector](../../frontend/src/components/common/ThemeSelector.tsx) et [LanguageSelector](../../frontend/src/components/common/LanguageSelector.tsx) réutilisent [SelectTrigger](../../frontend/src/components/ui/select.tsx) en variante compacte dans la navbar uniquement. Le contrôle de thème affiche l’icône Lucide de la préférence — soleil, lune ou écran — dans une cible de **44 × 44 px**. Son nom accessible et son infobulle annoncent la préférence, et les trois options du menu gardent leur libellé traduit. Le contrôle de langue affiche le globe et **EN** ou **FR** dans une cible de **68 × 44 px**. Les options gardent leurs noms complets. Les deux composants conservent leur apparence B1 par défaut et leurs mécanismes de persistance respectifs.

Le logo horizontal mesure désormais 136 px de large sur mobile et 160 px à partir du breakpoint `sm`. Les proportions et le SVG sont conservés. Les contrôles sont alignés sur 44 px de hauteur avec des bordures discrètes et des états `hover` et ouverts issus des tokens B1. Le texte de navigation, la surface flottante, la palette et le gradient du CTA gardent leurs styles.

La recette Chrome headless a contrôlé **42 combinaisons** aux largeurs de **1 440, 1 366, 1 280, 1 024, 768, 390 et 320 px**, en EN et FR avec les préférences Light, Dark et System. À 1 366 px, le profil Chrome de test utilisait le zoom par défaut de 100 %. La navigation horizontale tient dès 1 280 px dans les deux langues. Le menu apparaît sous ce seuil, sans débordement horizontal. Les tests ciblés ont vérifié l’infobulle, les menus au clavier, le retour du focus, les changements persistés de langue et de thème, ainsi que le suivi du changement de thème système. La galerie conserve ses sélecteurs B1 de **144 px** avec leurs libellés complets.

`npm run lint`, `npm run build` et `git diff --check` ont réussi. Les **158 clés FR/EN** et leurs paramètres concordent. La validation visuelle finale revient à l’utilisateur avant B2.4.

## B2.4 · Hero et assistant robotique 3D

### Composition et direction artistique

[HeroSection](../../frontend/src/features/landing/sections/HeroSection.tsx) remplace l’accueil temporaire sur `/`. Le badge introduit la plateforme, un H1 présente la proposition de valeur en deux temps et le bleu de marque souligne le second temps. La description couvre les tickets, la recherche de connaissances et la rédaction assistée. La mention de validation humaine est visible sous les CTA. **Explore Platform** mène à l’aperçu du workflow présent dans la page. **Join HelpDesk IA** reste désactivé tant que son parcours n’est pas disponible. La route `/design-system` conserve son écran et son en-tête.

[HeroVisual](../../frontend/src/features/landing/components/HeroVisual.tsx) compose quatre cartes HTML avec des icônes Lucide. Elles présentent un ticket, une priorité proposée, une source documentaire et la revue par un Agent. Le visuel signale que les exemples sont fictifs. Les légendes, les CTA et la copie du Hero viennent du namespace `landing` en anglais et en français. L’anglais garde son rôle de langue initiale et de secours. Le canvas et les lignes de liaison sont décoratifs. Les informations de workflow restent accessibles dans le HTML.

[RobotModel](../../frontend/src/features/landing/components/RobotModel.tsx) construit la coque claire, le visage vitré et le casque bleu à partir de boîtes arrondies, cylindres, capsules et arcs peu segmentés. L’expression, le microphone et les petits accents violet et rouge restent sobres. Le robot flotte au-dessus d’une plateforme circulaire. Les éclairages de [HeroScene](../../frontend/src/features/landing/components/HeroScene.tsx) s’adaptent au thème effectif, y compris en mode System. Les matériaux utilisent des reflets simples et une couche brillante sur le visage, sans ombres calculées, textures externes, bloom ni post-traitement.

### Rendu, mouvement et fallback

- **Bureau.** Deux colonnes à partir de 1 024 px. Les cartes bordent le visuel et de fines connexions les rapprochent du modèle. Le module WebGL est demandé uniquement si le navigateur est éligible et que le visuel approche de la zone visible.
- **Tablette et mobile.** Le texte et les CTA précèdent l’illustration. À partir de 640 px, les cartes encadrent encore le visuel. En dessous, elles passent en grille HTML sur deux colonnes. Le modèle est encadré dans une zone à ratio stable. Aucun moteur 3D n’est nécessaire sous 1 024 px.
- **Repli.** [HeroStaticFallback](../../frontend/src/features/landing/components/HeroStaticFallback.tsx) dessine le même assistant en SVG local. Il apparaît dès le premier rendu et reste visible jusqu’à la première image WebGL. Il couvre les petits écrans, le mouvement réduit, les navigateurs sans WebGL 2, les échecs de chargement ou de rendu et les pertes de contexte. Les états successifs utilisent le même cadre.
- **Animation et ressources.** Le corps flotte lentement, la tête suit légèrement la souris et les yeux clignent ponctuellement. Les cartes ont un mouvement de faible amplitude. Les transformations 3D sont appliquées aux références Three.js, sans mise à jour React par image. Le rendu à la demande vise 30 images par seconde au maximum et le DPR est borné à 1,35. Hors écran ou onglet non visible, la boucle s’arrête et les cartes sont mises en pause. Les observateurs, l’écouteur de perte de contexte et les callbacks d’animation sont nettoyés au démontage. Fiber libère les géométries et matériaux déclaratifs.

### Taille des bundles

| JavaScript | Minifié | Gzip |
|---|---:|---:|
| Entrée initiale · référence B2.2 | 447,07 kB | 142,11 kB |
| Entrée initiale · B2.4 | 448,75 kB | 142,78 kB |
| Module différé de la Landing Page, illustration statique comprise | 11,55 kB | 4,21 kB |
| Module différé HeroScene, moteur 3D compris | 925,69 kB | 244,66 kB |

La hausse de l’entrée initiale est de **1,68 kB minifié** et **0,67 kB gzip**. Vite signale la taille du chunk HeroScene au-dessus de 500 kB. Ce coût est propre au chemin 3D éligible. Le budget reste à évaluer avec le réseau et les appareils cibles.

### Validation ciblée

- `npm run lint`, `npm run build` et `git diff --check` réussis. Les **164 clés FR/EN** et leurs paramètres concordent. L’état du dépôt a été contrôlé avec `git status --short`.
- **1366 px dans Chrome headless avec SwiftShader.** Le robot a produit de vrais appels de dessin WebGL en Light/EN et Dark/FR. La page comporte un seul H1 et quatre cartes HTML sans chevauchement entre elles. Aucun débordement horizontal observé. Un défilement hors écran a arrêté les appels de dessin, qui ont repris au retour.
- **Replis.** Illustration SVG vérifiée à 768, 390 et 320 px, à 1366 px avec mouvement réduit et avec WebGL 2 rendu indisponible par le test. Aucun de ces parcours n’a téléchargé le chunk 3D. Une perte de contexte déclenchée via `WEBGL_lose_context` a retiré le canvas et réaffiché l’illustration.
- **Galerie.** `/design-system` reste accessible par URL directe et ne demande pas le module 3D. Le serveur de recette a servi le build local et simulé l’indisponibilité de la sonde de la galerie, sans accéder au backend. Aucune exception navigateur ni erreur console applicative observée.

Cette recette confirme le rendu **WebGL logiciel** et les replis testés. Elle ne mesure ni la fluidité sur GPU physique avec Docker et Ollama en parallèle, ni la consommation sur appareil mobile. Ces mesures et les ajustements esthétiques mineurs restent pour la recette globale de B2. B2.5 n’a pas commencé.

## B2.5 · Bénéfices et fonctionnalités

### Composition et navigation

[BenefitsStrip](../../frontend/src/features/landing/sections/BenefitsStrip.tsx) et [FeaturesSection](../../frontend/src/features/landing/sections/FeaturesSection.tsx) suivent immédiatement le [Hero](../../frontend/src/features/landing/LandingPage.tsx). L’aperçu `#workflow-preview` existant reste dans la colonne visuelle du Hero pour préserver la composition B2.4. Le futur workflow autonome prendra place après les fonctionnalités.

La bande affiche quatre avantages qualitatifs avec les icônes Lucide Zap, ListChecks, Users et ShieldCheck. Les séparations fines utilisent le token de bordure et la surface secondaire utilise le token `muted`. La section suivante réutilise les cartes B1 dans une grille de six éléments statiques. Elle conserve Plus Jakarta Sans pour les titres, Inter pour les descriptions et le bleu de thème pour les icônes et le sur-titre. Les cartes restent en HTML et ne déclenchent aucune action ou animation.

| Largeur | Bénéfices | Fonctionnalités |
|---|---:|---:|
| Mobile | 2 colonnes | 1 colonne |
| Tablette, à partir de 640 px | 2 colonnes | 2 colonnes |
| Bureau, à partir de 1 024 px | 4 colonnes | 3 colonnes |

Les hauteurs s’adaptent aux traductions. La navbar et le CTA **Explore Platform** pointent vers `#features`, qui reprend le décalage de 7 rem prévu pour la barre sticky. Dans le menu compact, la navigation ferme le dialogue et remet le focus sur la destination. Les autres liens futurs restent indisponibles.

### Périmètre des fonctionnalités

- **Tickets et collaboration.** La page décrit les statuts, priorités, affectations, adhésions et permissions réellement prévus par l’API. Voir [contrats API](api-contracts.md).
- **Assistance IA et connaissances.** L’urgence repose sur des règles. Le classifieur par catégorie s’applique aux tickets détectés en anglais. Les agents valident les brouillons assistés avant publication. La recherche sémantique exploite les documents de l’organisation pour retrouver du contexte. Voir [classifieur](../../app/ai/classification/classifier.py) et [workflow A3](mission-a3-ticket-workflow-ai-pipeline.md).
- **Statistiques et rapports.** Les indicateurs, l’activité et les délais sont présentés avec la distinction entre l’offre de base et les statistiques avancées ou exports CSV/PDF de Pro. Voir [rapport A4](mission-a4-statistics-exports-receipts.md).
- **Portail client.** Le texte décrit le dépôt public, la confirmation par email, le suivi sécurisé et la lecture des réponses publiées. Voir [portail A2](mission-a2-public-portal.md).

Les traductions résident dans le namespace `landing`. Les sections ne transmettent aucune donnée et n’affichent ni métrique commerciale ni intégration externe. Les ajustements esthétiques fins restent pour la recette globale. B2.6 n’a pas commencé.

### Vérifications B2.5

- `npm run lint`, `npm run build`, la parité des **188 clés FR/EN** et de leurs paramètres, `git diff --check` et `git status --short` ont été contrôlés.
- Chrome headless a vérifié **16 combinaisons** aux largeurs 1366, 768, 390 et 320 px, en français et en anglais, en Light et Dark. Les grilles ont les nombres de colonnes attendus et aucun débordement horizontal n’a été observé.
- Les ancres de la navbar et du Hero mènent à `#features`. Le dialogue mobile se ferme et restitue le focus à la section. Le titre reste visible sous l’en-tête sticky.
- Le robot WebGL logiciel reste présent à 1366 px et les vues tablette et mobile utilisent l’alternative statique sans télécharger le module 3D. Le build conserve le chunk différé de **925,69 kB minifiés / 244,66 kB gzip** et son avertissement de taille préexistant. Aucune exception navigateur ou erreur console applicative n’a été observée pendant cette recette ciblée.

## B2.6 · Workflow intelligent

[WorkflowSection](../../frontend/src/features/landing/sections/WorkflowSection.tsx) suit immédiatement les fonctionnalités dans [LandingPage](../../frontend/src/features/landing/LandingPage.tsx). L’aperçu dans le Hero reste en place. L’ordre du DOM est l’ordre de lecture. La liste ordonnée affiche **01 à 06** et passe de trois colonnes sur bureau à deux sur tablette, puis à une timeline sur mobile. Les [connecteurs CSS](../../frontend/src/features/landing/sections/workflow.css) sont décoratifs et les séparations reprennent le token de bordure B1. La revue humaine se distingue par une surface et une bordure plus marquées. Le bandeau de contrôle humain rappelle qu’un agent décide quand publier.

### Correspondances métier

1. Le client confirme l’adresse utilisée pour le dépôt via le portail public de l’organisation.
2. L’urgence repose sur des règles. Les classifieurs de catégorie et d’intention s’appliquent aux demandes détectées en anglais.
3. La recherche sémantique se limite aux documents actifs, prêts et opérationnels du tenant. Une recherche peut ne remonter aucun passage pertinent.
4. Le modèle local prépare un brouillon avec le contexte disponible et peut s’abstenir si les sources ne permettent pas de répondre.
5. Un Agent autorisé valide, corrige ou rejette la proposition, ou rédige une réponse manuellement.
6. Un Agent publie la réponse validée dans le suivi sécurisé. La publication résout le ticket. Sa clôture est une action distincte.

Ces étapes suivent le [portail public A2](mission-a2-public-portal.md), le [workflow A3](mission-a3-ticket-workflow-ai-pipeline.md) et le [filtrage de la base de connaissances](../../app/repositories/knowledge_repository.py).

### Technologies et navigation

La bande technique affiche **TF-IDF, SVM et Naive Bayes**. Le [script d’entraînement](../../scripts/train_classifiers.py#L146) compare les candidats et le manifeste local confirme SVM pour la catégorie et Naive Bayes pour l’intention. **MiniLM et pgvector** couvrent la recherche sémantique. **Ollama et Qwen 2.5** correspondent à la [configuration par défaut du fournisseur](../../app/ai/generation/provider.py#L57), avec le modèle configurable `qwen2.5:1.5b`. Cette bande décrit la stack du projet sans mesurer les performances ni interroger le service en direct.

**How it works** mène à `#workflow`. Le menu compact se ferme et donne le focus à la section après navigation, comme pour `#features`. Le décalage de **7 rem** sous la navbar sticky reste partagé. **Explore Platform** demeure lié à `#features` et les destinations futures restent désactivées. Les nouvelles clés sont dans le namespace `landing` en FR et EN. La section ne contient ni animation, ni appel API, ni accès aux données privées. La démonstration interactive reste réservée à B2.7.

### Validation ciblée B2.6

- `npm run lint` et `npm run build` ont réussi. Les **209 clés FR/EN** et leurs paramètres concordent. `git diff --check` et `git status --short` ont été exécutés.
- Chrome headless a vérifié **16 combinaisons** à 1366, 768, 390 et 320 px, en FR/EN et Light/Dark, avec mouvement réduit. Les six étapes sont dans l’ordre, les grilles comptent trois, deux ou une colonne selon la largeur et aucun débordement horizontal ni appel API n’a été détecté.
- La navigation desktop vers `#workflow` et la navigation mobile vers `#features` et `#workflow` ont été vérifiées, avec fermeture du menu, focus sur la cible et titre visible sous la barre sticky. Les sections précédentes restent présentes. Le module 3D différé conserve sa taille et l’avertissement Vite préexistant.

La recette est ciblée sur le rendu et la navigation. Elle ne déclenche ni classification, ni recherche, ni génération réelle. Les ajustements esthétiques fins restent pour la recette globale de B2. B2.7 n’a pas commencé.

## B2.7 — Démonstration interactive

La section publique `#demo` suit le workflow et est accessible depuis la navbar. `InteractiveDemoSection` assemble les panneaux Ticket et Copilote avec les primitives B1. `demoScenarios.ts` contient trois scénarios fictifs et `useDemoWorkflow.ts` garde la progression, le brouillon et sa validation dans un réducteur local.

| Scénario | Catégorie et intention du manifeste | Urgence proposée |
| --- | --- | --- |
| Remboursement d’une commande en double | `REFUND` / `get_refund` | `medium` |
| Lien de réinitialisation expiré | `ACCOUNT` / `recover_password` | `high` |
| Estimation du délai de livraison | `DELIVERY` / `delivery_period` | `low` |

Les libellés de l’interface sont bilingues. Les tickets, sources et propositions prédéfinies sont en anglais. L’interface française précise le choix de présenter les exemples de classification dans cette langue. Le problème technique concerne la récupération de compte afin d’utiliser une intention du manifeste réel.

Le ticket fictif démarre en `pending`. **Analyze Ticket** représente la prise en charge et le passage à `in_progress` dans la démo, en plus d’afficher la classification prédéfinie. Dans le workflow A3, la classification seule ne change pas le statut. Les étapes suivantes affichent une source, puis un brouillon modifiable. Le rejet vide le champ et permet une rédaction manuelle. La validation refuse une réponse composée uniquement d’espaces. Revenir à l’édition annule l’approbation. La publication n’est possible qu’après validation humaine et fait passer le ticket simulé à `resolved`. La clôture reste une action distincte.

Chaque transition est immédiate et contrôlée par l’étape courante. Le changement de scénario et la réinitialisation effacent le brouillon et l’approbation. La démo ne lance aucun timer, ne persiste aucune saisie et ne contacte aucun service. Elle illustre le flux nominal, sans mesurer la qualité, les délais ou les performances de l’IA et sans reproduire les permissions ou les erreurs du backend.

Les deux panneaux sont côte à côte sur desktop et empilés sur tablette et mobile. Le sélecteur Radix est utilisable au clavier, la zone d’édition a un libellé associé et la progression est annoncée dans une région live. Le statut, l’approbation et le résultat sont exprimés en texte. Aucune animation spécifique à la démo n’a été ajoutée.

### Validation ciblée B2.7

- `npm run lint` et `npm run build` réussis. L’avertissement Vite préexistant du module 3D est inchangé.
- Parité vérifiée sur 125 clés terminales du namespace `landing` et leurs paramètres.
- Chrome headless a couvert 16 combinaisons à 1366, 768, 390 et 320 px, en FR/EN et clair/sombre, avec mouvement réduit. Les trois scénarios, le changement après la recherche, le rejet, la saisie manuelle, le blocage des réponses vides, la réédition après validation, la publication et la réinitialisation ont été vérifiés. Aucun débordement horizontal ni erreur console n’a été détecté. Le contrôle réseau séparé jusqu’à la publication n’a relevé aucun appel API ni requête externe. Le journal de Chrome inclut le chargement d’un SVG embarqué via une URL locale `data:`.
- Les finitions visuelles restent pour la recette globale B2.

## B2.8 — Sécurité et confiance

La section `#security` suit la démo. Le panneau gauche contient un SVG original, avec bouclier, cadenas et quatre connexions. Le panneau droit présente les mécanismes de confiance en liste. Une bande distincte regroupe le traitement IA local, le suivi client et la supervision. Les surfaces, les bordures et les couleurs utilisent les tokens B1. Les panneaux s’empilent sous 1024 px et la bande passe à trois colonnes à 768 px. Le SVG et les icônes sont décoratifs, les titres structurent le contenu et aucun mouvement spécifique à la section n’a été ajouté.

| Mécanisme présenté | Référence et périmètre |
| --- | --- |
| Isolation des organisations | [A3](mission-a3-ticket-workflow-ai-pipeline.md), [contrôle des tickets et des sources](../../app/services/ticket_workflow_service.py#L36), [requêtes documentaires](../../app/repositories/knowledge_repository.py#L8). Isolation logique et filtres par organisation dans une infrastructure partagée. |
| Accès selon les rôles | [Hachage et authentification](../../app/core/security.py#L12), [autorisations serveur sur les tickets](../../app/services/ticket_workflow_service.py#L36). |
| Contrôle humain | [Revue, réponse manuelle, validation et publication](../../app/services/ticket_answer_service.py#L87). La publication est une action explicite distincte de la génération. |
| Audit et traçabilité | [A6](mission-a6-monitoring-audit-security.md) couvre les mutations administratives et métier sélectionnées. [A3](mission-a3-ticket-workflow-ai-pipeline.md) enregistre séparément les événements du ticket. |
| Traitement IA local | [Classificateurs](../../app/ai/classification/classifier.py), [embeddings MiniLM](../../app/ai/retrieval/embeddings.py), [fournisseur Ollama](../../app/ai/generation/provider.py#L56). La formulation décrit l’architecture actuelle et se limite aux traitements IA concernés. |
| Suivi client | [A2](mission-a2-public-portal.md), [confirmation et échange de lien](../../app/services/public_portal_service.py#L87), [livraison des emails A5](mission-a5-notifications-emails.md). La session temporaire est limitée au ticket associé. |
| Supervision | [A6](mission-a6-monitoring-audit-security.md), [enregistrement des instantanés](../../app/services/monitoring_state.py#L115). La Landing Page décrit ce mécanisme sans consommer les endpoints administratifs. |

La section décrit les contrôles implémentés. Elle ne revendique ni certification, ni disponibilité contractuelle, ni évaluation indépendante de la sécurité. Le lien direct est résolu après montage de la route différée, en réutilisant le décalage existant sous la navbar. Le lien de pied de page reste prévu pour B2.10.

### Validation ciblée B2.8

- `npm run lint` et `npm run build` réussis. L’avertissement de taille du module 3D différé reste présent.
- Parité FR/EN et paramètres vérifiés sur les **144 clés du namespace landing**, dont 19 pour B2.8.
- Chrome headless a validé 16 accès directs à #security à 1366, 768, 390 et 320 px, en FR/EN et clair/sombre, avec mouvement réduit. Titre visible, sections précédentes présentes et bande responsive vérifiée. Aucun débordement horizontal, appel API, requête HTTP externe ou erreur console applicative détectés.

## B2.9 — Tarifs dynamiques

La section `#pricing` suit Sécurité et confiance. Le lien Tarif de la Navbar rejoint les ancres actives et réutilise le décalage de défilement ainsi que la fermeture et le transfert du focus sur mobile.

[GET /plans](../../app/controllers/subscription_controller.py#L28) renvoie un tableau public de [PlanResponse](../../app/schemas/subscription.py#L22). [GET /plans/{code}](../../app/controllers/subscription_controller.py#L33) renvoie une offre ou un 404. La Landing Page n’a besoin que du catalogue. Les codes sont `free` et `pro`. Le prix Decimal arrive sous forme de chaîne JSON. Le nom, la devise, les cinq quotas, le niveau du tableau de bord et les quatre booléens IA sont lus dans la réponse. Les [valeurs de référence](../mission-5-abonnements.md) ne servent qu’à la recette.

`services/api/plans.ts` réutilise Axios, la normalisation des erreurs et le signal d’annulation de TanStack Query. Le schéma Zod rejette les entrées invalides et les codes en double. Les offres sont triées par code. La clé `['plans', 'public']` est indépendante de la langue et le catalogue reste frais cinq minutes, sans polling. Le timeout Axios est de dix secondes. Le formatage réutilise l’utilitaire B1 via Intl, en conservant le code de devise fourni et sans conversion.

Les cartes affichent les plans reçus et les capacités disponibles. Le tableau sémantique conserve les en-têtes de colonnes et de lignes à 320 px. Le portail client est commun d’après [A2](mission-a2-public-portal.md). Les statistiques avancées et les exports dépendent du code Pro selon les [contrôles A4](../../app/services/statistics_service.py#L84), avec les permissions existantes côté serveur. Les cartes s’empilent sur mobile avec Free en premier lorsque les deux offres existent. Les CTA désactivés et leur explication précèdent la mention du paiement simulé.

Le chargement affiche des squelettes annoncés. Une erreur HTTP ou un schéma invalide affiche un message et permet de relancer la query. Un tableau vide affiche un état dédié. Une seule offre valide reste consultable avec un message de catalogue incomplet, sans seconde carte ni comparaison fabriquée.

### Validation ciblée B2.9

- `npm run lint` et `npm run build` réussis. L’avertissement de taille du module 3D différé subsiste. Le chunk Landing Page atteint 127,52 kB minifiés et 36,88 kB gzip, avec le nouveau rendu et la validation Zod.
- Parité FR/EN des clés et paramètres sur 179 clés dans le namespace landing et 316 clés au total sur sept namespaces.
- Vérification réelle tentée sans démarrer de service. `http://127.0.0.1:8000/plans` a refusé la connexion et `http://localhost:5173/api/plans` a renvoyé 502. La recette avec des données réelles reste à effectuer une fois FastAPI disponible.

Depuis PowerShell, avec FastAPI et le frontend déjà démarrés aux ports attendus.

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/plans' -TimeoutSec 10 | ConvertTo-Json -Depth 5
Invoke-RestMethod -Uri 'http://localhost:5173/api/plans' -TimeoutSec 10 | ConvertTo-Json -Depth 5
Start-Process 'http://localhost:5173/#pricing'
```

Les deux GET doivent réussir en 200 et donner le même catalogue. Comparer les montants et quotas affichés avec les valeurs effectivement renvoyées. Les parcours d’inscription et d’abonnement restent respectivement prévus en B3 et B8.

La recette Chrome avec catalogue contrôlé a couvert 16 combinaisons à 1366, 768, 390 et 320 px, en FR/EN et clair/sombre. Les squelettes, l’ordre Free puis Pro, le format MAD, le tableau sans débordement à 320 px, le lien profond et les CTA désactivés ont été vérifiés. Une seconde passe a validé le 503, la relance, le catalogue vide, l’offre manquante et un prix invalide. Elle a aussi vérifié le rendu d’un prix et d’un quota modifiés, d’une capacité désactivée et le transfert du focus depuis le menu mobile. Aucune erreur console applicative détectée.

## B2.10 — FAQ, appel à l’action final et pied de page

Les sections `#faq` puis `#join` suivent les tarifs. Le pied de page est fourni par le handle de la route d’accueil et rendu par `RootLayout` après son unique `main`. Les autres routes conservent leur structure.

Les huit réponses couvrent le produit, les demandes d’accès, les clients externes, la validation humaine, les langues, la protection des données, les offres et les paiements. Elles s’appuient sur [l’approbation administrative](../../app/controllers/organization_request_controller.py), [le suivi A2](mission-a2-public-portal.md), [le workflow A3](mission-a3-ticket-workflow-ai-pipeline.md), [le classifieur](../../app/ai/classification/classifier.py#L88), [les contrôles A6](mission-a6-monitoring-audit-security.md) et [les règles Free/Pro](../mission-5-abonnements.md). La réponse sur les offres renvoie à `#pricing` pour les valeurs courantes.

L’accordéon Radix ouvre une réponse à la fois, avec la première ouverte par défaut. Entrée ou Espace basculent l’état, les flèches déplacent le focus et chaque bouton expose son état développé ou réduit. La rotation du chevron respecte la préférence de mouvement réduit. Les réponses peuvent s’étendre selon la traduction.

Le CTA final réutilise les libellés B2 et explique l’indisponibilité des actions d’inscription et de support. Les destinations `/join`, `/support` et `/login` restent réservées aux parcours futurs. Le pied de page réutilise le logo officiel sensible au thème, regroupe les ancres actives et affiche l’année courante ainsi que le cadre académique. Il passe à quatre colonnes sur desktop et s’adapte à deux colonnes sur tablette et mobile.

La Navbar active `#faq` avec le transfert de focus existant du menu mobile. Les liens profonds utilisent la résolution après montage différé et le décalage sous la Navbar. Les trois nouveaux éléments sont statiques. La seule requête métier de la page reste le catalogue des offres.

### Validation ciblée B2.10

- Parité FR/EN et paramètres sur 212 clés du namespace landing, dont 33 ajoutées, et 349 clés au total sur sept namespaces.
- La recette fonctionnelle utilise un catalogue simulé. La vérification réelle de GET /plans reste en attente, selon la procédure B2.9.
- La validation esthétique de la page complète reste à effectuer avec l’utilisateur avant B2.11.
- `npm run lint` et `npm run build` réussis. L’avertissement Vite préexistant sur le module 3D différé subsiste.
- Chrome headless a vérifié 32 accès directs à `#faq` et `#join` sur 16 combinaisons à 1366, 768, 390 et 320 px, en FR/EN et clair/sombre. Aucun débordement horizontal ni destination active manquante détectés. Une seule requête catalogue par chargement.
- Une passe dédiée a validé les flèches, Entrée et Espace, l’ouverture exclusive, les six ancres du pied de page, le lien de la FAQ vers les tarifs, la fermeture du menu mobile et le focus sur la FAQ. Le Design System conserve son propre layout. Aucun appel API supplémentaire ni erreur console applicative détecté dans cette passe.

## B2.11 — Refonte visuelle de la Landing Page

La version B2.10 distribuait les fonctionnalités, le workflow, la sécurité, les tarifs et la FAQ sur des sections successives de pleine largeur. La référence officielle privilégie une scène Hero intégrée, des rangées compactes, des icônes plus visibles et des paires de contenu sur desktop. La refonte reprend cette hiérarchie avec les logos officiels, les données du catalogue et les formulations issues des contrats. Le cerveau, les euros, les promesses commerciales et les parcours de la maquette sans équivalent produit restent hors du contenu.

### Composition et implémentation

- **Palette** — tokens locaux à `landing-shell`. Bleu nuit `#060D20` / `#0C1630` avec surfaces `#111F40`, clair `#F4F7FF` / `#EAF0FF` avec surfaces blanches. Les dégradés radiaux servent le Hero. Le bleu `#2563EB` et le rouge `#FF1744` restent les couleurs de marque, avec variantes de contraste pour le texte. Les tokens métier et la galerie B1 sont préservés.
- **Navbar et Hero** — barre sticky affinée avec état actif associé au fragment, contrôles visibles sur mobile, routes à venir indisponibles. Titre sur deux lignes en anglais sur desktop, scène sans panneau, quatre cartes HTML inclinées et exemples fictifs. Le modèle procédural conserve son casque et son visage vitré, avec un cou raccourci, des proportions compactes et une plateforme sur deux niveaux. Le SVG de repli reprend ces accents.
- **Avantages et fonctionnalités** — bande divisée en quatre avantages, puis six cartes horizontales. La catégorisation des tickets anglais, le portail et le périmètre Pro correspondent aux fonctionnalités actuelles.
- **Workflow, Why Choose et sécurité** — six étapes en timeline puis en grille horizontale, pictogrammes ronds et flèches. Réseau abstrait et bouclier en SVG. Les colonnes Pourquoi nous et Sécurité partagent une séparation fine. Les sept mécanismes de confiance se développent à la demande. Publication après validation humaine, résolution puis clôture explicite.
- **Tarifs et FAQ** — côte à côte sur desktop, empilés sur petits écrans. La requête publique, la validation Zod, le cache et les états de B2.9 sont repris. Le tableau reste disponible dans un dépliable natif. Les huit réponses de la FAQ restent accessibles au clavier.
- **CTA et pied de page** — bannière horizontale compacte et symbole officiel, disposition verticale en bas de page sur mobile. La navigation du pied de page conserve les ancres valides et les mentions académiques.
- **Démo** — retirée de la route publique et de ses liens. Le composant, les scénarios, le réducteur et le contenu traduit restent dans le dépôt. Le composant est absent du graphe de chargement de la Landing Page.
- **Chargement 3D** — une seule scène WebGL différée, DPR maximum réduit de 1,35 à 1,25. Détection WebGL2, limite de cadence, suspension hors écran ou onglet masqué, repli SVG et gestion de la perte du contexte conservés. Les illustrations secondaires sont statiques hors interactions et le mouvement réduit évite les animations facultatives.

Les changements portent sur le layout de la Landing Page, ses composants, sections et feuilles de style, le wrapper conditionnel de RootLayout, les catalogues FR/EN et ce rapport. Les services API, les logos, les dépendances et les parcours backend sont préservés.

### Tailles mesurées

Valeurs en kB par chunk Vite, minifié / gzip. Le chunk de la route porte le code de présentation et ne représente pas à lui seul tous ses imports partagés.

| Chunk | B2.10 | B2.11 |
| --- | ---: | ---: |
| Entrée `index` | 470,54 / 149,63 | 469,99 / 149,48 |
| JavaScript `LandingPage` | 136,94 / 39,49 | 128,73 / 38,04 |
| Module WebGL différé `HeroScene` | 925,69 / 244,66 | 926,06 / 244,71 |

L’avertissement Vite à 500 kB reste présent et correspond au moteur 3D différé. La limite n’a pas été relevée. La réduction du DPR limite le coût du rendu indépendamment du poids réseau. Les performances sur le matériel de l’équipe, avec Docker et Ollama actifs, restent à mesurer en conditions réelles.

### Recette technique et comparaison visuelle

- Chrome headless a couvert 28 combinaisons, avec les sept largeurs de 320 à 1920 px en FR/EN et clair/sombre. Les ancres, le retour Home, le focus du menu mobile, le clavier de la FAQ et le tableau dépliable ont été vérifiés. Aucun débordement horizontal ni lien invalide détecté. La page contrôlée n’a chargé que des ressources locales, avec une requête catalogue par chargement.
- La scène a rendu avec Chrome et SwiftShader. Le SVG s’affiche en mouvement réduit et après une perte de contexte simulée. La suspension hors écran a été observée. Ce contrôle logiciel ne mesure pas la fluidité sur un GPU physique.
- FastAPI et le proxy Vite ont répondu 200 avec les mêmes offres. Le navigateur a affiché le catalogue réel via Vite. La validation B2.9 restée en attente est donc couverte pour le parcours nominal. Les combinaisons responsive ont utilisé un catalogue simulé contrôlé.
- Parité FR/EN confirmée sur 223 clés du namespace landing et 360 au total sur sept namespaces, paramètres compris.
- Les captures ont été examinées dans les deux thèmes. La composition desktop reprend le Hero en deux colonnes, les six fonctionnalités en 3×2 et les deux paires éditoriales. La version mobile garde des textes plus grands que la référence et empile les blocs principaux. À 390 px, fonctionnalités et offres restent en deux colonnes. À 320 px, elles reviennent à une seule colonne. La texture lumineuse est volontairement moins intense et le réseau isométrique remplace le visuel cérébral. Les textes métier et les huit questions donnent davantage de hauteur au bas de la page que dans la référence.
- Cinq captures locales sont disponibles dans `frontend/node_modules/.cache/landing-b211/`. Elles couvrent les deux thèmes en pleine page sur desktop et mobile, plus le détail du Hero. La validation esthétique finale appartient à l’équipe. B2.12 reste en attente.
- Lint et build réussis. git diff --check retourne 0. git status --short confirme la présence des travaux B2 dans le working tree.

### B2.11.1 — Finitions visuelles

La structure B2.11 est conservée. Les accents chauds tirent davantage vers le rouge, avec des variations adaptées aux deux thèmes. Les cartes Free et Pro gagnent en densité, le prix est mis en avant, la bordure Free reste bleue et les bordures Pro et CTA final reprennent discrètement le bleu et le rouge. Le comparatif et les données dynamiques restent inchangés.

Le réseau du workflow est un SVG à projection volumétrique, avec vingt et un nœuds, des plans superposés, une plateforme elliptique et des dégradés directionnels. Le même dessin sert de version statique sur mobile, avec mouvement réduit ou sans WebGL. Le flottement CSS est réservé au desktop lorsque le dessin est visible. Le bouclier est également un SVG, avec tranche, biseau, face métallique, reflet et cadenas blanc en relief. Les sept dépliables restent accessibles.

La Navbar conserve sa présentation. Le scrollspy mesure la ligne de lecture sous la barre sticky, regroupe les mises à jour sur une frame, puis privilégie le focus et l’ancre parmi les sections visibles qui partagent une rangée. En défilement libre sans préférence, la colonne de gauche est mise en évidence. Les ancres et le retour du focus depuis le menu mobile gardent leur comportement.

| Chunk Vite | B2.11 minifié / gzip | B2.11.1 minifié / gzip |
| --- | ---: | ---: |
| Route Landing Page | 128,73 / 38,04 kB | 132,15 / 38,89 kB |
| CSS Landing Page | 9,73 / 2,82 kB | 10,47 / 2,99 kB |
| Navbar | 3,81 / 1,55 kB | 4,91 / 1,99 kB |
| Hero 3D différé | 926,06 / 244,71 kB | 926,06 / 244,71 kB |

Les illustrations ne chargent aucun moteur, modèle ou fichier externe. Le poids et l’avertissement Vite du Hero 3D restent identiques.

- Lint, build et `git diff --check` réussis. `git status --short` exécuté. Parité FR/EN confirmée sur les 223 clés de landing et 360 clés au total, paramètres compris.
- Chrome a vérifié 20 combinaisons à 320, 390, 768, 1366 et 1920 px en FR/EN et clair/sombre. Les ancres directes, le scrollspy en défilement et sur rangées partagées, les accordéons, le comparatif et le retour du focus mobile ont été vérifiés. Aucun débordement ni erreur console applicative lors des contrôles ciblés. Le flottement est suspendu hors écran et désactivé en mouvement réduit.
- Catalogue réel vérifié en HTTP 200 sur FastAPI et via Vite. Le navigateur a affiché Free à 0 MAD et Pro à 99 MAD. La matrice et les captures utilisent un catalogue contrôlé.
- Huit captures locales sous `frontend/node_modules/.cache/landing-b2111/`. Desktop et mobile en page complète, plus Workflow et Sécurité, dans les deux thèmes. Le réseau est une projection vectorielle avec flottement, sans rotation interactive. La validation esthétique finale reste à effectuer avant B2.12.

### B2.11.2 — Corrections ciblées du Hero et du workflow

Le Hero remplace la phrase sous les CTA par trois avantages FR/EN avec coches. La liste tient sur une rangée sur desktop et se replie sur mobile. La validation humaine reste décrite dans le workflow, la section Sécurité et la FAQ. Le robot, les quatre cartes, les titres et les CTA du Hero restent inchangés.

Le workflow conserve ses six étapes, ses flèches et sa présentation responsive. Les pastilles et numéros alternent bleu et rouge avec des fonds légèrement teintés. Le séparateur, la note de clôture et la bande technique ont été retirés de l’interface publique. La publication valide résout le ticket et la clôture nécessite une action distincte. Les technologies documentées restent TF-IDF, SVM, Naive Bayes, MiniLM, pgvector, Ollama et Qwen 2.5.

L’illustration décorative est un cerveau neuronal de profil dessiné en SVG. La silhouette corticale, le cervelet et le tronc cérébral structurent le volume. Les sillons, les trajets courbes et les nœuds suivent la silhouette. Le socle elliptique et ses reflets restent fixes pendant le léger flottement du cerveau. Le rendu est statique sur mobile et en mouvement réduit. L’animation existante reste conditionnée à la visibilité. Aucun contexte WebGL ni dépendance supplémentaire.
- Lint et build réussis. Parité FR/EN vérifiée sur 225 clés du namespace landing et 362 clés au total, paramètres compris.
- Chrome a vérifié 20 combinaisons à 320, 390, 768, 1366 et 1920 px en français et en anglais dans les deux thèmes. Aucun débordement horizontal détecté. Les trois avantages tiennent sur une rangée à 1366 px. Les six pastilles alternent correctement et le réseau est statique en mouvement réduit.
- JavaScript de la route Landing Page à 133,78 kB minifiés et 39,81 kB gzip, soit 0,92 kB gzip de plus qu’en B2.11.1. Le module Hero reste à 926,06 kB minifiés et 244,71 kB gzip, avec l’avertissement Vite existant.
- Huit captures de section dans frontend/node_modules/.cache/landing-b2112, en desktop et mobile pour les deux thèmes. Le flottement desktop a été observé. Aucune erreur console applicative durant la capture. git diff --check retourne 0. B2.12 reste en attente de validation visuelle.

## B2.12 — Recette et clôture de la Landing Page

### Périmètre final

B2 livre la vitrine publique responsive de HelpDesk IA. Elle présente le parcours de support assisté par l’IA, le contrôle humain et les offres Free et Pro. Son objectif est de permettre la découverte du produit et de ses règles métier avant l’ajout des parcours publics et authentifiés.

La route `/` charge à la demande `features/landing`. `RootLayout` conserve un seul élément principal et rend la Navbar et le Footer propres à l’accueil. Les sections publiques suivent l’ordre Hero, avantages, fonctionnalités, workflow, Pourquoi nous et Sécurité, Tarifs et FAQ, puis CTA final. Le code de la démo B2.7 reste disponible pour réutilisation sans import depuis la route publique. La galerie B1 reste sous `/design-system`.

La page utilise React, TypeScript, Vite, Tailwind, les composants B1 et Radix, Lucide, Zustand, i18next, Axios, Zod et TanStack Query. Plus Jakarta Sans et Inter sont servis localement. La palette bleu et rouge, les fonds bleu nuit et les surfaces claires sont limités à la Landing Page. Les logos officiels restent les seuls éléments de marque.

Le robot procédural s’appuie sur Three.js, React Three Fiber et Drei. Le module est différé et éligible sur desktop près du viewport avec WebGL2 et mouvement autorisé. Il utilise un DPR plafonné à 1,25, une cadence demandée de 30 images par seconde et suspend le rendu animé hors écran ou dans un onglet masqué. Le SVG prend le relais sur mobile, en mouvement réduit, si WebGL est indisponible ou si son contexte est perdu. Le cerveau holographique et le bouclier sont des SVG, avec flottement du cerveau réservé au desktop visible lorsque le mouvement est autorisé.

Le catalogue public `GET /plans` est la seule lecture métier de la page. Le proxy Vite transmet `/api/plans` à FastAPI en développement. Les cartes et le comparatif reposent sur la réponse validée par Zod. Les données restent fraîches cinq minutes dans TanStack Query, sans polling. Les paiements Pro sont simulés. L’inscription, la connexion, le support et la souscription restent indisponibles jusqu’aux missions concernées.

### Bilan par étape

| Étape | Livrable retenu |
| --- | --- |
| B2.1 | Architecture de la Landing Page, route différée, namespace et direction artistique. |
| B2.2 | Préparation des dépendances 3D et de la stratégie de repli. |
| B2.3 | Navigation responsive, sélecteurs compacts et menu mobile accessible. |
| B2.4 | Hero, assistant robotique, quatre cartes HTML et repli SVG. |
| B2.5 | Bande d’avantages et six fonctionnalités. |
| B2.6 | Six étapes du workflow et validation humaine. |
| B2.7 | Simulation locale, conservée dans le dépôt et retirée de la vitrine en B2.11. |
| B2.8 | Sécurité, traçabilité et supervision selon les garanties implémentées. |
| B2.9 | Catalogue réel, états de chargement, erreur et relance, et comparaison. |
| B2.10 | FAQ, CTA final et Footer. |
| B2.11 | Refonte de présentation en rangées compactes et thème bleu nuit. |
| B2.11.1 | Finitions visuelles et scrollspy. |
| B2.11.2 | Avantages courts du Hero et cerveau holographique dans le workflow. |
| B2.12 | Recette finale, vérification des fichiers à inclure et documentation de clôture. |

### Poids final des principaux chunks Vite

| Chunk | Minifié | Gzip |
| --- | ---: | ---: |
| Entrée JavaScript | 470,04 kB | 149,48 kB |
| Landing Page JavaScript | 133,78 kB | 39,81 kB |
| CSS global | 42,28 kB | 10,87 kB |
| CSS Landing Page | 10,64 kB | 3,01 kB |
| HeroScene différé | 926,06 kB | 244,71 kB |

Les chiffres sont mesurés par chunk et ne constituent pas un total réseau. Vite signale le module HeroScene au seuil existant de 500 kB. Le seuil est conservé. Les performances sur un GPU physique et dans un environnement où Docker et Ollama tournent en parallèle restent à mesurer. La recette ciblée ne couvre pas tous les navigateurs ni l’audit d’accessibilité complet.

### Résultats et état du dépôt

- Chrome headless a validé 24 combinaisons à 320, 390, 768, 1024, 1366 et 1920 px en français et en anglais, dans les deux thèmes. Aucun débordement horizontal ni lien actif invalide détecté. Le comparatif s’ouvre sans débordement à 320 et 1366 px. La démo publique est absente.
- Les commandes des thèmes Light, Dark et System, le passage FR/EN, la conservation des préférences après actualisation et la réaction au changement du thème système ont été vérifiés. La parité couvre 225 clés dans landing et 362 au total dans sept namespaces, paramètres compris.
- Les liens profonds, le scrollspy, les accordéons Sécurité et FAQ, le clavier de la FAQ et le transfert du focus depuis le menu mobile fonctionnent. La procédure a été ajustée pour vérifier la visibilité de `#join` dans le viewport, puisque la fin de page peut empêcher son alignement en haut.
- Le robot est affiché avec WebGL logiciel. Le chargement du chunk 3D est absent sur mobile, en mouvement réduit et dans le Design System. La suspension hors écran a été observée pour le robot et le cerveau. Le repli SVG a été vérifié avec WebGL indisponible et après un événement de perte de contexte. Aucune erreur console applicative détectée lors de la recette du build.
- FastAPI et le proxy Vite ont répondu 200 avec le même catalogue. Le navigateur a affiché Free à 0 MAD et Pro à 99 MAD via Vite. La matrice responsive a utilisé des réponses contrôlées.
- `npm run lint`, `npm run build`, `npm ls --depth=0` et `git diff --check` réussis. Seul un espace de fin de ligne dans `HeroVisual.tsx` a été retiré du code pendant B2.12. Le README frontend reflète désormais la route et le catalogue.
- `git status --short` et `git diff --stat` exécutés. Le diff des fichiers suivis compte 16 fichiers, 646 insertions et 51 suppressions. Il faut y ajouter 31 nouveaux fichiers non suivis, dont ce rapport, les sources Landing Page, les traductions et le service catalogue. L’index est vide. Les captures, caches et scripts locaux de recette sont ignorés. La revue des chemins candidats et la recherche de signatures usuelles de secrets n’ont relevé aucun fichier inattendu.

La mission est prête pour la validation finale de l’équipe. Message de commit proposé après validation.

```text
feat(frontend): deliver HelpDesk IA B2 landing page
```
