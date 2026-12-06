# HelpDesk IA · Clôture B1 — Architecture et Design System

Audit de clôture du 6 décembre 2026. Le socle frontend est prêt pour son premier commit. L’audit prend pour référence le backend au commit `62b68e4`, dont la validation précédente a établi 414 tests réussis, 17 migrations Alembic et 92 chemins OpenAPI. Le backend est décrit dans le [rapport de validation globale](backend-global-validation.md).

## Objectifs et étapes

B1 prépare les fondations réutilisables du frontend avant la Landing Page et les parcours métier. Il couvre l’environnement de développement, la structure du code, l’identité visuelle, le Design System, les préférences locales et la communication de base avec FastAPI.

| Étape | Résultat |
|---|---|
| B1.1 à B1.3 | Préparation de l’outillage Node/npm, initialisation du projet React–TypeScript–Vite et mise en place des dépendances du socle frontend. |
| B1.4 | Organisation de `src/`, alias `@/`, intégration Tailwind CSS v4, nettoyage de la démonstration Vite et page temporaire. |
| B1.5 | Six SVG de marque, composant Logo, favicon et galerie de variantes. |
| B1.6 | Design System, polices locales, tokens sémantiques, 19 primitives UI et 7 composants communs de présentation. |
| B1.7 | Préférences de thème persistantes, résolution du thème système et initialisation avant React. |
| B1.8 | Internationalisation FR/EN, anglais par défaut, libellés typés et formatage Intl. |
| B1.9 | Routage, proxy Vite, client Axios, normalisation des erreurs, QueryClient et sonde de santé publique. |
| B1.10 | Audit de clôture du frontend et du futur contenu du commit. |

## Stack installée

Versions relevées dans Node, le manifeste npm installé et la sortie de `npm ls --depth=0`.

| Famille | Versions |
|---|---|
| Exécution | Node.js 26.14.0, npm 11.21.3 |
| Application et compilation | React et React DOM 19.3.1, TypeScript 6.0.3, Vite 8.4.1, plugin React 6.3.1 |
| Styles et contrôle statique | Tailwind CSS et plugin Vite 4.3.5, ESLint 10.16.0, typescript-eslint 8.74.0 |
| Interface | shadcn/ui sous forme de composants locaux, Radix UI 1.8.2, Lucide React 1.87.0, Motion 15.0.1 |
| Variantes et classes | class-variance-authority 0.7.1, clsx 2.1.1, tailwind-merge 3.7.3 |
| Polices locales | Inter Variable et Plus Jakarta Sans Variable via Fontsource 5.3.0 |
| Navigation, données et état | React Router DOM 7.18.7, Axios 1.22.0, TanStack React Query 5.108.4, Zustand 5.1.0 |
| Traductions | i18next 27.2.11, react-i18next 18.0.3. Le détecteur 8.3.1 est installé et reste inactif. |
| Bibliothèques disponibles | React Hook Form 7.92.0, resolvers 7.0.12, Zod 4.6.7, Recharts 3.11.3, Sonner 2.0.8 |

Le manifeste et le lockfile concordent. Les versions exhaustives sont consignées dans [package-lock.json](../../frontend/package-lock.json).

## Architecture finale

- [Point d’entrée](../../frontend/src/main.tsx) et [App](../../frontend/src/App.tsx). Le point d’entrée attend les traductions avant le montage de React. App gère le cycle de vie de l’écoute système du thème et compose QueryClientProvider et RouterProvider.
- [Routes](../../frontend/src/routes/router.tsx), [layout](../../frontend/src/layouts/RootLayout.tsx) et [pages](../../frontend/src/pages). L’accueil temporaire est à `/`. Le layout et la galerie `/design-system` sont chargés à la demande. Les routes inconnues et les erreurs de navigation ont leurs écrans bilingues. Le layout accueille les préférences communes.
- [Primitives UI](../../frontend/src/components/ui), [composants communs](../../frontend/src/components/common) et [ressources de marque](../../frontend/src/assets/branding). La galerie s’appuie sur les primitives partagées. Les services et le cache restent hors des composants de présentation.
- [Services](../../frontend/src/services), [stores](../../frontend/src/stores), [types](../../frontend/src/types), [traductions](../../frontend/src/locales), [styles](../../frontend/src/styles) et [utilitaires](../../frontend/src/utils). L’alias `@/` est aligné entre Vite et TypeScript. Les dossiers réservés comme `features/` et `hooks/` sont matérialisés par des marqueurs Git.

L’inspection a confirmé le retrait des ressources de démonstration Vite. Les deux aperçus clair/sombre utilisent le même composant de démonstration. Aucun doublon nécessitant une refactorisation n’a été identifié.

## Identité visuelle et accessibilité

Les six SVG ont été contrôlés comme XML, avec un `viewBox`, des références internes résolues et sans image raster encapsulée. Les variantes validées sont intactes. Le composant Logo choisit la variante du thème effectif par défaut et accepte un thème explicite. Les 19 primitives et les 7 composants de présentation B1.6 restent disponibles, complétés par la marque, les sélecteurs et la sonde API des étapes suivantes.

Les [tokens Tailwind/CSS](../../frontend/src/styles/index.css) associent surfaces, textes, états et focus avec la palette officielle. Les aperçus ciblent des sous-arbres explicites et transmettent leur conteneur aux portails. Les contrôles Radix, les noms accessibles, les labels, le rôle de retour de chargement et les styles de focus ont été contrôlés dans le code. Les animations de démonstration et les transitions ciblées tiennent compte de la préférence de mouvement réduit.

