from app.controllers.admin_controller import router as admin_router
from app.controllers.organization_logo_controller import router as organization_logo_router
from app.core.portal_security import PortalRequestBounds
from app.controllers.public_portal_controller import router as public_portal_router

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, IntegrityError, TimeoutError as DatabaseTimeout

from app.controllers.notification_controller import router as notification_router
from app.controllers.statistics_controller import router as statistics_router
from app.controllers.subscription_controller import router as subscription_router
from app.controllers.knowledge_controller import router as knowledge_router
from app.controllers.ticket_answer_controller import router as ticket_answers_router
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
    details = [
        {"loc": entry["loc"], "msg": entry["msg"], "type": entry["type"]}
        for entry in error.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": details})


@app.exception_handler(DBAPIError)
@app.exception_handler(DatabaseTimeout)
async def database_unavailable(request: Request, error):
    if request.url.path != "/admin/monitoring":
        raise error
    return JSONResponse(status_code=503, content={"detail": {
        "code": "monitoring_unavailable", "message": "Monitoring indisponible.",
    }}, headers={"Cache-Control": "private, no-store"})


@app.exception_handler(IntegrityError)
async def database_conflict(request: Request, error: IntegrityError):
    diagnostic = getattr(error.orig, "diag", None)
    if getattr(diagnostic, "constraint_name", None) != "ck_subscription_operational_quota":
        raise error
    return JSONResponse(status_code=409, content={"detail": {
        "code": "quota_changed", "message": "Le quota a changé. Actualisez l’abonnement.",
    }})


# ROUTER : TICKETS
app.add_middleware(PortalRequestBounds)
app.include_router(public_portal_router)
app.include_router(organization_logo_router)
app.include_router(tickets_router)
app.include_router(ticket_answers_router)
app.include_router(knowledge_router)
app.include_router(subscription_router)
app.include_router(statistics_router)
app.include_router(notification_router)
app.include_router(admin_router)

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
