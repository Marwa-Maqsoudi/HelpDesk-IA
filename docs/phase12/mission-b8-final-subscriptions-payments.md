# B8 — Abonnements et paiements simulés

Deux vues complètent le workspace Owner/Admin existant. Le parcours utilise le catalogue de plans, les projections d’abonnement et les opérations transactionnelles de la phase 11. L’audit a aussi vérifié les reçus A4, les notifications A5, le shell et la pagination B6, ainsi que les lectures de supervision B7.

## Avancement

| Étape | Livraison |
| --- | --- |
| B8.1 | Audit des modèles, routes de facturation, services, protections, tests et vues B6/B7 |
| B8.2 | Route Abonnement, offre effective, statut, échéance, jours restants et actions contextuelles |
| B8.3 | Quotas tickets, documents, administrateurs et agents avec seuils à 80 % et 100 % |
| B8.4 | Comparaison Free/Pro depuis GET /plans |
| B8.5 | Parcours de paiement académique avec commande, simulation et résultat serveur |
| B8.6 | Passage à Pro, renouvellement manuel, annulation et retrait de l’annulation |
| B8.7 | Expiration et sélection des ressources à conserver sous Free |
| B8.8 | Vue Paiements, agrégats serveur et historique filtrable par page |
| B8.9 | Détail, statut, identité d’organisation et copie de la référence |
| B8.10 | Téléchargement du reçu PDF existant pour un paiement réussi |
| B8.11 | Alertes de quotas et d’échéance, notifications transactionnelles intégrées à la boîte existante |
| B8.12 | Gardes Owner/Admin/Agent/Platform Admin et contrôle inter-organisations |
| B8.13 | Thèmes, FR/EN, tableau compact, sidebar et dialogues clavier |
| B8.14 | Suite backend globale et recette documentées ci-dessous |
| B8.15 | Rapport et captures pour revue visuelle |

## Interfaces et règles

- **/organization/subscription** présente les prix, les dates UTC et les quotas du serveur. Un Admin opérationnel consulte l’offre et ses quotas. Les actions et l’historique de gestion sont réservés à l’Owner. Le catalogue distingue les capacités de statistiques Free et Pro.
- **/organization/payments** est réservé à l’Owner dans le frontend. Les KPI portent sur toutes les transactions de sa période UTC, indépendamment des filtres d’opération, de référence et de statut du tableau. La période par défaut couvre 30 jours calendaires. Chaque page contient jusqu’à dix lignes. La requête récupère une ligne supplémentaire pour déterminer si Suivant est disponible.
- Une simulation transmet seulement le résultat choisi et une clé d’idempotence. La carte de démonstration est purement visuelle. Le résultat serveur et le rafraîchissement des lectures déterminent le passage à Pro. Les tentatives de statut incertain conservent leur clé pendant le parcours ouvert. Deux soumissions consécutives du formulaire sont verrouillées côté navigateur et le serveur reste responsable de l’idempotence.
- Le retrait de l’annulation laisse la date d’expiration inchangée. Pro se renouvelle manuellement. À échéance, le backend applique Free et ses projections de suspension. L’écran vérifie l’échéance quand il reste ouvert et affiche un avertissement à trois jours ou moins.
- Les sélections de conformité utilisent des noms, e-mails et titres existants. La pagination locale porte sur les collections complètes du contrat de conformité. Les mutations passent par les sélecteurs existants et le backend préserve l’Owner et les historiques. Les membres, documents et fragments restent soumis aux protections opérationnelles existantes.
- Le PDF est généré par FastAPI. Il utilise les valeurs financières historiques enregistrées. Le nom d’organisation est celui disponible au téléchargement, selon la limite déjà documentée en A4. Le navigateur enregistre le fichier renvoyé par l’API.

## Contrats

| Endpoint | Usage |
| --- | --- |
| GET /plans | Catalogue public, capacités, prix MAD et quotas |
| GET /organizations/{id}/subscription | Projection effective, échéance, annulation et nouveau champ additif can_renew |
| GET /organizations/{id}/subscription/usage | Quotas et états de dépassement |
| GET /organizations/{id}/subscription/history | Historique d’abonnement |
| POST /organizations/{id}/subscription/upgrade ou renew | Paiement simulé avec Idempotency-Key |
| POST /organizations/{id}/subscription/cancel ou resume | Gestion de l’annulation à échéance |
| GET /organizations/{id}/subscription/compliance | Ressources et état projeté |
| PUT /organizations/{id}/subscription/member-selection ou document-selection | Sélection persistée dans les limites métier |
| GET /organizations/{id}/subscription/payments | Filtres additifs search sur référence, operation, start et end. Status, limit et skip restent disponibles |
| GET /organizations/{id}/subscription/payments/summary | Nouvel agrégat Owner. Période obligatoire de 1 à 366 jours, début inclus et fin exclue en UTC. Montant réussi en MAD |
| GET /organizations/{id}/subscription/payments/{payment_id}/receipt | Reçu existant, soumis aux permissions et à l’appartenance de la transaction |

Can_renew utilise le même contrôle d’historique que le service de renouvellement. Les changements effectifs d’annulation ou de reprise créent une notification Owner atomique avec l’historique, avec une clé fondée sur son identifiant. Une répétition sans changement d’état ne crée pas de notification. Le reste du système de notification, les droits existants de supervision et le schéma PostgreSQL sont conservés. Aucune nouvelle migration.

