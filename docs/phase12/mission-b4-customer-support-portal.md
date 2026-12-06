# Mission B4 — Portail public de support

B4 permet aux clients externes de choisir une organisation, déposer une demande, confirmer leur adresse, suivre un ticket et récupérer l’accès. Ces parcours ne requièrent pas de compte utilisateur. Le backend reste responsable de l’admission, de la portée du suivi et de la publication.

## Contrats effectivement utilisés

Sources [contrôleur du portail](../../app/controllers/public_portal_controller.py), [schémas](../../app/schemas/public_portal.py), [rapport A2](mission-a2-public-portal.md) et [workflow A3](mission-a3-ticket-workflow-ai-pipeline.md).

| API | Données et comportement |
| --- | --- |
| GET /public/organizations | Annuaire actif, recherche serveur `q`, pagination par `cursor` et `limit`, DTO public et `next_cursor`. |
| GET /public/organizations/{slug} | Nom, slug, type, description publique facultative et logo géré. Organisation indisponible en 404. |
| POST /public/organizations/{slug}/tickets | Adresse e-mail, sujet, description, nom facultatif et locale. 202 générique. Limites 255 pour le sujet, 8 000 pour la description et 150 pour le nom. Le dépôt ne crée pas un ticket et ne consomme pas le quota. |
| POST /public/ticket-confirmations | Jeton du fragment dans le corps. 201 avec référence publique, 409 si admission indisponible, 410 pour un lien invalide, expiré ou rejoué. |
| POST /public/ticket-tracking/exchange | Jeton du lien de suivi dans le corps. 200 avec session de suivi et durée de validité. 401 si lien invalide ou expiré. |
| GET /public/ticket-tracking/current | En-tête `Tracking-Session` exclusivement. Référence publique, organisation, statut, date de création, événements publics et instantané publié. |
| POST /public/ticket-tracking/recovery | E-mail et référence hexadécimale de 32 caractères. Accusé 202 générique. La livraison SMTP réussie active la rotation du lien. |

Le middleware borne les corps et envoie `Cache-Control: no-store` et `Referrer-Policy: no-referrer` pour les réponses publiques de données. Les actions protégées par Redis peuvent renvoyer 429 et 503. Aucun DTO public ne transporte sujet, description initiale, identité d’agent, date de modification générale, brouillon ou document privé. L’interface n’interprète pas `closed` comme une preuve de clôture interne. Elle affiche « Terminé » pour ce statut public, et « Ticket clôturé » uniquement pour un événement `closed`. La date de la dernière activité correspond au dernier événement public fourni.

## Architecture et navigation

Les routes différées B4 sont sous `/support`. Les slugs disposent d’une route canonique `/support/organizations/:slug` et d’un alias court `/support/:slug`. La route canonique évite une collision avec `submitted`, `recover`, `confirm` et `track`. L’annuaire conserve la navigation, la pagination et des états de chargement, de disponibilité, d’erreur et de liste vide. Le portail refuse les logos hors du chemin géré de l’API et utilise un pictogramme de repli.

Le layout réutilise le logo et le robot SVG officiels, les primitives B1, les sélecteurs persistants et les thèmes B2. Les formulaires sont validés avec React Hook Form et Zod. Les réponses réseau sont validées avec Zod. Les sections sont responsive, avec focus visible, labels, annonces d’état, retours adaptés et absence de chargement de Three.js. Les liens Get support de B2 sont actifs. La session B3 reste indépendante.

Le dépôt mène à un accusé conditionnel sans révéler l’éligibilité de l’adresse. Le visiteur confirme explicitement depuis le lien d’e-mail. La confirmation affiche la référence et indique que le lien de suivi arrive séparément. Le suivi reprend uniquement les événements publics. Le bouton d’actualisation déclenche une lecture explicite sans polling. Le contenu publié est rendu avec des nœuds React, des listes et des liens HTTPS sans identifiants, isolés du referrer. Aucun HTML brut.

## Sessions et secrets publics

Les liens backend `/support/confirm#token=…` et `/support/track#token=…` sont préservés. Le fragment est retiré avec `replaceState` avant le montage initial du routeur. Un changement de fragment sur place remplace la session et démonte l’ancienne vue. Les jetons de lien et de suivi restent en mémoire. Aucun JWT B3 n’est ajouté aux appels publics. Les erreurs de suivi ne passent pas par le traitement d’expiration B3.

Seuls les DTO d’annuaire et d’organisation sont mis en cache dans TanStack Query. L’échange et les données suivies restent dans un état local et annulable. La session expire selon la durée retournée par l’API. Une actualisation complète nécessite de rouvrir le lien d’origine ou d’utiliser la récupération. Le suivi ne connaît ni identifiant interne ni paramètre permettant de demander un autre ticket.

## Recette réelle isolée

