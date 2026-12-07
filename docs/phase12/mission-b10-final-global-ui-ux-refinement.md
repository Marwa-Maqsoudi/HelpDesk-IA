# B10 — Harmonisation visuelle et préparation de la clôture

B10 s’appuie sur le frontend B1 à B9 et conserve les workflows, permissions et contrats validés. Les rapports publics B2 à B4, les espaces B5 à B7 et les parcours de facturation et de notification B8/B9 ont servi de référence.

| Étape | Modifications |
| --- | --- |
| B10.1 | Navbar compacte et sticky, préférences sans retour à la ligne, ancres et scrollspy conservés, accent animé sous le lien actif |
| B10.2 | Six étapes connectées pleine largeur, bleu et rouge alternés, numéros et libellés, parcours vertical sur petits écrans. Le cerveau a été retiré. La copie précise que chaque brouillon est validé par un agent avant publication |
| B10.3 | Section Tarifs, lien de navigation, ancre, référence FAQ, styles et requête publique dédiée supprimés. Le catalogue utilisé par les abonnements reste disponible |
| B10.4 | FAQ centrée à largeur bornée, questions existantes, accordéon Radix, rotation du chevron et accent de l’élément ouvert |
| B10.5 | Join resserré, retour par flèche accessible, stepper et bouton rapprochés du formulaire, champs et validations conservés |
| B10.6 | Login et Join partagent l’en-tête compact et le panneau illustré existant |
| B10.7 | Agent reprend le fond du shell commun. Les paramètres utilisent trois onglets horizontaux, un avatar partagé et un e-mail qui peut passer sur plusieurs lignes |
| B10.8 | PageHeader partagé pour Dashboard, tickets Agent, équipes, supervision, notifications, paramètres et héros du portail. La navigation par le profil inférieur est conservée |
| B10.9 | Accent bleu des titres et champs, rouge sur le workflow, les contrôles actifs et les surfaces concernées. Les statuts sémantiques et logos d’organisation restent en place |
| B10.10 | Apparitions CSS, gradient Hero discret, léger flottement, survol des cartes, bouclier, FAQ et accent du footer. La scène Three.js et le fallback existant sont conservés |

## Architecture et performance

Le dégradé et le fond du workspace réutilisent les tokens de marque. PageHeader centralise l’alignement des titres, sous-titres, contrôles et ornements. Les formulaires d’authentification partagent AuthLayout et AuthFields. Aucun changement de contrat, aucune migration ni nouvelle dépendance.

Le workflow et les animations continues de présentation sont pilotés par IntersectionObserver et visibilitychange. Lorsque la section sort de l’écran ou que le document est masqué, elles sont suspendues ou retirées. Les animations de révélation au défilement s’appuient sur les timelines CSS lorsque le navigateur les prend en charge. Le contenu est visible sans elles. Les deux réglages de réduction de mouvement sont pris en compte. Le robot WebGL reste chargé à la demande, à partir du seuil desktop et uniquement si le contexte est utilisable. La FAQ anime sa hauteur uniquement pendant l’ouverture ou la fermeture.

## Fichiers

- PageHeader.tsx, page-header.css et workspace-shell.css pour les primitives partagées.
- Layouts, Dashboard, Analytics, TicketList, Team, Settings et NotificationCenter pour la cohérence des espaces.
- AuthLayout.tsx, AuthFields.tsx, JoinPage.tsx et auth.css pour les parcours publics d’authentification.
- LandingPage.tsx, navbar et footer, HeroVisual, useHeroScene, workflow, FAQ, styles et traductions landing FR/EN. Les fichiers PricingSection.tsx et WorkflowNetwork.tsx ont été supprimés.
- SupportLayout.tsx et support.css pour le portail client.

## Vérifications techniques

Lint, build et npm ls --all ont réussi. La parité des **1 375 clés FR/EN et de leurs paramètres** couvre 14 namespaces. Git diff --check a réussi avec des avis de conversion LF/CRLF sur les feuilles concernées.

Le module différé LandingPage pèse 28,76 kB minifiés, contre 40,44 kB dans la campagne B9. L’avertissement Vite reste visible pour index (669,85 kB) et HeroScene (924,54 kB). Le seuil est conservé. Cette mesure est une comparaison de poids de build, sans estimation de gain de temps de chargement.

