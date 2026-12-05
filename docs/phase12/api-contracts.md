# Phase 12A · A1 — Contrats REST

## Routes enregistrées

L’OpenAPI de FastAPI généré en mémoire à `bd0a34e` contient **76 opérations métiers sur 65 chemins**. La dernière colonne renvoie à l’implémentation et indique l’adaptation frontend. Les erreurs métier sont relevées dans le code, puisque l’OpenAPI n’en déclare pas systématiquement les réponses. S’ajoutent 422 pour les entrées invalides et 401 si le JWT requis manque ou est invalide.

**Rôles**. A = Agent (`member`), AA = Agent affecté, O = Owner, AO = Admin ou Owner, M = adhésion active opérationnelle tenant, M+ = incluant l’adhésion suspendue en lecture minimale, S = Super Admin (`is_platform_admin`), Compte = utilisateur interne actif. Les règles visibles sont les règles actuelles. Les tableaux sont groupés par domaine.

### Authentification

| Opération | Objectif | Auth et rôle | Paramètres / requête | Succès / réponse | Erreurs principales | Scope | Source et frontend |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `POST /auth/login` | Connexion interne OAuth2 Password | sans JWT · Public | — / formulaire OAuth2 username/password | 200 TokenResponse | 401 | global, aucun tenant client | [login](../../app/controllers/auth_controller.py#L22) · Envoyer formulaire, ajouter limites et refresh |

### Utilisateurs internes

| Opération | Objectif | Auth et rôle | Paramètres / requête | Succès / réponse | Erreurs principales | Scope | Source et frontend |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `GET /users/` | Lister les comptes internes | JWT · S | — / — | 200 UserResponse[] | 403 | global, aucun tenant client | [get_all_users](../../app/controllers/user_controller.py#L143) · Pagination à prévoir |
| `POST /users/` | Créer un compte interne | JWT · S | — / UserCreate | 201 UserResponse | 403/409 | global, aucun tenant client | [create_user](../../app/controllers/user_controller.py#L61) · Aucun usage pour Client externe |
| `GET /users/{user_id}` | Profil d’un compte interne | JWT · S ou soi | user_id (path) / — | 200 UserResponse | 403/404 | global, aucun tenant client | [get_user_by_id](../../app/controllers/user_controller.py#L85) · Ajouter contexte capacités via autre route |
| `PATCH /users/{user_id}` | Éditer le profil du compte | JWT · S ou soi | user_id (path) / UserUpdate | 200 UserResponse | 403/404 | global, aucun tenant client | [update_user](../../app/controllers/user_controller.py#L164) · Compatible avec validation d’email à préciser |
| `DELETE /users/{user_id}` | Désactivation logique du compte | JWT · S ou soi | user_id (path) / — | 200 UserResponse | 400/403 | global, aucun tenant client | [deactivate_user](../../app/controllers/user_controller.py#L230) · Audit et impacts organisations |
| `GET /users/email/{email}` | Rechercher un compte interne | JWT · S | email (path) / — | 200 UserResponse | 403/404 | global, aucun tenant client | [get_user_by_email](../../app/controllers/user_controller.py#L115) · Éviter PII dans les logs d’accès |
| `PATCH /users/{user_id}/password` | Remplacer le mot de passe | JWT · Soi | user_id (path) / UserPasswordChange | 200 UserResponse | 400/403 | global, aucun tenant client | [change_password](../../app/controllers/user_controller.py#L197) · Révoquer sessions P0 |
| `PATCH /users/{user_id}/activate` | Réactiver un compte interne sous règles tenant | JWT · S | user_id (path) / — | 200 UserResponse | 400/403 | global, aucun tenant client | [activate_user](../../app/controllers/user_controller.py#L261) · Ajouter audit |

### Organisations

| Opération | Objectif | Auth et rôle | Paramètres / requête | Succès / réponse | Erreurs principales | Scope | Source et frontend |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `GET /organizations/` | Organisations accessibles ou actives pour S | JWT · M/S | skip (query), limit (query) / — | 200 OrganizationResponse[] | 403 | organisations admises par rôle | [list_organizations](../../app/controllers/organization_controller.py#L48) · Séparer du futur annuaire public |
| `GET /organizations/{organization_id}` | Métadonnées et contact du tenant | JWT · M/S | organization_id (path) / — | 200 OrganizationResponse | 403/404 | tenant path | [get_organization](../../app/controllers/organization_controller.py#L80) · DTO séparé du portail public |
| `PATCH /organizations/{organization_id}` | Éditer le profil et logo_url | JWT · O | organization_id (path) / OrganizationUpdate | 200 OrganizationResponse | 400/403/404 | tenant path | [update_organization](../../app/controllers/organization_controller.py#L108) · Gérer logos et capacités |
| `PATCH /organizations/{organization_id}/deactivate` | Désactiver l’organisation | JWT · O/S | organization_id (path) / — | 200 OrganizationResponse | 400/403/404 | tenant path | [deactivate_organization](../../app/controllers/organization_controller.py#L149) · Ajouter réactivation et audit |

### Demandes d’organisation

| Opération | Objectif | Auth et rôle | Paramètres / requête | Succès / réponse | Erreurs principales | Scope | Source et frontend |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `POST /organization-requests/` | Soumettre une demande tenant | JWT · Compte | — / OrganizationRequestCreate | 201 OrganizationRequestResponse | 400 | demandeur ou plateforme | [create_organization_request](../../app/controllers/organization_request_controller.py#L36) · Compatible formulaire interne |
| `POST /organization-requests/visitor` | Soumettre une demande visiteur | sans JWT · Public | — / VisitorOrganizationRequestCreate | 202 JSON non typé | 409/429 | demandeur ou plateforme | [submit_visitor_request](../../app/controllers/organization_request_controller.py#L52) · La demande n’est pas un ticket externe |
| `GET /organization-requests/mine` | Demandes du demandeur courant | JWT · Compte | — / — | 200 OrganizationRequestResponse[] | — | demandeur ou plateforme | [list_my_requests](../../app/controllers/organization_request_controller.py#L68) · Compatible |
| `GET /organization-requests/pending` | Demandes en attente | JWT · S | — / — | 200 OrganizationRequestResponse[] | 403 | demandeur ou plateforme | [list_pending_requests](../../app/controllers/organization_request_controller.py#L84) · Pagination et audit souhaitables |
| `POST /organization-requests/{request_id}/approve` | Approuver et créer organisation, Owner et Free | JWT · S | request_id (path) / — | 200 OrganizationRequestResponse | 400/403/404 | demandeur ou plateforme | [approve_request](../../app/controllers/organization_request_controller.py#L93) · Compatible |
| `POST /organization-requests/{request_id}/reject` | Refuser avec motif | JWT · S | request_id (path) / OrganizationRequestReject | 200 OrganizationRequestResponse | 400/403/404 | demandeur ou plateforme | [reject_request](../../app/controllers/organization_request_controller.py#L111) · Compatible |

### Membres

| Opération | Objectif | Auth et rôle | Paramètres / requête | Succès / réponse | Erreurs principales | Scope | Source et frontend |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `POST /organizations/{organization_id}/members/` | Ajouter un compte existant, Admin ne peut ajouter qu’un Agent | JWT · AO | organization_id (path) / OrganizationMemberCreate | 201 OrganizationMemberResponse | 400/403/409 | tenant path | [add_member](../../app/controllers/organization_member_controller.py#L36) · Compatible sous quotas |
| `GET /organizations/{organization_id}/members/` | Lister les adhésions actives | JWT · M | organization_id (path) / — | 200 OrganizationMemberResponse[] | 403/404 | tenant path | [get_members](../../app/controllers/organization_member_controller.py#L71) · Historique des inactifs absent |
| `GET /organizations/{organization_id}/members/{user_id}` | Consulter l’adhésion d’un utilisateur | JWT · M | organization_id (path), user_id (path) / — | 200 OrganizationMemberResponse | 403/404 | tenant path | [get_membership](../../app/controllers/organization_member_controller.py#L103) · Scope tenant |
| `PATCH /organizations/{organization_id}/members/{user_id}/role` | Modifier rôle Admin/Agent | JWT · O | organization_id (path), user_id (path) / OrganizationMemberUpdate | 200 OrganizationMemberResponse | 400/403/409 | tenant path | [update_member_role](../../app/controllers/organization_member_controller.py#L137) · Ajouter audit |
| `PATCH /organizations/{organization_id}/members/{user_id}/deactivate` | Désactiver une adhésion, Owner protégé | JWT · AO | organization_id (path), user_id (path) / — | 200 OrganizationMemberResponse | 400/403 | tenant path | [deactivate_member](../../app/controllers/organization_member_controller.py#L173) · Ajouter audit |
| `POST /organizations/{organization_id}/members/transfer-ownership` | Transférer la propriété sous quota | JWT · O | organization_id (path) / OrganizationOwnershipTransfer | 200 OrganizationOwnershipTransferResponse | 400/403/409 | tenant path | [transfer_ownership](../../app/controllers/organization_member_controller.py#L207) · Ajouter audit |

### Invitations

| Opération | Objectif | Auth et rôle | Paramètres / requête | Succès / réponse | Erreurs principales | Scope | Source et frontend |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `POST /organizations/{organization_id}/invitations` | Créer et envoyer une invitation | JWT · O | organization_id (path) / OrganizationInvitationCreate | 201 OrganizationInvitationResponse | 400/403/409/503 | tenant path | [create_invitation](../../app/controllers/organization_invitation_controller.py#L43) · Distinguer admission et livraison |
| `GET /organizations/{organization_id}/invitations` | Lister les invitations du tenant | JWT · AO | organization_id (path) / — | 200 OrganizationInvitationResponse[] | 403/404 | tenant path | [get_invitations](../../app/controllers/organization_invitation_controller.py#L110) · Compatible |
| `POST /invitations/accept` | Accepter l’invitation pour le compte courant | JWT · Compte + jeton | — / OrganizationInvitationAccept | 200 OrganizationMemberResponse | 400/403/409/410 | tenant dérivé de l’invitation | [accept_invitation](../../app/controllers/organization_invitation_controller.py#L142) · Jeton lié au tenant et à l’adresse |
| `POST /invitations/register` | Inscription par invitation | sans JWT · Public + jeton | — / InvitationRegistration | 201 OrganizationMemberResponse | 400/403/409/410/429 | tenant dérivé de l’invitation | [register_from_invitation](../../app/controllers/organization_invitation_controller.py#L176) · Échange navigateur sécurisé |
| `POST /invitations/reactivate` | Vérifier et réactiver un compte éligible | sans JWT · Public + jeton | — / InvitationReactivation | 200 OrganizationMemberResponse | 400/403/409/410/429 | tenant dérivé de l’invitation | [reactivate_from_invitation](../../app/controllers/organization_invitation_controller.py#L192) · Échange navigateur sécurisé |
| `PATCH /organizations/{organization_id}/invitations/{invitation_id}/revoke` | Révoquer une invitation | JWT · O | organization_id (path), invitation_id (path) / — | 200 OrganizationInvitationResponse | 400/403 | tenant path | [revoke_invitation](../../app/controllers/organization_invitation_controller.py#L216) · Compatible |
| `POST /organizations/{organization_id}/invitations/{invitation_id}/resend` | Renvoyer avec délai et quota | JWT · O | organization_id (path), invitation_id (path) / — | 200 OrganizationInvitationResponse | 400/403/409/503 | tenant path | [resend_invitation](../../app/controllers/organization_invitation_controller.py#L247) · État de livraison séparé |

### Tickets et classification

| Opération | Objectif | Auth et rôle | Paramètres / requête | Succès / réponse | Erreurs principales | Scope | Source et frontend |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `POST /tickets/` | Création et mise en file si Redis configuré | sans JWT · Public | organization_id (query) / TicketCreate | 201 TicketResponse | 400/409 | organisation query | [create_ticket](../../app/controllers/ticket_controller.py#L107) · Remplacer la projection publique |
| `GET /tickets/` | Liste et filtres | JWT · M | organization_id (query), status (query), urgency (query), category (query), language (query), channel (query), assigned_to (query), search (query), skip (query), limit (query) / — | 200 TicketResponse[] | 403/404 | organisation query | [get_tickets](../../app/controllers/ticket_controller.py#L160) · Affectation Agent à imposer |
| `GET /tickets/deleted` | Archives | JWT · M | organization_id (query), skip (query), limit (query) / — | 200 TicketResponse[] | 403/404 | organisation query | [get_deleted_tickets](../../app/controllers/ticket_controller.py#L135) · Restreindre aux fonctions autorisées |
| `GET /tickets/{ticket_id}` | Détail | JWT · M | ticket_id (path), organization_id (query) / — | 200 TicketResponse | 403/404 | organisation query + ticket lié | [get_ticket](../../app/controllers/ticket_controller.py#L205) · Affectation Agent à imposer |
| `PUT /tickets/{ticket_id}` | Édition, y compris identifiants déclaratifs et corrections IA | JWT · A | ticket_id (path), organization_id (query) / TicketUpdate | 200 TicketResponse | 400/403/404 | organisation query + ticket lié | [update_ticket](../../app/controllers/ticket_controller.py#L235) · Affectation et version requises |
| `DELETE /tickets/{ticket_id}` | Archive si closed | JWT · AO | ticket_id (path), organization_id (query) / — | 200 TicketResponse | 403/404/409 | organisation query + ticket lié | [delete_ticket](../../app/controllers/ticket_controller.py#L376) · Journaliser la transition |
| `PATCH /tickets/{ticket_id}/status` | Écriture du statut | JWT · A | ticket_id (path), organization_id (query) / TicketStatusUpdate | 200 TicketResponse | 403/404 | organisation query + ticket lié | [update_ticket_status](../../app/controllers/ticket_controller.py#L267) · Graphe et affectation à imposer |
| `PATCH /tickets/{ticket_id}/assign` | Affecter un Agent actif du tenant | JWT · AO | ticket_id (path), organization_id (query) / TicketAssign | 200 TicketResponse | 400/403/404 | organisation query + ticket lié | [assign_ticket](../../app/controllers/ticket_controller.py#L299) · Tracer et gérer les conflits |
| `PATCH /tickets/{ticket_id}/response` | Réponse manuelle héritée et historisée | JWT · A | ticket_id (path), organization_id (query) / TicketFinalResponseUpdate | 200 TicketResponse | 403/404 | organisation query + ticket lié | [update_final_response](../../app/controllers/ticket_controller.py#L344) · P0, contrôle d’affectation neutralisé |
| `PATCH /tickets/{ticket_id}/restore` | Restaurer une archive | JWT · AO | ticket_id (path), organization_id (query) / — | 200 TicketResponse | 403/404 | organisation query + ticket lié | [restore_ticket](../../app/controllers/ticket_controller.py#L414) · Journaliser et tester le statut |
| `POST /tickets/{ticket_id}/classify` | Relance de classification | JWT · AA | ticket_id (path), organization_id (query) / — | 202 TicketResponse | 403/404/409 | organisation query + ticket lié | [classify_again](../../app/controllers/ticket_controller.py#L439) · Compatible avec états asynchrones |
| `GET /tickets/{ticket_id}/classification` | Dernier résultat et état | JWT · M | ticket_id (path), organization_id (query) / — | 200 JSON non typé | 403/404 | organisation query + ticket lié | [get_classification](../../app/controllers/ticket_controller.py#L459) · Typer et scoper à l’affectation |
| `GET /tickets/{ticket_id}/retrieval` | Passages pertinents pour le ticket | JWT · M | ticket_id (path), organization_id (query), limit (query) / — | 200 KnowledgeSearchPassage[] | 403/404/409/503 | organisation query + ticket lié | [retrieve_for_ticket](../../app/controllers/ticket_controller.py#L472) · Scoper à l’affectation |

### Génération et révision

| Opération | Objectif | Auth et rôle | Paramètres / requête | Succès / réponse | Erreurs principales | Scope | Source et frontend |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `POST /tickets/{ticket_id}/answers/generate` | Nouvelle proposition asynchrone | JWT · AA | ticket_id (path), organization_id (query) / — | 202 TicketAnswerResponse | 403/404 | organisation query + ticket lié | [generate_answer](../../app/controllers/ticket_answer_controller.py#L30) · Ajouter identité de tentative |
| `POST /tickets/{ticket_id}/answers/manual` | Réponse manuelle historisée | JWT · AA | ticket_id (path), organization_id (query) / ManualAnswer | 201 TicketAnswerResponse | 403/404 | organisation query + ticket lié | [manual_answer](../../app/controllers/ticket_answer_controller.py#L37) · Distinguer enregistrement et publication externe |
| `GET /tickets/{ticket_id}/answers` | Historique des propositions | JWT · M | ticket_id (path), skip (query), limit (query), organization_id (query) / — | 200 TicketAnswerResponse[] | 403/404 | organisation query + ticket lié | [list_answers](../../app/controllers/ticket_answer_controller.py#L43) · Scoper lecteur Agent |
| `GET /tickets/{ticket_id}/answers/{answer_id}` | Proposition avec sources | JWT · M | answer_id (path), ticket_id (path), organization_id (query) / — | 200 TicketAnswerResponse | 403/404 | organisation query + ticket lié | [get_answer](../../app/controllers/ticket_answer_controller.py#L48) · Scoper lecteur Agent |
| `POST /tickets/{ticket_id}/answers/{answer_id}/accept` | Accepter une proposition | JWT · AA | answer_id (path), ticket_id (path), organization_id (query) / AnswerNote ou null | 200 TicketAnswerResponse | 403/404/409 | organisation query + ticket lié | [accept_answer](../../app/controllers/ticket_answer_controller.py#L53) · Préserver revue, distinguer publication |
| `POST /tickets/{ticket_id}/answers/{answer_id}/correct` | Corriger une proposition | JWT · AA | answer_id (path), ticket_id (path), organization_id (query) / CorrectAnswer | 200 TicketAnswerResponse | 403/404/409 | organisation query + ticket lié | [correct_answer](../../app/controllers/ticket_answer_controller.py#L58) · Préserver revue et sécuriser format |
| `POST /tickets/{ticket_id}/answers/{answer_id}/reject` | Rejeter une proposition | JWT · AA | answer_id (path), ticket_id (path), organization_id (query) / AnswerNote ou null | 200 TicketAnswerResponse | 403/404/409 | organisation query + ticket lié | [reject_answer](../../app/controllers/ticket_answer_controller.py#L63) · Compatible avec Copilot |
| `GET /tickets/{ticket_id}/answers/{answer_id}/reviews` | Consulter la revue | JWT · M | answer_id (path), ticket_id (path), organization_id (query) / — | 200 AnswerReviewResponse[] | 403/404 | organisation query + ticket lié | [get_reviews](../../app/controllers/ticket_answer_controller.py#L68) · Scoper lecteur Agent |

### Documents et recherche RAG

| Opération | Objectif | Auth et rôle | Paramètres / requête | Succès / réponse | Erreurs principales | Scope | Source et frontend |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `POST /organizations/{organization_id}/knowledge/documents` | Importer PDF/Markdown | JWT · AO | organization_id (path) / multipart file | 202 KnowledgeDocumentResponse | 403/404/409/413 | tenant path | [upload_document](../../app/controllers/knowledge_controller.py#L35) · Polling, états de file |
| `GET /organizations/{organization_id}/knowledge/documents` | Liste documentaire avec état | JWT · M | organization_id (path), status (query), skip (query), limit (query) / — | 200 KnowledgeDocumentResponse[] | 403/404 | tenant path | [list_documents](../../app/controllers/knowledge_controller.py#L49) · Compatible gestion documentaire |
| `GET /organizations/{organization_id}/knowledge/documents/{document_id}` | Métadonnées du document | JWT · M | document_id (path), organization_id (path) / — | 200 KnowledgeDocumentResponse | 403/404 | tenant path | [get_document](../../app/controllers/knowledge_controller.py#L57) · Compatible sans URL privée |
| `DELETE /organizations/{organization_id}/knowledge/documents/{document_id}` | Désactivation logique | JWT · AO | document_id (path), organization_id (path) / — | 204 vide | 403/404 | tenant path | [disable_document](../../app/controllers/knowledge_controller.py#L62) · Compatible gestion documentaire |
| `POST /organizations/{organization_id}/knowledge/documents/{document_id}/reprocess` | Relancer l’indexation | JWT · AO | document_id (path), organization_id (path) / — | 202 KnowledgeDocumentResponse | 403/404/409 | tenant path | [reprocess_document](../../app/controllers/knowledge_controller.py#L67) · Polling et erreurs métier |
| `POST /organizations/{organization_id}/knowledge/search` | Recherche vectorielle | JWT · M | organization_id (path) / KnowledgeSearchRequest | 200 KnowledgeSearchPassage[] | 403/404/409/503 | tenant path | [search](../../app/controllers/knowledge_controller.py#L72) · Préserver pour usages autorisés |

### Offres, paiements et administration

| Opération | Objectif | Auth et rôle | Paramètres / requête | Succès / réponse | Erreurs principales | Scope | Source et frontend |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `GET /plans` | Catalogue des plans | sans JWT · Public | — / — | 200 PlanResponse[] | — | global, aucun tenant client | [plans](../../app/controllers/subscription_controller.py#L28) · Compatible |
| `GET /plans/{code}` | Détails d’un plan par code | sans JWT · Public | code (path) / — | 200 PlanResponse | 404 | global, aucun tenant client | [plan_detail](../../app/controllers/subscription_controller.py#L33) · Compatible |
| `GET /organizations/{organization_id}/subscription` | Période, plan et suspension | JWT · M+/S | organization_id (path) / — | 200 SubscriptionResponse | 403/404 | tenant path | [subscription_detail](../../app/controllers/subscription_controller.py#L54) · Compatible |
| `GET /organizations/{organization_id}/subscription/usage` | Consommation et plafonds | JWT · M+/S | organization_id (path) / — | 200 UsageResponse | 403/404 | tenant path | [subscription_usage](../../app/controllers/subscription_controller.py#L61) · Compatible |
| `GET /organizations/{organization_id}/subscription/history` | Historique, filtre par événement | JWT · O/S | organization_id (path), skip (query), limit (query), event (query) / — | 200 HistoryResponse[] | 403/404 | tenant path | [subscription_history](../../app/controllers/subscription_controller.py#L71) · Compatible |
| `GET /organizations/{organization_id}/subscription/payments` | Transactions, filtre par résultat | JWT · O/S | organization_id (path), skip (query), limit (query), status (query) / — | 200 PaymentResponse[] | 403/404 | tenant path | [subscription_payments](../../app/controllers/subscription_controller.py#L88) · Reçu absent |
| `POST /organizations/{organization_id}/subscription/upgrade` | Simuler un passage à Pro | JWT · O | organization_id (path), Idempotency-Key (header) / PaymentRequest | 200 PaymentResponse | 403/404/409 | tenant path | [upgrade](../../app/controllers/subscription_controller.py#L107) · Checkout sans données bancaires |
| `POST /organizations/{organization_id}/subscription/renew` | Simuler un renouvellement | JWT · O | organization_id (path), Idempotency-Key (header) / PaymentRequest | 200 PaymentResponse | 403/404/409 | tenant path | [renew](../../app/controllers/subscription_controller.py#L112) · Checkout sans données bancaires |
| `POST /organizations/{organization_id}/subscription/cancel` | Programmer la fin de période | JWT · O | organization_id (path) / — | 200 SubscriptionResponse | 403/404/409 | tenant path | [cancel](../../app/controllers/subscription_controller.py#L126) · Compatible |
| `POST /organizations/{organization_id}/subscription/resume` | Retirer l’annulation | JWT · O | organization_id (path) / — | 200 SubscriptionResponse | 403/404/409 | tenant path | [resume](../../app/controllers/subscription_controller.py#L131) · Compatible |
| `GET /organizations/{organization_id}/subscription/compliance` | Résumé, candidats détaillés pour Owner uniquement | JWT · M+/S | organization_id (path) / — | 200 ComplianceResponse | 403/404 | tenant path | [compliance](../../app/controllers/subscription_controller.py#L136) · Compatible assistant |
| `PUT /organizations/{organization_id}/subscription/member-selection` | Choisir Admins et Agents opérationnels | JWT · O | organization_id (path) / MemberSelection | 200 UsageResponse | 403/404/422 | tenant path | [member_selection](../../app/controllers/subscription_controller.py#L159) · Compatible assistant |
| `PUT /organizations/{organization_id}/subscription/document-selection` | Choisir documents opérationnels | JWT · O | organization_id (path) / DocumentSelection | 200 UsageResponse | 403/404/422 | tenant path | [document_selection](../../app/controllers/subscription_controller.py#L172) · Compatible assistant |
| `GET /admin/subscriptions` | Liste plateforme, filtre par plan | JWT · S | skip (query), limit (query), plan (query) / — | 200 SubscriptionResponse[] | 403 | global, aucun tenant client | [admin_list](../../app/controllers/subscription_controller.py#L182) · Lecture seule |
| `GET /admin/subscriptions/{organization_id}` | Détail abonnement d’une organisation | JWT · S | organization_id (path) / — | 200 SubscriptionResponse | 403/404 | organisation cible, droit global | [admin_detail](../../app/controllers/subscription_controller.py#L197) · Lecture seule |

### Accueil et santé

| Opération | Objectif | Auth et rôle | Paramètres / requête | Succès / réponse | Erreurs principales | Scope | Source et frontend |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `GET /` | Réponse d’accueil API | sans JWT · Public | — / — | 200 JSON non typé | — | global, aucun tenant client | [accueil](../../app/main.py#L74) · Aucun écran métier |
| `GET /health` | Disponibilité minimale de FastAPI | sans JWT · Public | — / — | 200 JSON non typé | — | global, aucun tenant client | [verifier_etat](../../app/main.py#L82) · Conserver sonde publique minimale |

FastAPI enregistre également `GET/HEAD /openapi.json`, `/docs`, `/docs/oauth2-redirect` et `/redoc`. Ces routes de framework publiques servent OpenAPI et les interfaces techniques. Elles ne créent aucune ressource. Leur exposition en production doit être décidée séparément.

## Contrats à ajouter ou formaliser

Ces routes sont **proposées**. Les noms et détails destinés à la UI seront gelés après décision métier, dans les missions identifiées. Chaque contrat privé doit vérifier la capacité serveur et l’organisation issue de la route ou de la ressource. Les ID fournis ne constituent jamais une preuve d’autorisation.

| Mission | Méthode et chemin cibles | Auth, entrée, sortie et erreurs |
| --- | --- | --- |
| A2 | `GET /public/organizations` | Public. `q`, `cursor`, `limit` bornés → page `PublicOrganization` active, stable, sans contact interne. 400/429. |
| A2 | `GET /public/organizations/{slug}` | Public. Slug validé → nom, slug, type, description publiable et logo géré. 404 uniforme pour absent/inactif. |
| A2 | `POST /public/organizations/{slug}/tickets` | Public. `{email,subject,description,name?,locale}` et clé de déduplication si retenue → 202 accusé uniforme. 422, 429. Aucun ID interne et canal fixé au serveur. |
| A2 | `POST /public/ticket-confirmations` | Jeton dédié dans le corps. Confirme le dépôt une seule fois et réserve le quota uniquement avec le ticket. 200/202, 409 quota, 410 générique. |
| A2 | `POST /public/ticket-tracking/exchange` | Jeton dédié dans le corps → session de suivi à portée d’un ticket et courte durée. 401/410 sans détails d’existence, 429. |
| A2/A3 | `GET /public/ticket-tracking/current` | Session de suivi → `PublicTicket {reference,status,created_at,events,published_response?}`. Événements publics et horodatés. 401/404. |
| A2 | `POST /public/ticket-tracking/recovery` | `{slug,email,reference?}` selon politique approuvée → 202 uniforme, rotation par email si éligible et 429. |
| A2 | `PUT /organizations/{organization_id}/logo` | Owner. Multipart image bornée, réencodée → référence publique gérée. 403/404/413/422. URL du portail dérivée du slug. |
| A2/B3 | `GET /auth/me`, `POST /auth/refresh`, `POST /auth/logout` | Profils, capacités tenant et informations de session avec le mécanisme approuvé. 401/403. Rotation, révocation et protection CSRF si cookie. |
| A3 | `GET /tickets/{ticket_id}/events` avec `organization_id` | Membre habilité et Agent affecté pour lecture Agent. `cursor,limit` → événements internes filtrés, acteur minimal. 403/404. |
| A3 | Formaliser `PATCH /tickets/{ticket_id}/status` et `.../assign` | JWT et capacité requise. Version attendue, motif si nécessaire, événement horodaté. 409 conflit ou transition interdite. |
| A3 | `POST /tickets/{ticket_id}/answers/{answer_id}/publish` | Agent affecté, réponse révisée ou manuelle conforme → version publiée. Idempotence, 403/404/409. Distinguer visibilité client et revue de proposition. |
| A3 | Formaliser `GET /tickets/{ticket_id}/classification` et `GET /tickets/{ticket_id}/processing` | Agent affecté ou superviseur habilité. Enum de traitements, tentative et dates, résultats éventuellement nuls, erreur courte, possibilité de relance. 403/404/409. |
| A4 | `GET /organizations/{organization_id}/statistics`, `GET /me/ticket-statistics` | JWT, rôle et plan pour les indicateurs avancés, identité courante pour stats personnelles. Fenêtre UTC et filtres bornés → agrégats, dénominateurs et dates. 403/404/422. |
| A4 | `GET /admin/statistics` | S. Fenêtre et filtres validés → agrégats sans contenu ni identité client. 403/422. |
| A4 | `GET /organizations/{organization_id}/exports/{format}`, `GET /admin/exports/{format}` | Rôle/plan ou S pour agrégats plateforme. Format CSV/PDF et filtres en liste blanche. 403/404/422. Pas d’adresses ni textes privés dans les exports plateforme. |
| A4 | `GET /organizations/{organization_id}/subscription/payments/{payment_id}/receipt` | O, et S seulement si cette lecture est validée. Données tenant, référence et montant immuable, mention simulée. `application/pdf`, 403/404. |
| A5 | `GET /notifications`, `PATCH /notifications/{id}/read`, `POST /notifications/read-all` | Destinataire courant. Cursor, limite, unread et éventuel tenant. `{items,next_cursor,unread_count}`, action idempotente, 404 uniforme hors destinataire. |
| A6 | `GET /admin/monitoring` | S. Statuts available/unavailable/degraded/unknown, checked_at, latence agrégée et code court. 403. Aucune URL interne ou stack trace. |
| A6 | `GET /admin/audit-events`, `GET /admin/memberships` | S. Paginés, filtres d’organisation, action/rôle, période et état. DTO spécialisés et minimaux. 403/422. |
| A6 | `POST /admin/organizations/{organization_id}/activate` | S, motif et conditions de réactivation validées. Événement d’audit et organisation minimale. 403/404/409. |

Les notifications client passent par les événements publics et le mail vérifié. Le centre In-App concerne les comptes connectés. Le polling utilise un curseur stable, ralentit en arrière-plan et reprend après focus. L’annuaire, le suivi et les réponses publiques ont des DTO distincts. Les écrans Admin/Owner limitent la connaissance à la gestion des documents, tandis que le service RAG reste disponible selon le rôle.

## Règles d’intégration frontend

- Générer les types TypeScript à partir de l’OpenAPI, puis vérifier les contrats d’erreur qui ne sont pas déclarés. L’API actuelle alterne `detail` texte, objet métier et tableau pour 422, dont `loc`, `type` et `msg`. Prévoir une normalisation côté client et un futur format `{code,message,fields?,request_id?}`. Ne pas afficher les diagnostics du serveur.
- Axios envoie les identifiants en respectant chemin et query. La création de ticket historique utilise `organization_id` query. Le profil, les rôles et capacités sont mis à jour lors d’un changement de tenant. Les clés TanStack Query comportent l’utilisateur, le tenant et les filtres. Purger le cache privé au logout et entre deux identités externes.
- Connexion existante en formulaire URL-encoded avec champ `username` pour l’email. Enclencher au plus un refresh concurrent si ce mécanisme est approuvé. Préférer même origine, sinon CORS explicite. Ne jamais enregistrer les jetons dans les logs ou dans des clés de cache et ne pas les conserver dans localStorage.
- `TicketCreate` demande nom, email, sujet, description et accepte un canal. `TicketResponse` contient données demandeur, attribution, champs IA et dates. Les DTO publics proposés n’en héritent pas. Les statuts après A3 sont pending/in_progress/resolved/closed et les états de génération/révision sont indépendants. Conserver les valeurs inconnues et nulles dans l’affichage de l’IA.
- Prix `Decimal` sérialisé en chaîne et devise MAD. Checkout envoie uniquement `result` et un `Idempotency-Key` gardé pour le rejeu du même essai. Un 200 avec `status=failed` est un échec métier enregistré. L’assistant de conformité utilise les identifiants d’adhésion/document, et les erreurs de quota en 409 servent à actualiser les droits.
- Pour les listes à offset actuelles, conserver `skip` et `limit` et représenter l’absence de total. Pour les nouveaux flux, cursor opaque. Dates ISO-8601 UTC à stocker et format local à afficher. Pour l’éditeur, utiliser texte échappé tant que le format enrichi n’est pas filtré côté serveur.

Voir [l’audit](audit-backend.md) et [la feuille de route](implementation-roadmap.md).

## Mise à jour après A2

Le tableau A1 demeure le relevé du commit d’audit. A2 livre les neuf opérations publiques et d’upload listées dans le [contrat A2](mission-a2-public-portal.md#api-livrée). Le dépôt historique `POST /tickets/` exige désormais JWT et adhésion opérationnelle, retourne 202 et requiert la même confirmation que le portail. `GET /tickets/` accepte `unassigned=true` pour Owner/Admin. `PATCH /organizations/{organization_id}` expose `public_description` et le logo est modifié via multipart dédié. Le changement de mot de passe rend le JWT antérieur invalide. Les contrats effectivement livrés en A3 sont détaillés ci-dessous. Les contrats livrés en A4 figurent en fin de document. Les contrats A5 livrés figurent à la suite d’A4. Les contrats livrés en A6 figurent à la suite d’A5.

## Contrats livrés en A3

Les routes privées utilisent un JWT et `organization_id` en query. Un Agent opérationnel ne voit que ses tickets. Admin et Owner voient les tickets et archives du tenant. Les statuts sont `pending`, `in_progress`, `resolved` et `closed`. Un Agent peut ouvrir le détail d’une archive qui lui reste affectée. La liste `GET /tickets/deleted` est réservée à Admin et Owner.

| Méthode et URL | Requête et accès | Réponse et erreurs |
|---|---|---|
| `PATCH /tickets/{id}/assign` | Admin/Owner, `{assigned_to}` vers un Agent opérationnel du tenant | 200 `TicketResponse`, 403 rôle, 404 périmètre, 409 ticket inactif, 422 destinataire inéligible |
| `PATCH /tickets/{id}/status` | `{status, reason?}`. Agent affecté pour démarrer, Agent affecté ou superviseur pour clôturer, superviseur et motif pour rouvrir | 200 `TicketResponse`, 409 `invalid_transition`, 422 `reason_required` |
| `DELETE /tickets/{id}` | Admin/Owner, `reason` en query, ticket clôturé | 200 `TicketResponse`, 403 `archive_forbidden`, 409 `archive_conflict`, 422 motif |
| `PATCH /tickets/{id}/restore` | Admin/Owner, archive clôturée | 200 `TicketResponse`, 403/404/409 |
| `GET /tickets/{id}/events` | Lecture privée, `cursor=0`, `limit=50` (1–100) | 200 `{items,next_cursor}`, tri croissant par ID exclusif. Chaque événement contient ID, tenant, ticket, type, horodatage, acteur, détails et visibilité. 403/404/422 |
| `GET /tickets/{id}/processing` | Lecture privée | 200 `{state,stage,attempts,result,error_code,due_at}`, ou `{state:"skipped",result:"not_scheduled"}`. 403/404 |
| `POST /tickets/{id}/processing/retry` | Ticket actif avec Agent opérationnel, accès privé | 202 même DTO, 409 `processing_conflict` ou `processing_ineligible`. Reprise de l’étape enregistrée |
| `POST /tickets/{id}/answers/manual` | Agent affecté, `{text}` ou `{content}` | 201 `TicketAnswerResponse`, brouillon privé, 403/404/422 |
| `POST /tickets/{id}/answers/{answer_id}/validate` | Agent affecté, cycle actif, brouillon manuel ou proposition acceptée/corrigée | 200 `TicketAnswerResponse`, 403/404/409 `answer_not_validatable`. Rejeu stable |
| `POST /tickets/{id}/answers/{answer_id}/publish` | Agent affecté, sans corps, réponse validée du cycle courant | 200 `{publication_id,published_at}`. Même réponse du même cycle renvoie le même résultat. 403 `publish_forbidden`, 404, 409 `publication_conflict` ou `answer_not_publishable` |
| `GET /public/ticket-tracking/current` | Session A2 `Tracking-Session` | 200 avec `published_response` et `published_content` issus du dernier instantané, événements publics autorisés. Fonctionne pour les archives. 401 pour une session invalide |

Le type enrichi est un tableau de blocs `{kind,runs}` de type `paragraph`, `ordered_item` ou `unordered_item`. Une séquence contient `text`, les marques facultatives `bold`, `italic` et `underline`, et un lien HTTPS facultatif sans identifiants. Le frontend doit créer des nœuds texte et appliquer uniquement ces marques. La réponse publique est un instantané par cycle. Les événements publics excluent auteurs, notes, scores et sources internes.

Un verrou par organisation puis par ticket sérialise les mutations. La publication vérifie de nouveau l’attribution et la validation dans cette transaction. Les anciennes routes de revue, de classification et de réponse suivent les contrôles A3. En particulier, `PATCH …/response` enregistre un brouillon privé, et `POST …/classify` et `POST …/answers/generate` demandent un traitement différé. Un appel de statut seul ne peut pas résoudre un ticket.

### Révision métier du ticket

`TicketResponse.business_version` est un entier initialisé à 1. Les requêtes suivantes exigent `expected_version` en query, entier ≥ 1, en plus de `organization_id`.

| Mutations | Paramètres ou corps |
|---|---|
| `PUT /tickets/{id}` | `TicketUpdate` admet `category`, `intent`, `urgency` et `language`. Une valeur explicite `null` efface le champ. Corps vide ou champs inconnus en 422. |
| `PATCH /tickets/{id}/assign`, `PATCH /tickets/{id}/status` | Corps habituels. Motif de réouverture maintenu. |
| `DELETE /tickets/{id}`, `PATCH /tickets/{id}/restore` | L’archivage exige toujours `reason` en query. |
| `PATCH /tickets/{id}/response`, `POST /tickets/{id}/answers/manual` | Création d’un brouillon privé. Corps habituels. |
| `POST /tickets/{id}/answers/{answer_id}/{accept,correct,reject,validate,publish}` | Corps habituels. Validation et publication restent distinctes. |
| `POST /tickets/{id}/classify`, `POST /tickets/{id}/processing/retry`, `POST /tickets/{id}/answers/generate` | Relances, sans corps. La mise en file ne vaut pas publication. |

Une version absente ou invalide renvoie 422. Après le contrôle du périmètre et sous les verrous du ticket, une version divergente renvoie HTTP 409 avec `detail.code = "stale_ticket_version"`. Les contrôles de permissions, de transition et de disponibilité restent applicables. La version augmente lors des mutations métier, notamment des réaffectations automatiques et des relances demandées par un utilisateur. Le passage d’une étape IA à l’autre, les tentatives automatiques et l’enregistrement d’un résultat du worker la laissent inchangée. Une affectation sans changement et une validation déjà enregistrée avec la bonne version la laissent également inchangée. Un rejeu autorisé de la même publication du cycle courant renvoie le même identifiant et le même horodatage même si la version envoyée est celle de la première demande. Le rejeu respecte toujours les droits courants et la disponibilité de la route sur le ticket.

Le frontend capture la version du ticket au moment où l’Agent ou le superviseur ouvre l’action, puis l’envoie avec la décision. Après succès, il utilise la version du `TicketResponse` ou recharge le ticket si la réponse est un DTO de traitement, de réponse ou de publication. À réception de `stale_ticket_version`, il recharge le ticket et ses données liées, conserve la saisie locale et demande de réexaminer la décision avant une nouvelle action. Une actualisation en arrière-plan ne doit pas remplacer la version associée à un formulaire déjà ouvert.

Une correction de classification ou une relance à l’étape de classification renseigne `obsolete_at` sur les propositions IA dépendantes du cycle en cours. Elles restent dans l’historique. Les opérations de revue, validation et publication les refusent avec `409 answer_stale`. Une dépendance RAG qui a changé peut entraîner `409 answer_sources_changed` avant validation ou publication. Les réponses manuelles, les corrections humaines et les instantanés déjà publiés sont conservés.

## Contrats livrés en A4

Les cinq routes statistiques et exports acceptent `start` et `end` au format `YYYY-MM-DD`. Elles filtrent les événements à partir de minuit UTC de `start` inclus et jusqu’à minuit UTC de `end` exclu. La période couvre entre 1 et 366 jours. Par défaut, `end` vaut demain en UTC et `start` vaut 30 jours avant `end`. Les routes avec une liste récente acceptent `limit` de 1 à 25, par défaut 10. Une période invalide renvoie 422.

| GET | Accès | Réponse |
|---|---|---|
| `/organizations/{organization_id}/statistics` | Admin ou Owner opérationnel | `OrganizationStatistics` avec `tickets`, `operational_tickets`, `recent_tickets`, `operational_members`, `documents`, `usage` et `advanced` (nul en Free). Accepte `limit`. |
| `/me/ticket-statistics` | Agent opérationnel, `organization_id` requis en query | `PersonalStatistics` avec `tickets`, `operational_tickets`, `recent_activity` et `advanced` (nul en Free). Accepte `limit`. |
| `/admin/statistics` | Superadmin | `PlatformStatistics` avec agrégats de comptes, adhésions, demandes, offres, abonnements, paiements simulés et tickets. |
| `/organizations/{organization_id}/exports/{format}` | Admin ou Owner opérationnel, Pro | Export des mêmes indicateurs. `format` vaut `csv` ou `pdf`. Accepte `limit`. |
| `/admin/exports/{format}` | Superadmin | Export des mêmes agrégats plateforme en CSV ou PDF. |
| `/organizations/{organization_id}/subscription/payments/{payment_id}/receipt` | Owner opérationnel, Free ou Pro | PDF d’un paiement simulé réussi du tenant. `payment_id` numérique. |

Sans JWT valide, réponse 401. Le service renvoie 403 pour un rôle insuffisant, un état non opérationnel ou un export Free (`export_requires_pro`). Un tenant hors périmètre peut renvoyer 404. Un paiement échoué, absent ou d’un autre tenant renvoie `404 receipt_not_found` pour un Owner autorisé sur le tenant demandé. Les PDF renvoient 503 (`pdf_unavailable`) si ReportLab manque. Un export trop volumineux renvoie `422 export_too_large`. Les téléchargements utilisent `Content-Disposition: attachment` et `Cache-Control: private, no-store`. Le CSV utilise UTF-8 avec BOM et le séparateur point-virgule.

Les dates, dénominateurs, règles d’attribution et exclusions sont définis dans le [rapport A4](mission-a4-statistics-exports-receipts.md).

### Archives, compteurs IA et disponibilité des données

Dans les trois périmètres, `tickets` est le volume des tickets créés dans la fenêtre, archives incluses. Les ventilations reflètent le statut, l’urgence et l’affectation enregistrés à la consultation. `operational_tickets` est le stock courant des tickets non archivés et couvre toutes les dates de création. Le stock personnel reste limité aux tickets attribués à l’Agent. `recent_tickets` et `recent_activity` restent bornés à la période et excluent les archives. Les quotas mensuels utilisent le compteur d’admission, indépendant de la sélection de dates et de l’archivage.

`advanced.ai` expose `failed_attempts` (événements d’échec), `exhausted_runs` (sous-ensemble des tentatives qui terminent un traitement) et `failed_proposals` (propositions enregistrées à l’état `failed`). Ces compteurs se recoupent potentiellement et ne sont pas additionnés. Le taux reste `accepted / reviewed`, où `reviewed` inclut les décisions acceptées, corrigées et rejetées, avec `null` si aucune décision n’est présente.

Le reçu conserve le montant, la devise, la référence, l’opération et l’horodatage enregistrés. Le plan provient de l’historique lié au paiement. En l’absence de cet historique, le reçu affiche « Indisponible ». Le nom d’organisation est celui du profil courant. Les PDF préservent les accents français et affichent `?` pour les caractères hors de l’encodage pris en charge. Les CSV gardent le texte Unicode.


## Contrats livrés en A5

| Méthode et chemin | Paramètres | Succès |
|---|---|---|
| `GET /notifications` | `organization_id?`, `scope?` (`organization`, `personal`, `platform`), `unread?` booléen, `cursor?` entier strictement positif, `limit=30` (1–100) | 200 `{items, next_cursor, unread_count}`. Tri par ID décroissant et curseur exclusif. Le compteur correspond au périmètre visible avant filtre de lecture et pagination. |
| `PATCH /notifications/{notification_id}/read` | Aucun corps | 200 notification avec `read_at`. Le rejeu conserve l’horodatage initial. 404 uniforme si la notification est absente ou inaccessible. |
| `POST /notifications/read-all` | `organization_id?`, `scope?`, aucun corps | 200 `{updated}`, nombre de notifications auparavant non lues. Un rejeu sans nouvelles notifications renvoie zéro. |

Chaque notification expose `id`, `event_key`, `organization_id`, `ticket_id`, `scope`, `kind`, `data`, `created_at` et `read_at`. Seule l’identité JWT détermine le destinataire. Sans authentification, les routes renvoient 401. Les paramètres invalides renvoient 422. Les notifications d’organisation exigent une adhésion active, non suspendue, avec le rôle requis dans une organisation active. Un Agent doit toujours être affecté au ticket des notifications qui en dépendent. Les notifications de plateforme exigent le rôle Superadmin actuel et ne confèrent aucun droit sur les contenus des organisations. Les notifications personnelles concernent les décisions sur les demandes présentées par le compte.

La liste porte `Cache-Control: private, no-store`. Le client traite `next_cursor=null` comme fin de liste. Il conserve le même périmètre pour les pages d’un flux et déduplique par `id`. Il recharge le compteur après lecture ou changement de tenant, et traduit `kind` à partir de `data`. Les identifiants de ressources ne remplacent jamais les contrôles d’accès des routes de détail.

La création et le renvoi d’invitation conservent HTTP 201/200 lorsque la demande d’envoi a été enregistrée. L’état SMTP n’est plus un résultat de l’action HTTP. Les liens et réponses publiques A2/A3 conservent leurs contrats existants. Voir [le rapport A5](mission-a5-notifications-emails.md).


### Compatibilité des liens d’invitation

Les invitations antérieures à A5 restent vérifiées avec leur empreinte SHA-256 et leur expiration enregistrées. Le lien frontend reste `/accept-invitation?token=…`. Le frontend doit lire le paramètre en mémoire puis le retirer immédiatement avec `history.replaceState`, avant l’analytique ou le chargement de ressources tierces. Configurer `Referrer-Policy: no-referrer` sur cette page et exclure la query string de ses journaux d’accès. Les opérations d’acceptation, d’inscription ou de réactivation transmettent toujours le jeton dans le corps POST, sans l’enregistrer dans le stockage navigateur ou les logs. Les parcours de suivi client conservent leur fragment A2/A3.


## Contrats livrés en A6

Les quatre routes exigent un JWT et un Superadmin actif. Sans authentification valide, réponse 401. Sans privilège, réponse 403. Un filtre ou corps invalide renvoie 422.

| Méthode et chemin | Entrées | Réponse |
|---|---|---|
| `GET /admin/monitoring` | Aucune cible de sonde fournie par le client | 200 `{generated_at,stale,components}`. Chaque composant expose `key,state,checked_at,code,latency_ms,counts`. Valeurs `available,degraded,unavailable,unknown`. Instantané périmé en `unknown`. 503 générique si l’authentification ne peut pas être vérifiée ou si aucun instantané n’est disponible. `Cache-Control: private, no-store`. |
| `GET /admin/audit-events` | `organization_id?, actor_id?, action?, resource_type?, resource_id?, start?, end?, cursor?, limit=30`. Dates avec fuseau, fenêtre `[start,end)` de 366 jours maximum, 30 jours par défaut. Limite 1–100. | 200 `{items,next_cursor}` par `occurred_at,id` décroissants. Identifiants, acteur, action, résultat, provenance et métadonnées autorisées. Conserver les mêmes filtres et dates pour parcourir un même flux. |
| `GET /admin/memberships` | `organization_id?, user_id?, role?, membership_active?, quota_suspended?, cursor?, limit=30`. Limite 1–100. | 200 `{items,next_cursor}` par ID décroissant. Identifiants, rôle, date d’adhésion et états séparés du compte, de l’organisation et de l’adhésion. Aucun email ou contenu de tenant. |
| `POST /admin/organizations/{organization_id}/activate` | Corps `{reason_code}` parmi `administrative_review`, `compliance_resolved`, `operations_restored`. | 200 `{organization_id,is_active,activated_at,audit_event_id}`. 404 organisation inconnue. 409 `organization_already_active` ou `owner_recovery_required`. |

La consultation administrative d’abonnement projette le plan effectif sans matérialiser l’expiration. Les mutations d’abonnement et la maintenance conservent la transition et ses notifications. Le contrat public `GET /health` reste statique. La désactivation existante conserve sa réponse et ajoute une trace d’audit interne par opération réussie. Après réactivation, les anciens accès publics et invitations en attente sont invalidés. Le client existant peut demander un nouveau lien via la récupération A2.

Voir [le rapport A6](mission-a6-monitoring-audit-security.md) pour les seuils, les métriques, les limites et le déploiement.
