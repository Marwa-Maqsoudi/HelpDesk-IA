# Frontend HelpDesk IA

Le point d’entrée `src/main.tsx` affiche la galerie temporaire du Design System. L’alias `@/` pointe vers `src/` dans Vite et TypeScript. Tailwind CSS v4 est chargé dans `src/styles/index.css` et compilé par son plugin Vite.

## Structure

| Dossier sous `src/` | Responsabilité |
|---|---|
| `assets/branding/` | Logos et éléments de marque. |
| `components/ui/` | Primitives d’interface réutilisables. |
| `components/common/` | Composants partagés qui assemblent des primitives. |
| `features/` | Code organisé par fonctionnalité métier. |
| `layouts/` | Structures de page partagées. |
| `pages/` | Écrans associés aux routes. |
| `routes/` | Configuration de la navigation. |
| `services/` | Clients et appels aux services externes. |
| `hooks/` | Hooks React partagés. |
| `stores/` | État client partagé. |
| `types/` | Types utilisés par plusieurs modules. |
| `locales/fr/`, `locales/en/` | Ressources de traduction par langue. |
| `styles/` | Point d’entrée CSS et styles globaux. |
| `utils/` | Fonctions utilitaires partagées. |

Les `.gitkeep` réservent les dossiers qui attendent leur premier fichier. Supprimer chaque marqueur dès que son dossier contient du code ou des ressources.

## Commandes

Depuis `frontend/`, utiliser `npm ci` pour reproduire les versions de `package-lock.json`, puis `npm run dev` pour démarrer Vite. Les vérifications de la mission sont `npm run lint` et `npm run build`.

## Design System

