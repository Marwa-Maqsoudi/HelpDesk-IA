
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.controllers.knowledge_controller import router as knowledge_router
#from app.controllers.ticket_answer_controller import router as ticket_answers_router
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


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError):
    # Validation errors can otherwise echo submitted credentials and tokens.
    details = [
        {"loc": entry["loc"], "msg": entry["msg"], "type": entry["type"]}
        for entry in error.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": details})


# ROUTER : TICKETS
app.include_router(tickets_router)
#app.include_router(ticket_answers_router)
app.include_router(knowledge_router)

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