## Préférences locales

- **Thème.** `light`, `dark` et `system` sont les choix disponibles sous `helpdesk-ia.theme`. Le système sert de défaut. Le bootstrap Vite applique `data-theme`, `.dark` et `color-scheme` avant React. Zustand reprend la même instance et l’écouteur système est nettoyé au démontage.
- **Langue.** Les six namespaces FR/EN contiennent **136 clés par langue** avec parité des paramètres interpolés. `helpdesk-ia.language` conserve uniquement le choix explicite. L’anglais est la langue initiale et de secours. La langue du navigateur ne décide pas de la langue de l’interface. `lang` est synchronisé et les valeurs de contrat FastAPI restent inchangées.
- **Indépendance.** Les deux préférences utilisent des clés distinctes. Le changement de langue n’écrit pas le thème, et le changement de thème ne modifie pas la langue. Les utilitaires Intl adaptent l’affichage sans changer la devise MAD ni imposer un fuseau métier.

## Fondations API et sécurité

Le [client Axios](../../frontend/src/services/api/client.ts) utilise `/api` par défaut, un timeout de 10 s, `Accept-Language` et le signal d’annulation fourni par TanStack Query. Vite retire le préfixe `/api` et vise `127.0.0.1:8000` par défaut. En production, le reverse proxy doit effectuer cette réécriture sur la même origine et garder les réponses API distinctes du fallback SPA.

Le [service de santé](../../frontend/src/services/api/health.ts) utilise le seul appel backend de la galerie, `GET /health`. Il exige la réponse contractuelle `{"status":"ok"}`. Le cache public est distinct des futures clés privées. Les retries des mutations sont désactivés. La normalisation traite les erreurs réseau, les délais, les annulations, les statuts HTTP et les détails structurés de validation, sans afficher les messages techniques bruts ni provoquer de redirection générale sur 401/403. Aucune persistance JWT et aucun mécanisme de refresh n’ont été trouvés dans le frontend.

## Résultats de clôture

### Vérifications exécutées pendant B1.10

| Vérification | Résultat |
|---|---|
| `npm run lint` | Réussi. |
| `npm run build` | Réussi avec TypeScript et Vite 8.4.1. |
| `npm ls --depth=0` | Réussi. Les six dépendances ajoutées pour B1.6 figurent dans l’arbre installé. |
| Traductions et préférences | 136 clés et paramètres concordants. En environnement JavaScript simulé, anglais initial et de secours, passage au français, persistance indépendante, trois modes de thème, suivi de la préférence système et retrait de l’écouteur vérifiés. |
| Candidats Git | Les **84 fichiers frontend** ont été lus, y compris les fichiers non suivis. L’analyse a contrôlé les chemins, le manifeste et son verrou, les espaces, les marqueurs de conflit et des motifs usuels de secrets. Aucun résultat suspect dans ce périmètre. |
| Exclusions Git | Les contrôles de règles couvrent dépendances, sorties de build, environnements locaux, caches, logs et fichiers propres à la machine. `.env.example` reste versionnable. Le README, les configurations, le code source, les traductions et les six SVG figurent parmi les candidats. |
| `git diff --check` et `git status --short --untracked-files=all` | Contrôles exécutés sans indexation. Le contrôle des fichiers non suivis a été fait séparément. |

Les tentatives finales en lecture seule n’ont pas reconfirmé les deux URL. L’accès direct à `127.0.0.1:8000/health` a été refusé et la lecture de `localhost:5173/api/health` a dépassé le délai de 4 s. Aucun service n’a été relancé pendant cet audit. Aucun écart de code justifiant une correction n’a été identifié.

### Simulations antérieures

B1.7 avait exécuté le bootstrap du thème issu du build dans un environnement simulé. B1.8 avait vérifié les traductions, le fallback et Intl en JavaScript. B1.9 avait confirmé, avec un faux serveur HTTP en amont, la réécriture du proxy, les routes SPA, les chargements différés, la langue envoyée par Axios, l’annulation et la normalisation des erreurs.

### Vérifications manuelles rapportées par l’utilisateur

- Base principale `localhost:5432/helpdesk_ia`, FastAPI sur le port 8000 et Vite sur le port 5173 lors de la recette.
- `GET http://127.0.0.1:8000/health` et `GET http://localhost:5173/api/health` avec `status=ok`.
- Checklist visuelle B1 validée sur **12 points sur 12**.
- PostgreSQL, Redis et Mailpit signalés healthy. Subscription Maintenance actif.
- Knowledge Worker redémarré avec succès et à l’écoute de `knowledge` et `ticket-ai`. Il était précédemment arrêté avec `ExitCode 255`, sans `OOMKilled` ni erreur applicative visible. La cause exacte reste indéterminée.

## Limites et préparation de B2

L’audit de clôture ne remplace ni un audit complet d’accessibilité ou de sécurité, ni une validation de production du reverse proxy. La sonde de la galerie confirme uniquement que l’endpoint public répond. Les tests backend n’ont pas été relancés et aucun service n’a été modifié. Les contrôles de navigation et de rendu en navigateur reposent sur la recette manuelle rapportée.

B2 remplacera l’accueil temporaire par la Landing Page et pourra réutiliser le layout, les logos, les tokens, les traductions et les composants. L’authentification, les routes protégées et les interfaces métier restent dans leurs phases prévues. Voir le [README du frontend](../../frontend/README.md).

**Conclusion.** B1 est prêt pour son commit officiel. Le frontend et ce rapport sont laissés hors index pour que l’utilisateur réalise lui-même le commit.
