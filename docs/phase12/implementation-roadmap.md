# Phase 12A · A1 — Feuille de route proposée

Cette feuille de route conserve A2 à A6 et B1 à B9. Les P0 sont placés dans la mission qui expose la fonctionnalité concernée, avant la recette frontend correspondante. Les propositions ci-dessous demandent validation avant implémentation.

## Décisions à valider avant A2

| Décision | Proposition soumise à validation | Impact |
| --- | --- | --- |
| Vérifier l’adresse externe | Dépôt provisoire à durée courte. Envoyer un lien à usage unique. Après confirmation, créer le vrai ticket et consommer le quota dans une même transaction. Réponse initiale uniforme. | Évite quota consommé par un dépôt usurpé. Prévoir le cas quota atteint entre dépôt et confirmation. |
| Suivi et récupération | Jeton opaque à forte entropie, hash seul en base, lié au ticket et au tenant. Proposition initiale de vérification à 30 min et suivi à 30 jours. Échange POST depuis un fragment d’URL, purge de l’URL et pas de token en logs. Redélivrance par email, rotation et révocation. | Durées, rétention, réémission et comportement multi-appareils à trancher. |
| Aucun Agent disponible | Admettre un ticket vérifié sous quota avec affectation NULL, visible en file d’attente Admin/Owner. Conserver les tickets d’Agents suspendus et les faire apparaître dans une vue de régularisation avec réattribution explicite. | Évolution du refus actuel. Valider aussi la classification automatique tant que l’Agent manque. |
| Champs et visibilité annuaire | Nom, slug, type, description publique, logo géré. Afficher toutes les organisations actives. Adresse d’organisation, identifiant interne et données privées exclus par défaut. | Décider si la description existante est publiable et si une modification du slug doit conserver une redirection. |
| Historique externe | Visibilité par liste blanche, événements publics nommés et réponse finale publiée explicitement. Les historiques historiques restent internes jusqu’à décision. | Définir les statuts publics, événements communicables, archivage et réouverture. |
| Authentification navigateur | Même origine derrière proxy par défaut. Si origines séparées, CORS explicite. Accès court en mémoire et refresh rotatif par cookie sécurisé si validé. CSRF pour écritures utilisant des cookies. | Valider origine, durées de session et révocation multi-appareil avant B3. |
| Dépôt historique | Planifier une période de compatibilité documentée et retirer la projection interne pour le chemin publiquement accessible. Définir le traitement des intégrations historiques par canal. | Fixer la stratégie de migration cliente et éviter deux compteurs ou une admission contournable. |

À valider avant A3/A4/A6 également : visibilité des Agents sur les tickets non affectés et archives, graphe de statuts et initiateurs, publication/révision de réponse finale, format de l’éditeur enrichi, définitions des agrégats et des exports, durée de rétention des événements et journaux, droits du Super Admin quand il possède aussi une adhésion tenant. L’accès de plateforme seul ne confère aucun accès au contenu.

## A2 — Portail public et Clients externes · complexité haute

**Objectif.** Annuaire public, slug et dépôt vérifié, suivi et récupération sans compte.

- Réutiliser [Organization](../../app/models/organization.py), [Ticket](../../app/models/ticket.py), [TicketService.create_ticket](../../app/services/ticket_service.py), [SubscriptionService.consume_ticket](../../app/services/subscription_service.py) et [EmailService](../../app/services/email_service.py). Ajouter un contrôleur et des schémas publics isolés. Le service d’admission décide seul du tenant et du canal. La création et son compteur partagent la transaction. Les clients externes restent hors User.
- Préparer dépôts provisoires, jetons de suivi et d’échange, révocation et index d’expiration, outbox minimale de confirmation/récupération. Définir par défaut une projection de suivi sans proposition, fragments, auteur interne ni email. Utiliser une timeline minimale pour la création et brancher ensuite les événements publics A3.
- Corriger avant ouverture le DTO public du dépôt historique, les limites partagées de login/dépôt/récupération, les réponses uniformes, les tailles et la redaction. Traiter l’invalidation lors du changement de mot de passe avant B3. Proposer un upload de logo réencodé séparé des documents privés et protégé par le rôle Owner.
- **Acceptation.** Listing actif en liste blanche, slug inconnu inobservable hors 404 publique, ticket confirmé une seule fois, respect du quota à la dernière place en concurrence, token révoqué/expiré refusé, accès non transférable à un autre ticket/tenant. Tester historique compatible, absence d’Agent selon la décision et livraison de confirmation en environnement isolé.
- **Dépendances.** Décisions ci-dessus, A3 pour timeline enrichie, A5 pour unification du mail. B4 et le lien/QR de B6 dépendent de ce contrat.

## A3 — Tickets, historique et automatisation IA · complexité haute

**Objectif.** Politiques d’affectation cohérentes, Kanban et jobs avec états fiables.