Projet Docker `helpdesk-ia-b4-9379c1c66bbc`, volumes neufs, PostgreSQL `helpdesk_ia_test` sur 55432, Redis sur 16379, Mailpit SMTP/HTTP sur 11025/18025. Les mappings loopback, l’URL applicative, l’identité retournée par PostgreSQL et le schéma vide ont été vérifiés avant écriture. Les 17 migrations existantes ont installé `e6a1c72d904b` sur cette cible. Chrome a utilisé un frontal isolé sur 5194 et un Uvicorn isolé sur 8194. Les conteneurs de recette ont ensuite été arrêtés et les volumes conservés.

| Vérification | Résultat |
| --- | --- |
| Annuaire réel | Organisations actives seules, recherche et curseur, réponses 404 pour les slugs inconnus ou inactifs, DTO sans champs privés. |
| Dépôt et confirmation dans Chrome | Dépôt sans ticket ni consommation prématurée. Ouverture du lien Mailpit et confirmation explicite. Création du ticket, compteur mensuel à 1, rejet de l’expiration, du rejeu et du dépassement de quota. |
| Suivi dans Chrome | Accès depuis le lien réel, repli après actualisation, remplacement sur changement de lien et affichage de la réponse publiée. Chaque session lit uniquement son ticket. |
| Publication réelle | L’Agent affecté démarre, crée et valide une réponse manuelle par les endpoints métier et la publie avec révision attendue. Le portail ne voit rien avant publication. Après publication, le statut interne est `resolved` et la projection publique est `closed`. Aucun événement de clôture n’est présenté. |
| Récupération et sécurité | Accusé identique pour une demande réelle et inconnue, nouveau lien reçu, ancien lien et ancienne session refusés, nouveau lien valide, 429 après six récupérations sur une identité de test. Les réponses publiques ont bien les deux en-têtes restrictifs. |
| Mailpit | Huit courriels locaux, incluant confirmation, suivi, avis de publication et récupération. Aucun envoi externe. |
| Traitement IA | La confirmation avec Agent opérationnel crée réellement la demande durable de traitement. Aucun worker d’inférence, MiniLM ni Ollama lancé dans cette campagne. |

Cette recette distingue la publication manuelle du fonctionnement d’une inférence. Le retour 503 en panne Redis est documenté par le contrat et le middleware. La campagne réelle a exercé le limiteur sur Redis disponible, sans couper le service. Aucun changement backend ou de contrat n’a été nécessaire. Les essais d’amorçage sont restés confinés à la base de recette, sans mutation des services principaux.

## Fichiers et intégration

Les pages, le layout, les styles et la mémoire de lien se trouvent sous `frontend/src/features/support/`. Le client et les schémas publics sont dans `frontend/src/services/api/support.ts`, les libellés dans les deux fichiers `support.json`. Le routeur, le registre FR/EN, les CTA B2 et le README ont été adaptés. La capture et la recette locale restent sous `frontend/node_modules/.cache/b4/`, un dossier ignoré.

## Validation simulée et technique

Chrome a effectué 72 visites de pages dans la matrice annuaire, dépôt et récupération. Elle combine les six largeurs de 320 à 1920 px, les deux langues et les deux thèmes. Aucun débordement ou chargement de HeroScene détecté. Une passe fonctionnelle a testé la recherche vide, l’organisation indisponible, les champs invalides, le refus de confirmation, la réponse structurée avec suppression d’un lien non HTTPS et l’accusé de récupération neutre. Une session interne B3 active est restée valide après un 401 public, sans injection de son Bearer dans les appels de support. Aucune exception applicative relevée.

Lint, build, `npm ls --depth=0` et `git diff --check` réussis. Parité des clés et paramètres sur 84 clés du namespace support et 538 au total. Le lot compte 6 fichiers suivis modifiés et 10 nouveaux fichiers. Aucun fichier backend, cache, capture ou signature courante de secret parmi les candidats. Le catalogue interne B2 et les parcours B3 n’ont pas été remaniés.

| Chunk Vite | Minifié | Gzip |
| --- | ---: | ---: |
| Entrée | 495,33 kB | 156,04 kB |
| Annuaire | 6,89 kB | 2,70 kB |
| Formulaires | 8,40 kB | 2,80 kB |
| Suivi | 8,07 kB | 2,84 kB |
| CSS Support | 1,56 kB | 0,68 kB |
| HeroScene B2 différé | 926,06 kB | 244,72 kB |

Les poids sont ceux des chunks individuels. L’avertissement Vite existant demeure lié au module 3D B2. Le portail ne charge pas ce module.

Les captures montrent l’annuaire, la recherche vide, le formulaire desktop et mobile, les confirmations, le suivi en attente, en cours et publié, la récupération et le lien invalide. La composition reprend les maquettes, avec le robot officiel en SVG et uniquement les informations réellement exposées. Les captures utilisent des fixtures fictives.

B4 est prête à la validation finale. Le contrôle n’étend pas l’API publique au sujet ni au texte initial. Ces champs exigeraient une décision de contrat distincte. B5 n’a pas commencé. Message proposé après validation.

```text
feat(frontend): add B4 public customer support portal
```
