# Mission B3 — Authentification et onboarding

B3 raccorde les parcours d’accès de la Landing Page au backend existant. Les espaces Agent, Organisation et Administration sont des destinations protégées en préparation. Les dashboards, le portail client et la souscription restent dans B4 à B8.

## Audit des contrats

Contrats croisés avec OpenAPI local, les contrôleurs, schémas, services et le [registre API](api-contracts.md). Aucun changement backend.

| Contrat | Entrée et sortie utilisées | Contrôles |
| --- | --- | --- |
| POST /auth/login | Formulaire OAuth2 `username` (e-mail), `password`. 200 `access_token` et `token_type`. | 401 identifiants ou compte inactif, 429 limite, 503 si contrôle indisponible. |
| GET /users/{user_id} | JWT, profil `id`, `full_name`, `email`, `is_active`. | Identité vérifiée par le serveur et comparée au sujet du JWT. Le DTO ne contient pas le rôle plateforme. |
| GET /admin/memberships | JWT, filtre sur le sujet, limite 1. | Succès sur endpoint réservé au Platform Admin. 403 signifie absence de ce privilège. Les items ne sont ni affichés ni conservés. |
| GET /organizations/ | JWT, `skip` et `limit`. | Organisations actives et accessibles au compte ordinaire, avec projection des suspensions. |
| GET /organizations/{organization_id}/members/{user_id} | JWT, rôle et états de l’adhésion du compte. | Périmètre et caractère opérationnel vérifiés par le backend. 403/404 excluent l’organisation de la sélection. |
| POST /organization-requests/visitor | `full_name`, `personal_email`, `password`, `name`, `email`, `organization_type`, `description`. | 202 avec accusé générique, 409/422/429 selon le cas. Aucune activation ou connexion automatique. |
| POST /organization-requests/ | JWT, champs d’organisation seuls. | 201. Le mot de passe du compte connecté n’est pas requis. |
| POST /invitations/accept | JWT et `token`. | 200, le serveur contrôle l’adresse du compte connecté. |
| POST /invitations/register | `token`, `full_name`, `password`. | 201. L’adresse est issue de l’invitation. Un compte existant ne peut pas être recréé. |
| POST /invitations/reactivate | `token` et mot de passe actuel. | 200 pour les comptes éligibles. Une désactivation administrative, un Platform Admin ou un mauvais mot de passe ne permettent pas ce parcours. |

Le service d’invitation verrouille l’organisation et l’invitation, vérifie état et échéance, puis traite l’adhésion et les quotas. Les trois opérations peuvent notamment rejeter une invitation invalide, révoquée, utilisée ou expirée. Le statut 410 reçoit une indication d’expiration. Les retours non structurés 400/403/409 restent regroupés dans un message d’action générique. Le backend ne fournit pas de prévisualisation publique d’une invitation, de rôle ou d’organisation à afficher avant vérification. L’écran propose donc les trois parcours avec une validation définitive au POST. La distinction `owner`, `admin`, `member` est préservée. Agent est le libellé d’interface de `member`.

## Session et sécurité

L’authentification garde un access token, le profil et le contexte en mémoire dans Zustand. Le JWT est décodé uniquement pour orienter la lecture du profil et connaître l’expiration. La vérification du jeton, d’auth_version et des autorisations appartient à FastAPI. Le rôle plateforme est confirmé par une lecture réservée. Les rôles d’organisation proviennent de l’adhésion. Pour les comptes plateforme, seul l’espace plateforme est proposé pendant B3.

Les services réutilisent Axios et ajoutent le Bearer uniquement aux appels internes qui le requièrent. Les données de session ne sont pas mises en cache par TanStack Query. La déconnexion et le changement d’organisation annulent les requêtes privées associées et vident la famille de cache `private`. La déconnexion n’est pas une révocation serveur. Il n’existe pas de refresh, de logout ou de profil `/auth/me` dédié. Une actualisation efface la session et peut nécessiter une nouvelle connexion. Une évolution avec cookie HttpOnly et rotation nécessiterait une décision backend séparée.

Le lien e-mail existant `/accept-invitation?token=…` est conservé. Le paramètre est retiré par `history.replaceState` lors de l’initialisation du routeur puis gardé uniquement en mémoire jusqu’au succès ou à l’abandon. Le HTML applique `no-referrer`. En déploiement, configurer aussi l’en-tête HTTP `Referrer-Policy: no-referrer` et exclure la query string des journaux d’accès de cette route. La requête HTTP initiale contient le paramètre avant que JavaScript puisse le retirer.

## Architecture et routes

Le layout et les écrans différés vivent dans `frontend/src/features/auth/`. Les formulaires réutilisent React Hook Form, Zod et les composants B1. Les services résident sous `services/api` et le store dans `stores/authStore.ts`. Les textes utilisent le namespace `auth` FR/EN. Le panneau marque réutilise le SVG statique du robot et les sélecteurs B1. Sur mobile, l’illustration latérale est masquée et les formulaires restent accessibles.

