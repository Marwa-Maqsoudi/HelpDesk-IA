# Mission 1 — Inscription contrôlée

## A–B. Résumé et état

| Tâche | État |
| --- | --- |
| Fermer les deux routes de création publique de comptes | Implémentée |
| Soumission visiteur et demande authentifiée | Implémentées |
| Approbation et refus par Platform Admin | Implémentés |
| Recrutement par invitation et ajout direct | Implémentés |
| Réactivation volontaire avec mot de passe | Implémentée |
| Logo | Référence de média validée. Téléversement reporté au futur frontend. |
| Notifications | Envoi après commit. Les erreurs SMTP des demandes sont journalisées avec l’identifiant de la demande. |
| Vérification PostgreSQL, Mailpit et concurrence | En attente d’un environnement de test isolé |

## C–E. Fichiers

- Créés. `app/core/onboarding_limit.py` limite les tentatives par client et par processus. `alembic/versions/7cb29c162af1_controlled_registration.py` ajoute les champs d'inscription contrôlée. Ce bilan décrit aussi les vérifications et limites.
- Modifiés. `app/controllers/{auth,user,organization_request,organization_invitation}_controller.py` et `app/main.py` règlent les accès et les erreurs de validation. `app/schemas/{organization_request,organization_invitation}.py` valide les nouveaux payloads. `app/services/{auth,user,organization_request,organization_invitation}_service.py` orchestre les workflows et invalide les anciennes sessions. `app/models/{user,organization_request,organization_member}.py` aligne le schéma et les contraintes de test. `app/core/security.py` gère la version de session. `tests/test_organization_request_routes.py`, `tests/test_organization_invitation_service.py` et `tests/test_user_service.py` couvrent les comportements modifiés.
- Compléments. `app/database.py` masque les paramètres dans les erreurs SQL. `app/models/organization_invitation.py` aligne l’index partiel SQLite. Les tests JWT et les deux assertions de concurrence relatives à l’adhésion après désactivation ont été adaptés. `README.md` renvoie au bilan.
- Supprimés. Aucun fichier.

## F. Base de données

La révision préparée `7cb29c162af1` succède à `2eb8ad74c921`. Elle rend le demandeur nullable, ajoute les métadonnées visiteur, l'empreinte temporaire Argon2 et un index unique partiel sur l'email des demandes en attente. Elle ajoute deux colonnes aux utilisateurs pour contrôler l'éligibilité à la réactivation et invalider les sessions. Les anciennes demandes authentifiées gardent leur demandeur. La révision a été vérifiée en SQL hors ligne. La base principale est à `2eb8ad74c921`. Aucune révision de cette session n'a été appliquée.

Une rétrogradation peut échouer si des demandes visiteur ont un demandeur NULL et supprimerait les nouvelles données. Elle exige une stratégie de reprise et une autorisation.

## G. API

| Route | Accès et résultat |
| --- | --- |
| `POST /organization-requests/visitor` | Public. Retourne 202 et un message générique. |
| `POST /organization-requests/` | Utilisateur actif. Retourne 201 et la demande. |
| `GET /organization-requests/pending` | Platform Admin. Retourne les demandes à traiter. |
| `POST /organization-requests/{id}/approve` | Platform Admin. Crée l'organisation et l'adhésion Owner, puis renvoie la demande approuvée. |
| `POST /organization-requests/{id}/reject` | Platform Admin. Accepte le champ `rejection_reason`. |
| `POST /invitations/register` | Public, avec invitation valide. Attend `token`, `full_name`, `password`. Retourne 201 et l'adhésion. |
| `POST /invitations/accept` | Utilisateur actif authentifié. Attend `token`. Retourne 200 et l'adhésion. |
| `POST /invitations/reactivate` | Public, avec invitation valide et identifiants contrôlés. Attend `token` et `password`. Retourne 200 et l'adhésion. |
| `POST /users/` | Création administrative, exige un Platform Admin. |
| `POST /auth/register` | Route retirée. |