## Recette Chrome sur la pile isolée

Les huit scénarios ont réussi dans Chrome headless aux largeurs 320, 390, 768, 1024, 1366 et 1920 px. Les parcours publics ont été vérifiés en clair/FR, sombre/EN et système/FR. Les comptes authentifiés couvraient Owner Free sombre/EN, Owner Pro clair/FR, Admin sombre/EN, Agent système/FR et Platform Admin sombre/EN. Aucun débordement horizontal global n’a été détecté sur les écrans parcourus.

- Accueil public : contrôles de la navbar FR alignés à 1366 px, scrollspy sur la FAQ, accordéon fonctionnel, menu mobile refermable avec Échap. Les six étapes restent visibles. Le workflow s’anime à l’écran et se suspend hors écran. Le mode de mouvement réduit désactive l’animation et conserve le fallback du Hero.
- Authentification : lien de retour accessible, trois étapes de Join parcourues et une demande soumise avec succès à l’API isolée. Le bouton de continuation de la deuxième étape et celui de soumission restent visibles à 1366 × 768 px dans la recette.
- Workspace : connexion effective pour chaque rôle. Accès aux paramètres au clavier depuis le profil de la sidebar réduite et depuis le tiroir mobile. Trois onglets horizontaux, initiales Agent et e-mail contrôlés. Les tableaux de bord Owner Pro et Admin affichent toujours sept tickets récents.
- Portail : annuaire, formulaire d’envoi, récupération et entrée du suivi vérifiés. Aucun ticket réel n’a été suivi au moyen d’un lien de suivi dans cette recette.

Les scénarios sont représentatifs. Ils ne couvrent pas toutes les combinaisons rôle, langue et thème, le changement de préférence système à chaud, la perte forcée du contexte WebGL, la mise en arrière-plan d’un onglet ni une mesure de fluidité. L’absence d’erreurs console n’a pas fait l’objet d’une assertion automatisée exhaustive.

La recette utilise FastAPI, PostgreSQL, Redis et Mailpit de la pile de test isolée existante. Les services de test ont été arrêtés après la recette. La base principale et `.env` sont préservés. La suite backend n’a pas été relancée. Aucun commit ni push. La clôture attend la validation visuelle de l’utilisatrice.

## B10.11 — Navbar et rythme des animations

La navbar mesure environ 67 px de haut. Le logo passe à 150 px sur desktop et les liens à environ 14,4 px. L’espace entre les actions est augmenté et la navigation centrale occupe la place disponible entre le logo et les actions. Le menu compact prend le relais sous 82 rem, soit 1 312 px avec une taille de référence de 16 px.

Le Hero entre en cinq temps sur 1,95 s. Badge à 0 ms, première partie du titre à 200 ms, seconde à 650 ms, description à 1 050 ms et boutons à 1 350 ms. Le déplacement est de 20 px avec un fondu et une décélération. Le gradient conserve sa propre animation.

Les timelines CSS de défilement ont été remplacées par un observateur dédié aux révélations. Les cibles se révèlent à partir de 12 % de visibilité sous la navbar et sont ensuite désinscrites. Les questions de la FAQ démarrent par lots de questions visibles, à 150 ms d’intervalle, avec un fondu de 700 ms. L’ouverture, la fermeture et le chevron restent gérés séparément. Sans observateur ou en mouvement réduit, le contenu reste immédiatement visible. Le suivi de visibilité des animations continues reste indépendant.

Chrome headless a validé le rendu FR clair et EN sombre à 1 366 × 768 px, le menu compact et l’absence de débordement à 390 px, les cinq timings après rechargement complet et le déclenchement de la FAQ après plus de trois secondes d’attente en haut de page. Un retour à la FAQ ne rejoue pas le titre. L’ouverture et la fermeture d’une question, la préférence de mouvement réduit du système et l’attribut appliqué par la préférence locale ont également été vérifiés. Aucune exception JavaScript détectée lors de cette recette frontend. Lint, build et git diff --check réussis. L’avertissement Vite de taille est toujours présent.