- `/login` et `/join` sont raccordées à la Landing Page. `/join/success` requiert une soumission acceptée dans l’onglet courant.
- `/accept-invitation`, `/invitation/register`, `/invitation/reactivate` et `/invitation/success` forment le parcours invitation. L’inscription et la réactivation utilisent uniquement le contexte mémoire.
- `/select-organization` présente les organisations accessibles, sélectionne l’unique organisation si disponible et traite l’état vide. Une sélection explicite relit l’adhésion avant navigation.
- `/agent`, `/organization`, `/admin` sont protégées. `/403` et `/session-expired` offrent des sorties explicites. Aucune URL de retour arbitraire n’est consommée.

Le support, Free et Pro côté souscription, les dashboards et les opérations administratives de suivi des demandes restent reportés. Les CTA d’inscription et de connexion sont actifs. Le parcours de demandes pour un compte déjà connecté est préservé.

## Validation

La lecture réelle d’OpenAPI FastAPI est passée. Aucun test réel n’a créé de compte, de demande, d’adhésion ni de session avec un compte existant. Les parcours d’écriture et les mails réels restent à recetter sur une cible isolée préalablement vérifiée.

La lecture de profil sans JWT a également renvoyé 401 sur FastAPI et via Vite. Les identités, jetons et réponses de la campagne navigateur étaient fictifs. Elle a exercé la connexion, les erreurs 401 et 503, l’affichage du mot de passe, les rôles Agent, Owner et Platform Admin, la sélection d’organisation, l’état vide, l’actualisation, l’expiration et la déconnexion. Elle a couvert le formulaire en trois étapes, son erreur API et la confirmation, les trois parcours d’invitation, le nettoyage de l’URL et les refus simulés. Deux conflits de redirection ont été corrigés, lors de la déconnexion et lors de la transition vers la confirmation d’invitation.

La matrice connexion couvre 28 combinaisons à 320, 390, 768, 1024, 1366, 1440 et 1920 px en FR/EN et clair/sombre, sans débordement ni chargement du module HeroScene. Les écrans réutilisent les préférences Light/Dark/System B1. Les captures de recette montrent des identités fictives et excluent les mots de passe et jetons. Elles résident sous `frontend/node_modules/.cache/b3-validation/` et sont ignorées par Git. La recette visuelle ne remplace pas un audit d’accessibilité complet ou une campagne multi-navigateurs.

Les contrôles lint, build, dépendances et diff ont réussi. La parité est de 73 clés auth et 435 au total, paramètres compris. Le build conserve l’avertissement Vite lié au chunk différé HeroScene. L’entrée est passée de 470,04 à 482,30 kB minifiés et de 149,48 à 152,77 kB gzip. HeroScene reste à 926,06 kB minifiés et 244,72 kB gzip. Les chunks de route ont été redistribués par Vite. La comparaison des tailles de fichier isolées ne représente pas un poids réseau total.

| Étape | Résultat |
| --- | --- |
| B3.1 | Contrats vérifiés dans les sources et OpenAPI local. |
| B3.2 | Layout partagé, panneaux responsive, logo et illustration SVG. |
| B3.3 | Connexion OAuth2, validation et erreurs génériques. |
| B3.4 | Demande visiteur en trois étapes et demande authentifiée distincte. |
| B3.5 | Confirmation conditionnée à une soumission acceptée. |
| B3.6 | Lien e-mail compatible, acceptation et reprise après connexion. |
| B3.7 | Inscription et réactivation conditionnées par le serveur. |
| B3.8 | Sélection de l’organisation et du rôle depuis l’API. |
| B3.9 | Session mémoire et nettoyage du contexte privé. |
| B3.10 | Guards, destinations protégées, 403 et expiration. |
| B3.11 | Liens Join et Sign in raccordés à B2. |
| B3.12 | Recette simulée Chrome, contrôles techniques et vérifications réelles non mutantes. Recette réelle des écritures en attente. |

Les fichiers B3 sont regroupés sous `features/auth`, `services/api/auth.ts`, `services/api/onboarding.ts`, `stores/authStore.ts` et les deux `auth.json`. Les intégrations concernent le routeur, le registre des langues, les CTA de la Landing Page, `index.html`, le README frontend et ce rapport. Le déploiement des liens e-mail et la validation fonctionnelle finale restent à vérifier sur une pile isolée. Message de commit proposé après validation.

```text
feat(frontend): add B3 authentication and organization onboarding
```

## B3.13 — Finitions UI et recette isolée

Sur desktop le panneau de connexion se centre dans l’espace disponible entre l’en-tête et le pied de page. Le layout suit la hauteur dynamique du viewport et laisse les formulaires longs défiler naturellement. Le robot SVG et les trois cartes décoratives réutilisent les accents B2. Le flottement CSS respecte le mouvement réduit. Aucun moteur 3D n’est importé.

Les champs B3 utilisent des pictogrammes, des exemples FR/EN et un contrôle intégré de visibilité des mots de passe. Join ajoute un stepper non interactif, un compteur de description fondé sur la limite de 2 000 caractères et deux résumés modifiables qui excluent le mot de passe. Les membres connectés gardent le formulaire séparé sans collecte de mot de passe. Les primitives B1 et la Landing Page sont préservées.