- Auditer et adapter [ticket_controller](../../app/controllers/ticket_controller.py), [ticket_repository](../../app/repositories/ticket_repository.py), [ticket_answer_service](../../app/services/ticket_answer_service.py), [classification](../../app/services/ticket_classification_service.py) et [génération](../../app/services/ticket_generation_service.py). Introduire un contrôle commun par tenant, rôle et affectation appliqué aux listes, détails, statuts, RAG, réponses et routes historiques. Traiter en P0 la réponse manuelle héritée et les lectures/écritures trop larges.
- Ajouter les événements append-only pour création, statut, affectation, archivage et publication, avec visibilité explicite. Les changements et leur événement sont atomiques. Définir graphe et contrôle de version, état d’attente si Agent indisponible, et snapshots de sources privés. Projeter uniquement les événements approuvés vers A2.
- Aligner les délais HTTP/RQ, produire un registre durable des tentatives ou une outbox RQ, traiter retry, replay, déduplication et récupération d’états bloqués. Préserver contrôle d’éligibilité des sources et revue humaine après génération. Typage catégorie/intention langue non prise en charge, tri manuel FR au départ et évaluation indépendante avant tout modèle FR.
- **Acceptation.** Matrice de refus inter-agents et tenants, transition concurrente en 409 documenté, historique intègre, job répété sans double effet, redémarrage simulé, absence de publication IA automatique, texte enrichi assaini et compatibilité des anciennes réponses.
- **Dépendances.** Politique A2 pour non affectés/visibilité publique. Prérequis A4 pour mesures historiques et A5 pour événements. B5 et B6 consomment ces contrats.

## A4 — Statistiques, exports et reçus · complexité moyenne à haute

**Objectif.** Indicateurs selon le plan, métriques plateforme agrégées et documents d’export.

- Ajouter schemas et repositories d’agrégats à côté de [Ticket](../../app/models/ticket.py), [AnswerReview](../../app/models/ticket_answer.py), [MonthlyUsage et SimulatedPayment](../../app/models/subscription.py). Définir fenêtre UTC, cohortes, valeurs nulles et labels. Différencier stock courant, flux sur période et métriques historiques indisponibles.
- Exports CSV/PDF avec plan et rôle vérifiés, taille bornée et neutralisation des cellules de formule. Super Admin reçoit des agrégats uniquement. Reçu PDF d’un paiement simulé réussi, avec référence, montant MAD et mention académique. Si preuve immuable exigée, snapshot du libellé à la première émission.
- **Acceptation.** Tests avec réouverture, dénominateur nul, agent réattribué, organisation inactive, changement de plan, traversée tenant, formule CSV traitée et reçu d’échec refusé. Mesurer les requêtes avant ajout d’index.
- **Dépendances.** A3 pour historique fiable. B5/B6/B7 pour dashboards, B8 pour reçus.

## A5 — Notifications et emails bilingues · complexité haute

**Objectif.** Centre persistant et distribution auditable avec polling intelligent.

- Réutiliser [EmailService](../../app/services/email_service.py), la file [SubscriptionNotification](../../app/models/subscription.py) et son [poller](../../app/services/subscription_maintenance.py). Ajouter événement, destinataire, état lu, canal et tentative. Langue liée au destinataire interne ou au dépôt externe. Fallback FR/EN à fixer.
- Publier les événements après commit via file durable. Couvrir dépôt/statut/réponse autorisés pour Client, affectations/IA pour Agent, indexation pour Admin, invitations/quotas/paiement/échéance pour Owner et demandes/incidents/audit pour Super Admin. Templates HTML et alternative texte, liens privés minimaux. Clé événement × destinataire × canal, retries bornés et politique de rétention. SMTP peut redélivrer entre envoi et commit. Garder la file abonnement active pendant une transition avec déduplication et un seul émetteur par type.
- **Acceptation.** Notification lue/non lue, marquage unitaire et global idempotents, pagination cursor, polling adaptatif au focus, déduplication après redémarrage, reprises SMTP et invalidation du rappel à échéance modifiée. B9 gère les toasts et sons opt-in sans WebSocket principal.
- **Dépendances.** A2/A3 produisent événements publics et ticket. A6 publie incidents minimaux. B9 consomme le centre puis branche les parcours existants.

## A6 — Monitoring, audit et sécurité plateforme · complexité haute

**Objectif.** Administration techniquement observable et journalisée sans exposition de contenu privé.

