# B6 — Espace Owner et Admin

L’espace organisation remplace la destination provisoire de B3. Les deux rôles partagent neuf écrans. Les lectures et mutations passent par les API FastAPI existantes. L’adhésion, l’organisation active et la projection d’abonnement sont vérifiées avant le montage des routes privées. Le backend conserve le contrôle des actions, du tenant et des quotas.

## Routes et livrables

| Étape | Réalisation et portée |
| --- | --- |
| B6.1 | Inspection de l’OpenAPI locale, des contrôleurs, services, schémas et composants frontend. |
| B6.2 | `/organization` et routes enfants lazy, clés de cache privées par organisation, utilisateur et rôle. |
| B6.3 | Shell responsive, navigation signature, logo officiel, préférences B1 et déconnexion B3. |
| B6.4 | `dashboard` avec indicateurs, séries Pro, quotas et tickets récents. |
| B6.5 | `tickets` en tableau, cartes et Kanban, filtres serveur, archives et dix lignes visibles. |
| B6.6 | `tickets/:ticketId` avec historique, affectation versionnée, réouverture, clôture, archivage et restauration. |
| B6.7–8 | `team` avec adhésions actives, ajout par identifiant, changement de rôle et invitations selon le rôle. |
| B6.9 | Onglet Workload fondé sur les agrégats Pro et compteur opérationnel des tickets non affectés. |
| B6.10–11 | `knowledge` avec import PDF/Markdown, pagination, filtre de statut, recherche et gestion documentaire. |
| B6.12 | `ai-activity` avec agrégats Pro, schéma du workflow et états réels des dix tickets les plus récents. |
| B6.13–14 | `analytics` avec périodes UTC, agrégats, charge Agent et téléchargement CSV/PDF Pro. |
| B6.15–16 | `profile` avec informations, logo, lien public et QR local, abonnement et quotas. |
| B6.17 | Transfert explicite Owner vers membre éligible. Le rôle et le cache de la session sont actualisés. |
| B6.18 | `notifications` et `settings` réutilisent les écrans B5.19 avec le contexte organisation. |
| B6.19 | Mise en page responsive, dictionnaires FR/EN, thèmes B1 et variantes des contrôles avec focus. |
| B6.20 | Recettes et limites détaillées ci-dessous. |

Le shell reprend le bleu et le rouge ambiants de la Landing Page, les gradients de marque et les tokens de surface. Les écrans organisation réutilisent `TicketTable`, `StatusBadge`, `PriorityBadge`, les graphiques Recharts, `Pager`, `Panel`, les infobulles et les dialogues existants. Les graphiques et le QR sont chargés par les routes concernées.

## Matrice de permissions et contrats

| Fonction | Owner | Admin | Contrat |
| --- | --- | --- | --- |
| Lire tickets, historique et traitement du tenant | Oui | Oui | `GET /tickets/`, `/tickets/deleted`, `/tickets/{id}`, `/{id}/events`, `/{id}/processing` |
| Affecter, clôturer, rouvrir, archiver, restaurer | Selon statut et révision | Selon statut et révision | `PATCH …/assign`, `…/status`, `DELETE /tickets/{id}`, `PATCH …/restore` |
| Relancer un traitement échoué | Si le ticket est actif et autorisé | Idem | `POST …/processing/retry` |
| Ajouter un utilisateur inscrit | Agent ou Admin | Agent | `POST /organizations/{id}/members/` |
| Changer le rôle Admin/Agent | Oui | — | `PATCH …/members/{user_id}/role` |
| Désactiver une adhésion | Admin ou Agent | Agent | `PATCH …/members/{user_id}/deactivate` |
| Inviter, renvoyer ou révoquer | Oui | — | `/organizations/{id}/invitations` et actions associées |
| Consulter et gérer les documents | Oui | Oui | `/organizations/{id}/knowledge/documents`, `…/reprocess`, `…/search` |
| Statistiques et exports | Statistiques Free/Pro, exports Pro | Idem | `/organizations/{id}/statistics`, `…/exports/{format}` |
| Consulter organisation, abonnement et quotas | Oui | Oui | `/organizations/{id}`, `…/subscription`, `…/subscription/usage` |
| Modifier organisation et logo | Oui | — | `PATCH /organizations/{id}`, `PUT …/logo` |
| Transférer la propriété | Oui | — | `POST …/members/transfer-ownership` |
| Lire notifications et modifier ses paramètres | Oui | Oui | `/notifications` et `/users/{id}` avec les opérations B5 existantes |

La garde refuse les Agents dans l’espace organisation, les comptes plateforme et les adhésions inactives ou suspendues. Les mutations de tickets transmettent la version affichée. En cas de conflit, l’interface recharge les données. Le cache privé est purgé par B3 au changement de contexte. Les accès Owner peuvent être retirés en cours de session, notamment après un transfert. Les réponses IA restent soumises à validation humaine.