Exemple pour `POST /organization-requests/visitor`.

```json
{
  "full_name": "Nora Référence",
  "personal_email": "nora@example.com",
  "password": "<mot-de-passe-de-test>",
  "name": "ShopEase",
  "email": "support@shopease.example.com",
  "organization_type": "Commerce",
  "description": "Organisation fictive pour les tests.",
  "slug": "shopease"
}
```

```json
{"message":"Si la demande peut être traitée, vous recevrez un email après décision."}
```

`logo_url` accepte une référence relative `/media/logos/<uuid_hex>.png|jpg|webp`. Le futur téléversement devra décoder puis réencoder une image matricielle de taille limitée, créer la référence côté serveur et servir le média avec un type MIME explicite.

## H. Intelligence artificielle

Sans objet pour la mission 1.

## I–J. Tests, intégrité et sécurité

295 tests recensés avant modification. Les 10 tests de routes de demandes et d’inscription ont réussi dans le dernier passage ciblé. Les tests de concurrence exigent `helpdesk_ia_test`, absente de l'instance actuelle. Les tests de routes concernés utilisent SQLite en mémoire ou des mocks et les emails de test sont interceptés. Le SQL de la migration a été généré avec `python -m alembic upgrade 2eb8ad74c921:7cb29c162af1 --sql`. `python -m pip check` ne signale aucun conflit.

Les décisions verrouillent la demande et l'objet utilisateur pertinent. Une adresse récupérée entre dépôt et approbation provoque un conflit et un rollback. Les invitations verrouillent l'organisation, l'invitation et le compte. Les champs de validation HTTP omettent les valeurs saisies. Les nouvelles désactivations révoquent les JWT émis pour le compte.

Le contrôle des tentatives repose sur la connexion cliente et doit être partagé entre les instances si l'API se déploie sur plusieurs processus. Une désactivation volontaire éligible désactive les anciennes adhésions. Une invitation réactive uniquement son adhésion. Les désactivations historiques, les désactivations administratives et les comptes Platform Admin exigent une réactivation administrative. Un Platform Admin peut retirer cette éligibilité sur un compte déjà désactivé volontairement.

## K. Vérification manuelle sur instance isolée

Après application de la migration sur la base isolée, ouvrir Swagger à `/docs`, envoyer le payload exemple, consulter la demande comme Platform Admin et l'approuver. Vérifier dans Mailpit la réception des messages de dépôt et de décision. Se connecter via `/auth/login`, puis émettre une invitation comme Owner et consommer son token via la route adaptée au compte. Répéter l'acceptation pour vérifier l'usage unique. Une invitation destinée à un compte inactif éligible doit refuser un mot de passe erroné avant d'accepter les bons identifiants.

## L. Groupes de commits proposés

- Demande visiteur et décision. Modèle et schéma des demandes, migration, service, contrôleur, tests de routes. Message proposé `feat: contrôler les inscriptions par demande d’organisation`.
- Acceptation et réactivation par invitation. Schémas, services et contrôleurs d'invitation et d'utilisateur, modèle User, JWT et tests. Dépend des colonnes ajoutées par la migration. Message proposé `feat: inscrire et réactiver les collaborateurs invités`.
- Accès publics et documentation. Routes d'authentification et utilisateurs, validation d'erreurs, limitation des tentatives, documentation. Message proposé `fix: fermer les accès d’inscription publique`.

## M–N. Décision métier et progression

La réactivation par invitation est limitée aux futures désactivations volontaires des comptes ordinaires, selon la décision validée. La phase 11 remplace la contrainte fixe par un plafond de membres opérationnels selon l’offre. Free permet un Agent et Pro jusqu’à vingt. La politique de réactivation globale et les règles par organisation sont décrites dans le [bilan des abonnements](mission-5-abonnements.md).

Le [tableau de progression global](integration-phases-7-10.md#progression) suit les quatre missions.
