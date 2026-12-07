# B9 — Notifications et intégration de l’expérience frontend

B9 consolide les retours utilisateur dans les espaces Agent, Admin, Owner et Platform Admin. Elle réutilise les routes de notification A5, les protections des tickets A3, la navigation B8.16 et le composant de pagination B6.24.

## Avancement B9.1 à B9.12

| Étape | Réalisation |
| --- | --- |
| B9.1 | Audit des audiences, des notifications persistantes, de SMTP, des files RQ et des composants frontend |
| B9.2 | Centre de notifications commun, cartes, regroupement, filtres, lecture et pagination |
| B9.3 | Cloche avec aperçu, lecture, accès au centre et compteur partagé |
| B9.4 | Retours Sonner après mutations confirmées, traitement des erreurs et refus |
| B9.5 | Modèle multipart commun avec logo intégré et couleurs officielles |
| B9.6 | États réels du pipeline et rappel de la validation humaine via les parcours existants |
| B9.7 | Préférences locales de confirmations, son et réduction des animations |
| B9.8 | Skeletons structurés pour les principaux chargements |
| B9.9 | États vides et erreurs contextualisés avec possibilité de réessayer une lecture pertinente |
| B9.10 | Préservation de la navigation profil, des aperçus Dashboard et de la pagination métier |
| B9.11 | Recette backend, Mailpit, worker et navigateur détaillée ci-dessous |
| B9.12 | Rapport et livraison pour la revue visuelle utilisateur |

## Architecture des notifications

- Le shell charge la première page de dix pour chaque scope applicable au compte et au tenant. Le centre réutilise ces clés pour ses premières pages. La cloche affiche au plus cinq notifications au total, avec horodatage et action de lecture.
- Les scopes organisation et personnel restent distincts. La plateforme a son propre scope. Les clés privées incluent l’utilisateur et l’organisation active. Les opérations de lecture invalident les clés de notification de l’utilisateur. Le compteur est partagé entre cloche, sidebar et centre. Une erreur de lecture ne devient pas un faux compteur à zéro.
- La première page est interrogée toutes les huit secondes avec TanStack Query pendant que l’onglet est actif. Le polling d’arrière-plan est désactivé. Le retour au premier plan rafraîchit la lecture. Les pages suivantes conservent le curseur serveur et le maximum de dix notifications.
- Les liens de tickets utilisent le sujet récupéré par la route de détail autorisée. Les liens Knowledge, abonnement, paiements, demandes et monitoring suivent l’espace et les droits existants. La plateforme ne charge aucun ticket tenant pour résoudre un libellé.
- Les toasts de succès proviennent des mutations confirmées. Une réussite de mise en file IA ou d’envoi de document est libellée comme telle. Le polling ne rejoue pas de toasts historiques. Les paiements conservent leur traitement idempotent B8.
- Le son est désactivé par défaut. Il requiert une interaction navigateur et ne joue qu’à l’arrivée de nouvelles notifications non lues après établissement d’un premier état. Les options locales n’affectent ni les e-mails transactionnels ni les préférences d’un autre appareil.

## Matrice des événements et canaux

| Événement | Destinataire et canal |
| --- | --- |
| Confirmation d’adresse, création du lien de suivi, récupération | Client vérifié, e-mail via la file du portail avec lien à durée bornée et locale du portail |
| Réponse publiée, réouverture autorisée | Client suivi, e-mail d’information via la file des événements client, avec accès au portail et sans brouillon |
| Confirmation, affectation, réaffectation et désaffectation | Notifications internes aux destinataires réellement autorisés selon le rôle et le ticket |
| Classification, recherche et génération intermédiaires | État réel du ticket dans le copilote, sans e-mail ni notification à chaque étape |
| Brouillon disponible ou échec de traitement | Notification interne de l’audience du ticket. Validation et publication restent distinctes et humaines |
| Invitation et renvoi | E-mail au destinataire et notifications internes prévues par les règles de l’organisation |
| Demande d’organisation et décision | E-mail au demandeur. Notifications personnelles ou plateforme selon l’événement |
| Documents et adhésions | Notifications internes aux rôles prévus. Une réception de document ne confirme pas l’indexation |
| Paiement, Pro, expiration et rappels | Notifications Owner et e-mails de facturation déjà prévus. Mention de simulation académique |
| Annulation, reprise et seuils de quota | Notifications internes existantes aux audiences autorisées |
| Incidents ouverts/résolus et changements de plateforme | Notifications plateforme. Les sondes ne génèrent pas d’e-mails par défaut |

Les dispatchers, les reprises et la confidentialité des liens sont inchangés. L’image PNG dérive du logo de référence et voyage dans le message comme ressource CID, sans chargement tiers. Le modèle conserve le texte brut et échappe le HTML. Le portail et les modèles de dispatch utilisent les locales déjà stockées. Les émissions sans locale explicite, notamment les abonnements, continuent en français. Aucun champ de préférence linguistique transactionnelle ni nouvelle migration.

