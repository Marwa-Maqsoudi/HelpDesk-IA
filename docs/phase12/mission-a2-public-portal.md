# Phase 12A · A2 — Portail public et Clients externes

## Parcours et architecture

Le portail expose un annuaire actif par nom et une fiche par slug. L’interface B4 pourra utiliser le backend exclusivement via REST. Le Client ne crée ni compte User ni adhésion. Au dépôt, le serveur valide les données, prend le tenant du slug et enregistre uniquement un dépôt et un email en outbox. La vérification POST crée le ticket, le suivi et l’email de création sous le verrou de l’organisation et dans la transaction du seul compteur mensuel UTC existant.

Les nouvelles organisations et les anciennes apparaissent dans l’annuaire quand elles sont actives. Seul `public_description` est public. Le champ reste nul jusqu’à saisie explicite de l’Owner dans `PATCH /organizations/{organization_id}`. Les logos historiques restent conservés mais le DTO public ne publie que les clés gérées. Le logo d’organisation est distinct de l’identité visuelle HelpDesk IA.

## API livrée

| Méthode et chemin | Accès et contrat | Succès et principaux refus |
| --- | --- | --- |
| GET `/public/organizations` | Public. `q` filtre par nom, `limit` et `cursor` (dernier slug) paginent par slug | 200 page publique, 422 validation |
| GET `/public/organizations/{slug}` | Public. Slug actif. | 200 projection minimale, 404 uniforme |
| POST `/public/organizations/{slug}/tickets` | Public. `DepositRequest` et quota de requêtes | 202 accusé minimal, 404, 413, 422, 429, 503 |
| POST `/public/ticket-confirmations` | Jeton de confirmation dans le corps | 201 référence, 409 admission indisponible, 410 invalide/expiré/rejoué, 429, 503 |
| POST `/public/ticket-tracking/exchange` | Jeton de lien dans le corps | 200 session, 401, 429, 503 |
| GET `/public/ticket-tracking/current` | Requiert `Tracking-Session`. Aucun ID de ticket ou tenant dans le contrat | 200 état et événement créé, 401 |
| POST `/public/ticket-tracking/recovery` | `email` et `reference` | 202 uniforme, 422, 429, 503 |
| PUT `/organizations/{organization_id}/logo` | Owner opérationnel, multipart `file` | 200 DTO public, 403/404, 413, 422 |
| GET `/public/logos/{key}` | Logo actuellement associé à une organisation active | 200 PNG, 404 |
| POST `/tickets/?organization_id=…` | Signature JSON historique. JWT et adhésion opérationnelle obligatoires. Crée un dépôt soumis à confirmation | 202 accusé sans DTO interne, 401/403/404, autres refus du dépôt |
| GET `/tickets/?organization_id=…&unassigned=true` | Owner/Admin opérationnels, filtre les tickets sans affectation | 200 liste interne, 401/403/404 |

Dépôt et réponse.

```json
{"email":"client@example.org","subject":"Assistance","description":"Ma demande","locale":"en-GB"}
```

```json
{"message":"Si la demande est éligible, vous recevrez un email."}
```

Les domaines d’email sont validés par Pydantic sans preuve de livraison implicite, puis l’adresse est normalisée sans distinction de casse. Le nom est facultatif et un libellé neutre est stocké si absent, afin de satisfaire la contrainte historique. Les locales `FR`, `EN`, `fr-MA` et `en-GB` sont ramenées à `fr`/`en`. Les chaînes inconnues utilisent FR. Les champs non prévus sont rejetés. Le canal du ticket confirmé est fixé à `form`.

Confirmation et échange envoient chacun `{"token":"<jeton opaque>"}`. La confirmation renvoie `{"reference":"<référence opaque publique>"}`. L’échange renvoie `{"access_token":"<session opaque>","expires_in":900}` avec une durée réduite près de l’expiration du lien. Récupération utilise `{"email":"client@example.org","reference":"<référence publique>"}`. Une référence est un identifiant de support et ne permet seule aucun accès.

La projection de suivi contient la référence, l’organisation publique, le statut `received`, `in_progress` ou `closed`, la date UTC et l’unique événement réel de création. `published_response` reste nul pendant A2. La réponse interne et les éléments IA n’en font pas partie. A3 pourra définir les transitions publiques et la publication explicite.

## Admission et compatibilité

