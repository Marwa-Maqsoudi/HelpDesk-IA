
from fastapi import FastAPI

from app.controllers.ticket_controller import router as tickets_router

from app.controllers.organization_controller import router as organizations_router
from app.controllers.organization_request_controller import router as organization_requests_router

from app.controllers.organization_invitation_controller import router as organization_invitations_router

from app.controllers.organization_member_controller import router as organization_members_router

from app.controllers.user_controller import router as users_router
from app.controllers.auth_controller import router as auth_router

app = FastAPI(
    title="HelpDesk IA",
    description="Support client assisté par intelligence artificielle",
    version="0.1.0",
)


# ROUTER : TICKETS
app.include_router(tickets_router)

# ROUTER :ORGANIZATIONS
app.include_router(organizations_router)

# ROUTER : ORGANIZATION REQUESTS
app.include_router(organization_requests_router)

# ROUTER : ORGANIZATION INVITATIONS
app.include_router(organization_invitations_router)

# ROUTER : ORGANIZATION MEMBERS
app.include_router(organization_members_router)

# ROUTER : USERS
app.include_router(users_router)

# ROUTER : AUTHENTICATION
app.include_router(auth_router)


@app.get("/")
def accueil():
    return {
        "message": "Bienvenue dans HelpDesk IA !",
        "statut": "API opérationnelle",
    }


@app.get("/health")
def verifier_etat():
    return {"status": "ok"}