## Fichiers

- Backend dans app/controllers/subscription_controller.py, app/schemas/subscription.py et app/services/subscription_service.py.
- Pages et composants dans frontend/src/features/billing. Intégration locale dans le routeur, le layout et l’API du workspace organisation. La boîte Agent/Owner/Admin réutilise des libellés et icônes pour les événements concernés.
- Traductions dans frontend/src/locales/{en,fr}/billing.json, organization.json, agent.json et déclaration dans resources.ts.
- Régression dans tests/test_subscriptions.py.

## Recette

La suite globale a appliqué les 17 migrations existantes à une base neuve helpdesk_ia_test sur 127.0.0.1:55432 avec Redis et Mailpit isolés. Résultat de la suite globale, **420 passed en 69,21 s**, code 0. Les tests couvrent notamment la concurrence PostgreSQL, les reçus A4 et les notifications. La première recette complémentaire a échoué car la fixture tentait d’insérer les ressources au-delà des quotas après la date d’expiration. La fixture a été corrigée pour ajouter d’abord les ressources sous Pro et ensuite projeter l’expiration.

La recette API PostgreSQL a confirmé le renouvellement, l’annulation et la reprise, le passage à Free, les trois catégories de conformité, les suspensions et la réactivation selon le backend. Elle a contrôlé les refus anonymes, Admin, Agent, Platform Admin et inter-organisations, la pagination 10/4, les agrégats, le reçu et les notifications.

## Limites

Les paiements sont exclusivement simulés. Aucune donnée bancaire n’est saisie ou transmise. Le renouvellement automatique et les remboursements sont hors contrat. L’idempotence côté interface est liée à la tentative en cours. Après rechargement complet, l’historique est la source de vérification du résultat. Les volumes de recette sont conservés. Les parcours et données de la base principale ainsi que le fichier .env ont été préservés. Aucun commit ni push.

Les tests ciblés de facturation, concurrence et rapports ont réussi avec **34 passed en 44,58 s**. Ils recouvrent la suite globale. Le contrôle du reçu PostgreSQL a confirmé le nom de l’organisation, le montant, la devise, la référence et le caractère académique. Une assertion temporaire a dû tenir compte du retour à la ligne de la référence UUID dans le PDF. Le générateur A4 n’a pas été modifié.

Lint, build, npm ls --all, contrôle des 1 344 clés et paramètres FR/EN sur 13 namespaces et git diff --check ont réussi. Le build charge à la demande Subscription (13,25 kB) et Payments (7,56 kB). L’avertissement Vite reste visible pour les bundles au-dessus de 500 kB. Git signale une conversion de fin de ligne sur le fichier de tests, sans erreur d’espacement.

Pour la revue visuelle sur le site habituel, FastAPI doit servir le code B8, dont /organizations/{id}/subscription/payments/summary. Si le processus en cours ne recharge pas les modules, le relancer avant de rouvrir la session Owner. Vite peut actualiser le frontend en développement. Un front statique doit servir le build B8.

### Chrome

La recette avec API et base réelles isolées a réussi pour Owner Free en Dark/EN, Owner Pro en Light/FR et Admin en System/FR. Elle a parcouru les largeurs 320, 390, 768, 1024, 1366 et 1920 px et la sidebar ouverte et réduite. Elle a vérifié les deux résultats de simulation, la double soumission du formulaire, l’annulation et la reprise, le filtre de statut avec retour à la page 1, le reset, les détails et le téléchargement de deux PDF. L’Admin a consulté l’offre et a été redirigé vers la page de refus en demandant la route Paiements dans sa session.

Les captures se trouvent dans frontend/node_modules/.cache/b8. Les journaux et rapports pytest sont dans le sous-dossier helpdesk-ia-b8-0d4d5b330945. Les paiements de cette recette sont des simulations exécutées et persistées par le vrai backend isolé.

La recette Chrome d’un Owner après expiration a aussi réussi. La sélection d’un document a été conservée entre deux pages, enregistrée et confirmée comme opérationnelle. La première tentative avait réutilisé deux fois la même date d’expiration dans les données temporaires, ce qui a déclenché la contrainte de déduplication existante. Le second test a utilisé deux dates distinctes. 20 captures et deux reçus téléchargés sont disponibles dans le cache local. Les services PostgreSQL, Redis et Mailpit de B8 ont été arrêtés après recette. B8 est livrée pour revue visuelle.

## B8.16 — Navigation des espaces authentifiés

Settings / Paramètres est accessible depuis le menu du profil en bas de la sidebar. Le lien a été retiré de la navigation principale Agent et de la navigation commune Owner/Admin. Le Super Admin suivait déjà cette convention. Les routes, permissions et écrans existants ont été conservés.

La recette Chrome avec quatre sessions réelles sur la pile isolée a confirmé l’ouverture du menu de profil au clavier et l’accès aux paramètres avec sidebar ouverte et réduite à 1366 px, ainsi que depuis le tiroir mobile à 390 px. Les sessions Agent et Super Admin ont été vérifiées en Dark/EN, Admin en Light/FR et Owner en System/FR. Les services de recette ont été arrêtés. Aucun changement backend, migration ou accès à la base principale pour cette correction.

Lint, build et git diff --check ont réussi. L’avertissement Vite de taille et l’avis Git de fin de ligne déjà documentés restent présents.