- La confirmation verrouille l’organisation puis le dépôt en relecture, appelle `TicketService.admit_ticket` et termine la transaction seulement après la création du suivi et de l’outbox. Une concurrence ou un rejeu du même dépôt est refusé. Un dépassement de quota produit `409 admission_unavailable` sans révéler la limite ou la consommation. Le jeton reste utilisable jusqu’à son échéance, puis un nouveau dépôt est nécessaire.
- L’Agent opérationnel le moins chargé est choisi comme auparavant. Sans Agent, le ticket confirmé a `assigned_to=NULL`, `status=pending` et consomme une place. Aucun job n’est soumis dans ce cas. Owner/Admin peuvent le retrouver et le réattribuer. La reprise automatique des traitements après attribution est laissée à A3. Pour un Agent disponible, la classification est déclenchée après commit lorsque Redis est configuré, comme dans le pipeline existant. Aucun job avant confirmation.
- `POST /tickets/` précédemment acceptait un visiteur, créait directement un ticket et répondait 201 avec `TicketResponse`. Le nouveau 202 exige un JWT et passe par le dépôt vérifié avec le même corps d’entrée. Le canal fourni n’est plus utilisé pour cette admission. Migrer les clients publics vers le nouveau chemin par slug et adapter les intégrations internes au 202 et à la confirmation. Les lectures, modifications et tickets historiques conservent leurs contrats internes. Le test de contournement couvre l’ancien chemin.
- Le changement réussi de mot de passe verrouille le compte avant l’actualisation et incrémente `auth_version`. Le client interne doit se reconnecter. Aucun refresh token n’est introduit.

## Jetons, envoi et limites

La confirmation est opaque, valable 30 minutes et à usage unique. Le lien de suivi est opaque et réutilisable 30 jours. Il ouvre une session séparée du JWT utilisateur, stockée par hash et valable jusqu’à 15 minutes. La session est liée à la version courante du lien, au ticket et, via la FK du ticket, au tenant. La récupération fait correspondre l’email vérifié et la référence, répond uniformément et impose au moins cinq minutes entre demandes pertinentes. Elle remplace le lien après SMTP réussi, ce qui invalide immédiatement les sessions de l’ancien lien. En cas d’échec SMTP, l’ancien lien conserve ses propres droits et son échéance.

L’outbox est insérée dans la transaction du dépôt, de la confirmation ou de la récupération. Elle conserve une clé unique de livraison et un nonce aléatoire, dont le jeton est dérivé par HMAC-SHA-256 sous une clé d’environnement indépendante. Le jeton brut n’est pas enregistré. Le poller existant traite les messages en FR/EN avec reprise bornée à cinq essais, purge du nonce après succès, échec terminal ou expiration. Un arrêt entre acceptation SMTP et commit peut donner un double envoi. Le lien utilise un fragment navigateur. B4 devra lire le fragment, l’effacer, effectuer le POST voulu et garder la session en mémoire. Les chemins de suivi sont servis avec `Cache-Control: no-store` et `Referrer-Policy: no-referrer`.

Les limites partagées Redis sont appliquées par IP ASGI et par action sur 60 secondes. Valeurs par défaut : login 12, dépôt 8, confirmation 20, échange 30, récupération 6. Elles sont configurables et échouent fermées en 503 si Redis est inaccessible. Utiliser un reverse proxy explicitement approuvé avec des sources proxy restreintes. Aucun en-tête de transfert client n’est lu directement. Les corps sensibles sont bornés à 32 Kio et le multipart logo a sa propre limite. En production, ajouter un plafond côté proxy, définir le seuil anti-spam selon l’usage et redacter les en-têtes de suivi et corps des requêtes.

Le logo est vérifié avec Pillow, limité en volume et en dimensions, réencodé en PNG sans métadonnées et stocké dans un répertoire dédié. SVG et animations sont refusés. Le nom est généré par le serveur. L’ancien logo est conservé sur disque à chaque remplacement. Les anciens champs `logo_url` n’acceptent plus de chaîne lors d’une écriture. Une purge de rétention des images et des dépôts reste une opération séparée et autorisée.

## Migration et configuration

Révision additive `a2189d70c415` après `c4f6501d0ab1`. Elle ajoute `public_description`, `managed_logo_key` et `portal_origin` nullables, puis `public_deposits`, `public_tracking`, `public_tracking_sessions` et `portal_mail`. FK, unicité des digests et références, unicité dépôt→ticket, index d’échéance et index de livraison cadrent le nouveau flux. Les anciennes lignes sont conservées et aucun lien ne leur est attribué. Les triggers et compteurs existants restent utilisés.