Les tickets et les documents utilisent offset et ligne témoin. Les invitations et membres sont des listes tenant sans pagination serveur et sont découpés à l’écran. Les notifications et événements suivent les curseurs existants. L’API ne donne aucun total filtré pour les tickets. L’activité IA n’a pas de flux global distinct et interroge seulement le traitement des dix tickets affichés. Les KPI et exports respectent les réponses Free/Pro du serveur. Les graphiques et compteurs n’attribuent aucune mesure de précision au modèle.

## Recette réelle isolée

La pile temporaire PostgreSQL 16/pgvector, Redis et Mailpit a été vérifiée sur `127.0.0.1:55432`, `16379`, `11025` et `18025` avant les écritures. La base neuve `helpdesk_ia_test` a reçu les 17 migrations existantes jusqu’à `e6a1c72d904b`. Les artefacts MiniLM ont été lus localement et les documents écrits dans un stockage dédié. Le projet temporaire a été arrêté en conservant ses volumes.

- FastAPI/PostgreSQL a vérifié les droits Owner et Admin, le refus interorganisation et Agent, l’affectation et le conflit 409, les statistiques Free/Pro et les exports CSV/PDF.
- La même recette a vérifié l’ajout d’un membre, la protection de l’Owner, le changement de rôle, le refus d’inviter côté Admin, le doublon d’invitation et la révocation.
- L’importation, l’indexation MiniLM, la recherche pgvector, la réindexation et la désactivation ont réussi. Le warning de dépréciation du modèle MiniLM préexistant demeure.
- La mise à jour d’organisation, le transfert atomique et le retrait des droits Owner à l’ancien propriétaire ont réussi.

La recette API isolée était un scénario d’intégration ciblé. Une seconde exécution sur ce projet a lancé `tests/test_statistics_a4_postgresql.py` et `tests/test_organization_member_service.py` après contrôle de la cible. Résultat `30 passed in 55.01s`. La campagne n’a pas exécuté la suite globale ni déclenché une génération Ollama.

## Chrome et contrôles techniques

La recette Chrome a parcouru les neuf écrans avec Owner Pro, Admin Pro et Owner Free, les trois vues de tickets, les six largeurs du tableau de bord, les variantes clair/sombre et les textes FR/EN. La consultation du profil et du QR a également réussi sur le Vite habituel `localhost:5173`. Le décodage jsQR du SVG rasterisé a retrouvé exactement l’URL publique affichée. Le décodeur reste dans le répertoire temporaire et ne fait pas partie des dépendances du projet.

Le scénario d’affectation Chrome avec API simulée a vérifié le dialogue, le conflit de version puis une mise à jour avec la dernière révision. Un second scénario simulé a vérifié le refus d’accès à une route organisation pour un Agent déjà connecté. Les écritures réelles ont été exercées dans la pile isolée. Le frontend a consulté les données de démonstration principales pour les captures. Après l’arrêt des services de test, les cinq conteneurs principaux étaient actifs et FastAPI a répondu 200 sur `/health`.

`npm run lint`, `npm run build`, `npm ls --depth=0`, la parité FR/EN et `git diff --check` ont réussi. Vite signale le seuil de 500 kB pour l’entrée principale et le Hero 3D de la Landing Page. Le build a également signalé le temps des plugins lors de la dernière compilation. Les tests navigateur intermédiaires ont rencontré des attentes trop courtes et un premier chargement irrégulier du serveur Vite. La recette sur le build et le contrôle ciblé du profil sur Vite ont abouti.

## Limites et suites

- Les DTO d’adhésion exposent l’identifiant utilisateur, le rôle et la suspension. L’espace ne peut pas résoudre les noms ou chercher un utilisateur par e-mail via l’API plateforme. La liste d’adhésions ne renvoie que les actives. L’ajout d’un utilisateur existant utilise le mécanisme de réactivation du backend lorsque applicable.
- Aucun flux tenant ne fournit un historique global de tous les traitements IA, ni un pourcentage d’indexation. Le tableau reste borné et les délais, décisions et agrégats proviennent des statistiques réelles.
- La gestion des abonnements et paiements est réservée à B8. La lecture du plan et des quotas et les exports statistiques sont disponibles.
- La recette ciblée ne couvre pas chaque combinaison de quota, le rendu du logo importé, les relances effectives du modèle ni tous les scénarios de session multi-organisation. Les tests de notification et de mot de passe de B5.19 établissent le comportement des composants mutualisés. Chrome B6 a vérifié leur intégration en lecture.
- Le QR utilise l’origine courante du frontend et le chemin public. Une origine localhost reste locale. La dépendance `qrcode-generator@2.0.4` ne rajoute aucune dépendance transitive ni appel réseau à l’exécution.
- B7 pourra réutiliser le shell et ses garde-fous de cache avec le contrôle plateforme. B8 pourra intégrer les routes de facturation sous le shell. B9 pourra réutiliser la boîte de notifications et le cache par rôle et organisation.

Les changements concernent `frontend/src/features/organization/`, le routeur, les ressources FR/EN, les deux composants Agent mutualisés, le manifeste npm, son verrou et cette documentation. Les captures locales restent dans `frontend/node_modules/.cache/b6/`. Pour consulter B6, connectez-vous depuis le frontend habituel avec un Owner ou un Admin puis ouvrez `/organization`.