## Fichiers principaux

Le centre et les retours résident dans frontend/src/features/notifications. Le shell, les trois layouts et les vues Agent, organisation et plateforme les intègrent. WorkspaceSkeleton, les dictionnaires feedback FR/EN et feedbackStore apportent les primitives partagées. Les mutations d’organisation, du copilote et du checkout réutilisent les toasts. Le fichier Subscription.tsx a aussi été normalisé.

Le backend adapte app/services/email_service.py et email_templates.py avec app/assets/helpdesk-email-logo.png. Le scénario Mailpit existant vérifie les parties MIME, l’image intégrée, les langues, les liens et les destinataires. Aucun contrat API modifié.

## Validation disponible

La cible PostgreSQL isolée helpdesk_ia_test et sa révision e6a1c72d904b ont été vérifiées avant la recette. Les 17 migrations existantes ont été installées sur un schéma neuf. La suite globale a réussi avec **420 tests en 167,41 s**, code de sortie 0, avec le test Mailpit activé. Ce dernier a reçu une invitation FR et une confirmation EN et a vérifié leurs parties texte et HTML, leur PNG CID et les chemins des liens. Les résultats de validation se recouvrent lorsqu’un scénario ciblé est également inclus dans la suite globale.

La génération Ollama réelle requiert un serveur de test et son modèle configuré. La pile principale est exclue du périmètre. Les scénarios d’erreur et de génération qui utilisent des substituts restent des validations de comportement. Aucun email n’a été adressé à un serveur externe. Les cas de livraison SMTP restent soumis à la limite at-least-once des phases précédentes.

La recette API complémentaire sur PostgreSQL a validé la pagination par curseur sans chevauchement, les accès inter-audiences et le refus de publication sans validation. Un worker RQ 2.12.0 sur le Redis de test a traité une vraie tâche de la file knowledge. L’indexation Markdown avec MiniLM local a atteint ready en 2 min 24,81 s. La dépendance d’embedding a signalé la dépréciation de get_sentence_embedding_dimension. Aucun serveur Ollama isolé n’a été démarré.

Mailpit a également reçu les quatre e-mails attendus par cette recette PostgreSQL. Confirmation et suivi EN, notification de réponse publiée EN et invitation FR. Les destinations synthétiques, les chemins des liens, les parties texte et HTML ainsi que l’absence du corps de la réponse publiée dans l’e-mail ont été vérifiés. Les tests de récupération et autres cas d’envoi sont couverts par la suite backend à différents niveaux, sans prétendre à une livraison réelle pour chaque ligne de la matrice.

Lint, build, npm ls --all et la parité des 1 418 clés FR/EN et paramètres sur 14 namespaces ont réussi. Git diff --check a réussi avec un avis LF/CRLF sur le test Mailpit. Vite signale les modules index (673,37 kB) et HeroScene (924,54 kB) au-dessus du seuil existant.

Les tests backend ciblés Notifications A5, workflow ticket et abonnements ont réussi avec **44 tests en 16,98 s**. Ils font partie du périmètre de la suite globale et ne sont pas cumulés avec ses 420 tests.

Chrome a réussi en Agent Dark/EN, Owner Light/FR, Admin Light/FR et Platform Admin System/FR. Les contrôles ont couvert 320, 390, 768, 1024, 1366 et 1920 px. Ils ont vérifié la cloche, la lecture individuelle et globale, la synchronisation navbar/sidebar, la pagination, le filtre des non lus, l’état vide, la sidebar et le profil mobile, ainsi que les préférences. Un 503 simulé dans le proxy local du navigateur a vérifié l’erreur et Réessayer. Les premiers essais du script n’activaient pas correctement certains contrôles Radix. Le dernier passage utilise les événements attendus et a réussi avec les quatre comptes.

Les 25 captures sont disponibles dans frontend/node_modules/.cache/b9. Les journaux pytest, SMTP, RQ et Chrome sont dans le sous-dossier helpdesk-ia-b9-9b9c9595bf97. Le changement d’organisation s’appuie sur le nettoyage de cache privé déjà en place et sur les nouvelles clés par utilisateur et tenant. Tous les scénarios métier et toutes les combinaisons de thème, largeur et rôle n’ont pas été rejoués manuellement.

Le working tree contient uniquement des travaux B9, dont le rapport, le PNG destiné aux e-mails et les modules frontend. Les services isolés ont été arrêtés et leurs volumes conservés. La base principale et .env ont été préservés. Aucun commit ni push. B9 est livrée pour validation utilisateur. La phase 12 attend encore la revue visuelle globale.