Déclarer une clé `PORTAL_TOKEN_KEY` aléatoire d’au moins 32 octets dans le déploiement, identique pour API et poller. La rotation brise la dérivation des emails en attente, qui devront être redemandés après expiration ou épuisement des essais. Régler `PORTAL_FRONTEND_URL` sur une origine HTTPS ou localhost en développement. Donner le même `PORTAL_LOGO_DIR` persistant aux instances API qui servent les logos, hors volume documentaire RAG. `PORTAL_LOGO_MAX_BYTES` vaut 2 Mio par défaut. Pillow est déclaré pour le réencodage, aucune installation n’a été lancée. Fournir Redis à l’API et Mailpit au poller de validation autorisé. Le service de maintenance des abonnements exécute aussi le poller du portail. Les routes navigateur `/support/confirm` et `/support/track` sont à fournir en B4.

```powershell
.venv/Scripts/python.exe -B -m alembic heads
.venv/Scripts/python.exe -B -m alembic upgrade c4f6501d0ab1:a2189d70c415 --sql
```

La migration est préparée pour validation sur une instance autorisée. PostgreSQL, Mailpit réel, Redis réel et les conteneurs n’ont pas été utilisés pendant A2.

## Dépendances et vérifications restantes

A3 gère les transitions, la publication, la reprise d’IA après attribution et la durabilité renforcée des jobs. A5 unifiera les outbox et templates HTML. B4 raccordera les écrans de dépôt, confirmation, suivi et récupération sans stockage durable de la session navigateur. La concurrence PostgreSQL, l’intégration réseau Redis et les emails Mailpit réels restent à valider sur l’environnement isolé autorisé. Aucun scénario n’exige une mutation de la base principale.

## Résultats et état Git

- 358 cas collectés. La suite ciblée a réussi 115 cas, avec 0 échec et 0 ignoré. 243 cas ne faisaient pas partie de cette exécution, notamment la suite PostgreSQL et le nouveau test de confirmation concurrente.
- Les nouveaux tests ciblés utilisent SQLite, mocks SMTP/Redis et images synthétiques. La concurrence est préparée dans `tests/test_subscription_concurrency.py` sous la protection préexistante de `helpdesk_ia_test`.
- Syntaxe Python et imports vérifiés, OpenAPI généré en mémoire avec 74 chemins, head Alembic confirmé et SQL hors ligne généré.
- `git diff --check` a terminé sans erreur de whitespace. Git signale la conversion LF/CRLF de certains fichiers. Aucune suppression. Aucun git add, commit ou push. Aucune modification de la base principale ni des conteneurs.

```powershell
.venv/Scripts/python.exe -B -m pytest -q --tb=short tests/test_public_portal.py tests/test_ticket_routes.py tests/test_tickets.py tests/test_user_service.py tests/test_organization_request_routes.py
.venv/Scripts/python.exe -B -m pytest --collect-only -q tests
git diff --check
git status --short
```

Sortie de `git status --short --untracked-files=all` sur `main` à partir de `463b421`. `M` indique un fichier modifié et `??` un fichier créé.

```text
 M .env.example
 M .gitignore
 M app/controllers/auth_controller.py
 M app/controllers/organization_controller.py
 M app/controllers/ticket_controller.py
 M app/main.py
 M app/models/__init__.py
 M app/models/organization.py
 M app/models/ticket.py
 M app/repositories/ticket_repository.py
 M app/schemas/organization.py
 M app/schemas/organization_request.py
 M app/services/organization_request_service.py
 M app/services/organization_service.py
 M app/services/subscription_maintenance.py
 M app/services/ticket_service.py
 M app/services/user_service.py
 M docs/phase12/api-contracts.md
 M requirements.txt
 M tests/test_organization_request_routes.py
 M tests/test_subscription_concurrency.py
 M tests/test_ticket_routes.py
 M tests/test_user_service.py
?? alembic/versions/a2189d70c415_public_portal.py
?? app/controllers/organization_logo_controller.py
?? app/controllers/public_portal_controller.py
?? app/core/portal_security.py
?? app/models/public_portal.py
?? app/schemas/public_portal.py
?? app/services/public_portal_mail.py
?? app/services/public_portal_service.py
?? docs/phase12/mission-a2-public-portal.md
?? tests/test_public_portal.py
```