- Ajouter sondes mises en cache pour API, PostgreSQL/pgvector, Redis, heartbeat RQ, état de chargement/disponibilité de MiniLM et modèles classification, Ollama, SMTP et heartbeat du poller. Les sondes usuelles évitent toute inférence, tout envoi d’email et toute lecture de contenu. Quatre états avec instant et code court. Conserver le [healthcheck public](../../app/main.py) minimal.
- Ajouter un journal append-only avec acteur, action, type/id ressource, org éventuelle, instant UTC, résultat et métadonnées en liste blanche. Brancher [demandes](../../app/services/organization_request_service.py), [membres](../../app/services/organization_member_service.py), [comptes](../../app/services/user_service.py), organisations et [abonnements](../../app/services/subscription_service.py). Corréler aux historiques existants, sans inventer des événements historiques absents.
- Compléter liste globale des adhésions et réactivation d’organisation sous règles à approuver. Vérifier que le privilège plateforme seul ne permet aucun accès au contenu de ticket, réponse ou document, ni mutation financière. Durcir la redaction et clarifier les politiques cumulées.
- **Acceptation.** Tests des quatre états, indisponibilité simulée sans blocage en chaîne, audit transactionnel, filtrage de secrets/PII, refus Super Admin inter-tenant et non-divulgation de contenu même par export. Phase 13 exécutera PostgreSQL/pgvector, migrations, RQ, SMTP et courses en pile isolée explicitement autorisée.
- **Dépendances.** P0 A2/A3 traités avant exposition. A4 pour stats plateforme, A5 pour incidents, B7 pour administration.

## Prévisions de migrations

Chaîne présente dans le code, de la base au head, sans lecture de la base active.

| Révision | Objet |
| --- | --- |
| b827a13532f3 | Organisations, comptes, membres et tickets initiaux |
| a7da4725fbf3 | Enrichissement ticket et suivi de traitement |
| a266991e2baf | Demandes d’organisation |
| ee0ae75a321f | Rôle plateforme global |
| 8216f9b6e11a | Invitations |
| 110886590e68 | Date du dernier envoi |
| 2eb8ad74c921 | Ancienne unicité de l’Agent opérationnel |
| 7cb29c162af1 | Inscription contrôlée, sécurité et version de session |
| 31c7ad519f24 | Documents et fragments vectoriels |
| 45ae43b73149 | État et provenance de classification |
| 5abdaab39a71 | Propositions, sources et révisions |
| c4f6501d0ab1 | Offres, paiements, compteurs, suspensions et triggers |

1. A2 étend de façon additive avec provenance nullable et tables externes. Index du hash, durée et lien ticket–tenant vérifié, idéalement FK composite après contrôle des données existantes. Laisser anciens tickets lisibles en interne. Aucun jeton rétroactif.
2. A3 ajoute événements, version de ticket et éventuellement référence de publication et enregistrements de tâches. La reprise peut créer un snapshot d’état explicitement daté comme reprise. Elle ne reconstitue ni transitions ni dates manquantes. Introduire contraintes après tests et nettoyage ciblé autorisé.
3. A4 privilégie requêtes agrégées. Indexer tenant/date/statut seulement après mesure. Conserver les références de paiement et choisir l’immutabilité du reçu avant un nouveau stockage.
4. A5 ajoute destinataires, lues, tentatives et préférences locales. Migrer la distribution en deux temps avec clé de déduplication. Conserver les clés uniques de notifications abonnement.
5. A6 ajoute audit minimal indexé par tenant/date, et heartbeat si nécessaire. Le backfill se limite aux événements prouvés et identifiés comme importés. Conserver les protections d’unicité Owner, adhésion et triggers abonnement.

Exiger sauvegarde restaurable, examen SQL hors ligne, migration et tests sur copie autorisée, puis fenêtre de déploiement validée. Ne pas supposer que la révision du dépôt est celle de la base active.

## Dépendances frontend et ordre recommandé

| Mission | Dépendances et livraison |
| --- | --- |
| B1 Design System | Contrat REST, erreurs, authentification et origines validés. React/TS/Vite, thèmes système/clair/sombre, FR/EN, responsive et réduction de mouvement. Références logo définitif nº2 à fournir. |
| B2 Landing | B1. React Three Fiber limité à la landing, fallback sans animation. |
| B3 Authentification | B1, P0 comptes A2, JWT et invitations. |
| B4 Portail externe | B1 + A2, événements A3 et distribution A5 selon le parcours. |
| B5 Agent | B3 + contrôle d’affectation A3, A4 pour dashboard et A5 pour notifications. |
| B6 Admin/Owner | B3 + A2 pour lien/QR/logo, A3/A4/A5, permissions tenant. Gestion RAG documentaire uniquement. |
| B7 Super Admin | B3 + A4/A6, puis A5 pour incidents et demandes. |
| B8 Abonnements | B3, contrats phase 11 et reçu A4. Carte fictive décorative. |
| B9 Intégration et notifications | A5, parcours B3 à B8 et recette. Polling de notification et Sonner. |

Ordre backend recommandé : A2 puis A3, A4, A5 et A6. B1 et B2 peuvent avancer après validation du contrat et des références. Les tests PostgreSQL de concurrence, le cloisonnement des contrats et les parcours email restent des portes de recette, sans validation A1 de leur fonctionnement réel.