`components.json` configure shadcn/ui pour TSX, Tailwind v4, les variables CSS et les alias existants. Les composants locaux suivent la convention d’import `@/components/ui/<composant>`. Ils utilisent Radix pour les contrôles interactifs, CVA pour les variantes et `cn` pour fusionner les classes Tailwind. Voir la [configuration Vite de shadcn/ui](https://ui.shadcn.com/docs/installation/vite) et le [format de components.json](https://ui.shadcn.com/docs/components-json).

### Tokens et thèmes

| Famille | Convention |
|---|---|
| Marque | `--brand-blue`, `--brand-purple`, `--brand-red`, `--brand-success`, `--brand-warning`. `bg-signature` applique le dégradé officiel et `bg-signature-action` utilise sa version assombrie pour du texte blanc. |
| Surfaces et texte | `background/foreground`, `card/card-foreground`, `popover/popover-foreground`, `muted/muted-foreground`. Associer chaque texte à sa surface. |
| Actions et états | `primary`, `secondary`, `accent`, `destructive` et leurs paires `-foreground`. Les états utilisent `info`, `success`, `warning`, `danger` avec les fonds `-soft`. Les badges comportent toujours un libellé. |
| Structure | `border` pour les séparations, `input` pour la limite des champs, `ring` pour le focus. Utiliser `rounded-sm/md/lg/xl`, `p-control`, `p-panel`, `py-section`, `shadow-panel` et `shadow-glow` selon le contexte. |
| Typographie | Inter Variable pour l’interface, Plus Jakarta Sans Variable pour les titres. Les deux familles sont servies localement via Fontsource. Les titres principaux utilisent une taille fluide et les mesures utilisent des chiffres tabulaires. |

### Préférence de thème

Le store Zustand `src/stores/themeStore.ts` expose `preference` (choix de l’utilisateur), `theme` (thème appliqué) et `setPreference`. Seule la préférence est enregistrée dans `localStorage` sous la clé `helpdesk-ia.theme`, sans appel API.

| Préférence | Résolution |
|---|---|
| `light` | Clair, indépendamment du système. |
| `dark` | Sombre, indépendamment du système. |
| `system` | Suit `prefers-color-scheme`. Valeur par défaut si le choix est absent, invalide ou illisible. |

Vite injecte un script synchrone en tête du document avant les feuilles de style et le module React. Il exécute la fabrique de `themeRuntime.ts` et initialise `data-theme`, la classe `.dark` et `color-scheme` sur `document.documentElement`. Zustand reprend cette instance pour partager la résolution, le stockage et la préférence initiale. L’écoute système est nettoyée au démontage. Une erreur d’écriture laisse le choix utilisable pour la session courante. Si une politique CSP interdit les scripts inline, autoriser ce script par nonce ou empreinte lors du déploiement.

```tsx
import { Logo } from '@/components/common/Logo'
import { ThemeSelector } from '@/components/common/ThemeSelector'
import { ThemeToggle } from '@/components/common/ThemeToggle'

<Logo />
<ThemeSelector />
<ThemeToggle />
<Logo variant="vertical" theme="dark" />
```

Le bouton compact bascule vers une préférence explicite opposée au thème effectif. Le sélecteur permet de revenir à `system`. Un sous-arbre peut fixer ses propres tokens avec `data-theme="light"` ou `data-theme="dark"`. Dans ce cas, passer son nœud à la prop `container` des contenus portalisés et choisir explicitement le thème du logo si besoin. Les portails standards vers `body` héritent du thème global. La galerie conserve deux aperçus indépendants. Les graphiques Recharts peuvent utiliser `stroke="var(--chart-1)"`, `fill="var(--chart-2)"`, `--chart-grid` et `--chart-axis`. Les transitions de thème se limitent aux surfaces marquées `theme-surface` et aux contrôles interactifs, avec respect de la préférence de mouvement réduit.

### Composants

- Primitives UI — Button, Input, Textarea, Label, Select, Checkbox, Switch, Card, Badge, Avatar, Separator, Tooltip, Dialog, DropdownMenu, Tabs, Table, Skeleton, Progress et Alert.
- Composants communs — StatusBadge, PriorityBadge, StatCard, LoadingSpinner, EmptyState, ErrorState et PageHeader. Logo demeure disponible avec ses variantes validées.

```tsx
import { PriorityBadge } from '@/components/common/PriorityBadge'
import { StatusBadge } from '@/components/common/StatusBadge'
import { Button } from '@/components/ui/button'

<Button variant="gradient">Créer un ticket</Button>
<StatusBadge status="in_progress" />
<PriorityBadge urgency="high" />
```

Les statuts de ticket sont `pending`, `in_progress`, `resolved` et `closed`. La priorité visuelle utilise le champ API `urgency`, avec `low`, `medium`, `high`, `critical` ou `null`. Une valeur nulle s’affiche comme « Non renseignée ». Le contrat source est [app/schemas/ticket.py](../app/schemas/ticket.py).

Associer les champs à un `Label` avec `id` et `htmlFor`. Donner un nom accessible aux contrôles iconographiques, un titre et une description aux dialogues et un nom aux barres de progression. Utiliser `focus-ring` pour les nouveaux éléments interactifs. Les transitions CSS et le spinner respectent `prefers-reduced-motion`. La démonstration Motion s’active sur demande et supprime les déplacements quand la réduction de mouvement est demandée.

## Internationalisation

`src/locales/i18n.ts` configure i18next et react-i18next avec les ressources locales de `resources.ts`. Le point d’entrée attend l’initialisation avant de monter React. L’anglais (`en`) est la langue de première visite et de secours. Le navigateur ne choisit jamais la langue. Une préférence absente, invalide, non prise en charge ou illisible donne `en`. Une valeur enregistrée comme `fr-FR` ou `en-US` est ramenée à sa langue de base.

`LanguageSelector` change la langue immédiatement. Le choix est enregistré dans `localStorage` sous `helpdesk-ia.language`, sans rechargement. En cas de stockage bloqué, il reste applicable à l’onglet courant. L’attribut `lang` du document suit i18next. Le thème utilise toujours sa propre préférence et sa propre clé.

| Namespace | Contenu |
|---|---|
| `common` | Libellés partagés et accessibilité. |
| `theme` | Noms et actions du sélecteur de thème. |
| `tickets` | Libellés d’affichage des statuts et priorités du contrat. |
| `validation` | Instructions ou messages de validation destinés à l’utilisateur. |
| `errors` | Messages d’erreur sûrs et traduisibles. |
| `design-system` | Galerie temporaire et données de démonstration. |

Ajouter chaque clé dans les deux JSON du namespace concerné. Les clés sont typées par la déclaration `i18next.d.ts`. Utiliser l’interpolation (`{{label}}`) et les formes `_one` et `_other` avec l’option `count`. Les composants partagés comme `PageHeader` et `EmptyState` reçoivent leurs titres et descriptions déjà localisés.

```tsx
const { t } = useTranslation('tickets')
const status: TicketStatus = 'in_progress'
const label = t(`status.${status}`)

const { t: gallery } = useTranslation('design-system')
const period = gallery('stats.period', { count: 30 })
```

Conserver les identifiants, les noms de champs et les valeurs d’enum tels que définis par FastAPI. Une future intégration API associera les codes effectivement documentés à des clés de `errors` ou de `validation`. Un code inconnu doit recevoir un message générique validé pour le parcours. Les détails techniques du serveur et les traces ne doivent pas être affichés.

`src/utils/format.ts` fournit `formatDateTime`, `formatNumber`, `formatPercentage` (ratio de 0 à 1) et `formatMad`. La langue règle la présentation uniquement. Pour les dates, transmettre un `Date` ou un timestamp en millisecondes et fournir `timeZone` si le parcours impose un fuseau. Sans option explicite, Intl utilise le fuseau de l’environnement. La devise de `formatMad` est toujours MAD.

```ts
const language = resolveLanguage(i18n.resolvedLanguage)
formatDateTime(timestamp, language, { dateStyle: 'medium', timeZone: 'UTC' })
formatNumber(1250.5, language)
formatPercentage(0.86, language)
formatMad(1250.5, language)
```

## API et navigation

### Contrat FastAPI audité

- **Santé et catalogue.** Les lectures publiques sont `GET /`, `GET /health`, `GET /plans` et `GET /plans/{code}`. La galerie utilise uniquement `GET /health`, qui renvoie `{"status":"ok"}` sans vérifier PostgreSQL, Redis, Ollama ou les workers. Voir [application FastAPI](../app/main.py) et [abonnements](../app/controllers/subscription_controller.py).
- **Portail.** `GET /public/organizations`, `GET /public/organizations/{slug}` et `GET /public/logos/{key}` sont publics. Les POST `/public/organizations/{slug}/tickets`, `/public/ticket-confirmations`, `/public/ticket-tracking/exchange` et `/public/ticket-tracking/recovery` appartiennent au workflow public. `GET /public/ticket-tracking/current` exige l’en-tête `Tracking-Session`. Le backend expose également la demande visiteur `POST /organization-requests/visitor` et les POST `/invitations/register` et `/invitations/reactivate`, dont l’accès dépend du jeton d’invitation. Voir [portail](../app/controllers/public_portal_controller.py) et [contrats API complets](../docs/phase12/api-contracts.md).
- **Authentification et rôles.** `POST /auth/login` utilise un formulaire OAuth2 (`username`, qui contient l’email, et `password`) et renvoie `access_token` et `token_type`. Les routes protégées utilisent le bearer JWT. Le suivi public relève d’une session distincte. Les rôles d’organisation sont `owner`, `admin` et `member` (Agent). Le rôle plateforme repose sur `is_platform_admin`. B3 traitera l’authentification et sa gestion du jeton. Ce client ne stocke pas de JWT et le contrat actuel n’expose pas de refresh token. Voir [login](../app/controllers/auth_controller.py) et [utilisateur courant](../app/controllers/user_controller.py).
- **Formats et pagination.** Les réponses sont généralement des objets, listes ou enveloppes JSON. Certains endpoints servent des fichiers. L’annuaire public accepte `cursor`, `limit` et `q` et renvoie `items` et `next_cursor` (slug ou `null`). Les notifications et adhésions d’administration ont un curseur numérique. Le journal d’audit a un curseur opaque. Plusieurs listes de tickets et d’abonnement utilisent `skip` et `limit`. Suivre le contrat de chaque endpoint. Voir [portail](../app/controllers/public_portal_controller.py), [notifications](../app/controllers/notification_controller.py) et [administration](../app/controllers/admin_controller.py).

### Environnement et démarrage

`frontend/.env.example` documente `VITE_API_BASE_URL=/api` (publique) et `API_PROXY_TARGET=http://127.0.0.1:8000` (Vite uniquement). Pour une surcharge locale, copier l’exemple dans `frontend/.env.local`, ignoré par Git. Ne placer aucun secret dans les variables `VITE_*`.

Depuis la racine, pour un environnement backend déjà configuré, utiliser `.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. Dans un second terminal, depuis `frontend/`, exécuter `npm ci` si nécessaire, puis `npm run dev`.

FastAPI n’installe pas de middleware CORS et ses chemins n’ont pas de préfixe `/api`. En développement, Vite transmet `/api/health` vers `/health`, en conservant la query string. En production, configurer un reverse proxy same-origin qui retire le même préfixe. Les routes UI profondes doivent servir `index.html`, tandis que les erreurs API doivent conserver leurs statuts et leurs corps. Le serveur de développement Vite ne fournit pas cette configuration au déploiement.

### Axios et erreurs

Le client partagé transmet `Accept-Language`, borne la requête à 10 secondes et accepte `AbortSignal`. Axios choisit le type de contenu selon le corps. Pour un envoi de fichiers, transmettre un `FormData` sans imposer manuellement son en-tête multipart. Pour un téléchargement, choisir `responseType: 'blob'` sur la requête concernée. Les futurs en-têtes d’authentification devront être fournis pour les opérations autorisées. Aucun retry de mutation ni redirection globale sur 401/403.

```ts
import { checkHealth } from '@/services/api/health'

const controller = new AbortController()
const result = await checkHealth(controller.signal)
```

FastAPI renvoie notamment `detail` sous forme de texte, d’objet métier avec `code` et `message`, ou de liste 422 avec `loc`, `msg` et `type`. `normalizeApiError` conserve le statut, le code structuré et les emplacements/types de validation utilisables. Il écarte les messages bruts et le payload. Les libellés génériques viennent de `errors.api`. Les messages de validation destinés à l’utilisateur viennent de `validation`. Associer les futurs codes métier aux parcours concernés et traiter les annulations sans notification intrusive.

### TanStack Query et routes

Le `QueryClient` partagé conserve les résultats frais pendant 30 s et retire les entrées inactives après 5 min. Les retries et le rafraîchissement au focus sont désactivés par défaut. La galerie propose un bouton de relance explicite. Aucun polling global.

Construire les clés par fonctionnalité, avec une portée publique ou avec l’identité utilisateur et le tenant, puis les filtres. Exemple pour la sonde publique : `['health', 'public']`. Lors d’une déconnexion ou d’un changement de contexte, les futures fonctionnalités devront annuler les requêtes privées et purger leurs entrées de cache. Inclure la langue dans une clé uniquement si la réponse backend varie selon la langue.

Le routeur central est dans `src/routes/router.tsx` et `RootLayout` héberge la navigation et les préférences d’interface. `/` charge la Landing Page B2 à la demande depuis `src/features/landing/`. `/design-system` charge séparément la galerie. Le wildcard affiche une page 404 et la limite d’erreur traite les erreurs de navigation.

La Landing Page lit le catalogue via `GET /api/plans`, transmis à FastAPI sous `/plans` par le proxy Vite en développement. Avec les deux services déjà démarrés, `Invoke-RestMethod http://localhost:5173/api/plans` permet de vérifier le catalogue utilisé. Le [rapport B2](../docs/phase12/mission-b2-landing-page.md) décrit le rendu 3D, le repli SVG et la recette de la Landing Page.

B3 raccorde la connexion, les demandes d’organisation et les invitations. La session reste en mémoire et une actualisation nécessite une nouvelle connexion. Le [rapport B3](../docs/phase12/mission-b3-authentication.md) décrit les contrats, les routes et les précautions de déploiement du lien d’invitation.

B4 ouvre le portail public sur `/support`. Le suivi d’un ticket repose sur le lien reçu par e-mail et reste indépendant de la session B3. Après actualisation, rouvrez le lien de suivi. La souscription reste réservée à sa mission. Le [rapport B4](../docs/phase12/mission-b4-customer-support-portal.md) décrit les routes, les données publiques et la recette isolée.

B5 ouvre l’espace Agent sur `/agent` après connexion et vérification de l’adhésion. La session B3 reste en mémoire. L’espace regroupe le tableau de bord, les tickets affectés, le Copilote, les connaissances, l’activité, les notifications et les paramètres. Le [rapport B5](../docs/phase12/mission-b5-agent-workspace-ai-copilot.md) décrit les contrats, la gestion de la version métier et la recette isolée.

B6 ouvre l’espace organisation sur `/organization` pour les Owners et les Admins. Le [rapport B6](../docs/phase12/mission-b6-owner-admin-workspace.md) précise les permissions, les contrats, les limites Free/Pro et les résultats de la recette isolée.

### Pagination des futurs espaces B7 à B9

Limiter les tableaux métier et listes de notifications à dix entrées par page. Réutiliser le composant Pager avec Précédent et Suivant visibles, y compris lorsqu’une page unique désactive les deux commandes. Garder les curseurs ou l’offset du serveur. Pour les réponses sans total, afficher uniquement la page courante et le nombre de lignes. Utiliser des numéros directs et une plage sur un total connu. Repartir de la première page après un changement de filtre. Les aperçus du Dashboard gardent leurs limites actuelles.