### Isolation de la recette

Le projet Compose utilise un nom unique et des volumes neufs, avec les services db, Redis et Mailpit seulement. PostgreSQL expose `127.0.0.1:55432`, Redis `127.0.0.1:16379`, SMTP `127.0.0.1:11025` et Mailpit HTTP `127.0.0.1:18025`. Le runner vérifie les mappings Compose, l’URL SQLAlchemy, l’identité renvoyée par PostgreSQL et l’absence de tables avant l’amorçage. Il contrôle ensuite la révision `e6a1c72d904b`, Redis et la boîte Mailpit vide avant l’injection des identités fictives. Les variables de recette sont éphémères et le chargement dotenv est désactivé. Le runner arrête uniquement ses trois services et conserve les volumes.

Les appels API réels utilisent le routeur FastAPI et ses services sur PostgreSQL isolé. Le poller A5 réel remet les messages à Mailpit sans serveur SMTP externe. La recette navigateur réelle utilise une instance Uvicorn temporaire sur `127.0.0.1:8193` et un serveur frontal local sur `5193` qui transmet `/api` à cette instance. Les liens d’invitation sont lus en mémoire et leurs tokens sont exclus des sorties et des captures.

La session reste en mémoire. Une actualisation efface le contexte et nécessite une nouvelle connexion. La déconnexion locale n’effectue aucune révocation du JWT côté serveur. Aucun refresh token n’a été ajouté.

### Résultats de la recette réelle

Projet final `helpdesk-ia-b313-3e9107a9eb5a`. Les 17 migrations ont installé la révision attendue sur la seule base de recette. PostgreSQL a confirmé `helpdesk_ia_test`, le compte de recette et le port serveur interne. Aucun compte ou service principal n’a été modifié.

| Périmètre | Résultat |
| --- | --- |
| API réelle et PostgreSQL | Connexion valide, identifiants invalides et compte désactivé. Profil autorisé, 401 et 403 distincts, jeton expiré, compte sans organisation. Demandes visiteur et authentifiée, approbation par Platform Admin et adhésion Owner. Aucune organisation ni compte créé avant approbation du parcours visiteur. |
| Invitations réelles | Lien reçu dans Mailpit, inscription, acceptation par le bon compte, refus du mauvais compte, réactivation autorisée et interdite, token invalide, expiration et rejeu. Rôles Owner, Admin et Member vérifiés, accès à une organisation non autorisée refusé. |
| Chrome et backend réel | Soumission depuis Join, choix d’une organisation pour un Owner multi-tenant, connexion d’un Admin, déconnexion locale et perte de session après actualisation. Ouverture d’un lien Mailpit, retrait de son paramètre et inscription. La demande en attente et le compte invité ont été confirmés en PostgreSQL. |
| Mailpit isolé | 12 courriels, dont accusés de réception, confirmations d’approbation et invitations. Le premier essai a relevé une assertion de sujet anglais inadéquate, les envois concernés du backend étant en français par défaut. La recette a été corrigée et relancée dans un projet neuf sans modifier le backend. |

Les scénarios d’expiration du JWT réel et du garde frontend ont été testés séparément, respectivement avec un JWT expiré soumis à FastAPI et un jeton à durée courte dans la recette simulée. Les caches privés et annulations ne font pas l’objet d’un test de charge concurrent. La recette ne change pas le format des liens d’invitation. La politique de journalisation des URL reste une exigence de déploiement.

### Résultats UI et contrôles techniques

- Chrome simulé a validé les parcours de connexion, Join, invitation, sélection et expiration. Les actions Modifier du résumé préservent les champs et relancent les validations. Aucun mot de passe dans le résumé.
- La matrice connexion a couvert 24 combinaisons FR/EN et clair/sombre à 320, 390, 768, 1024, 1366 et 1920 px, sans débordement ni chargement du moteur 3D. La connexion tient à 1366 × 768 sans défilement. Aucune exception applicative détectée. Les liens B2 Sign in et Join fonctionnent et le support reste indisponible.
- Lint, build, `npm ls --depth=0` et `git diff --check` réussis. Parité FR/EN sur 92 clés auth et 454 clés au total, paramètres compris. `git status --short` et `git diff --stat` ont été exécutés. Les caches, captures et scripts d’essai restent ignorés. Aucun fichier backend ni signature usuelle de secret parmi les candidats recensés.
- CSS AuthLayout à 2,23 kB minifiés et 0,95 kB gzip. Le chunk HeroScene différé reste à 926,06 kB minifiés et 244,72 kB gzip. L’avertissement Vite connu subsiste.
- Quatorze captures finales avec données fictives sous `frontend/node_modules/.cache/b313/`. Connexion claire, sombre et mobile, trois étapes Join, confirmation, invitations, sélection, 403 et expiration.

Les retouches B3.13 concernent `AuthLayout.tsx`, `AuthFields.tsx`, `LoginPage.tsx`, `JoinPage.tsx`, `auth.css`, les deux catalogues auth et ce rapport. La mission est prête pour validation visuelle et fonctionnelle finale. Aucun changement de contrat ni intervention backend n’est requis par la recette.
