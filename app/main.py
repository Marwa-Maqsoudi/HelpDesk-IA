
from fastapi import FastAPI

from app.controllers.ticket_controller import router as tickets_router

app = FastAPI(
    title="HelpDesk IA",
    description="Support client assisté par intelligence artificielle",
    version="0.1.0",
)


# ==========================================
# ROUTER : TICKETS
# ==========================================

app.include_router(tickets_router)


@app.get("/")
def accueil():
    return {
        "message": "Bienvenue dans HelpDesk IA !",
        "statut": "API opérationnelle",
    }


@app.get("/health")
def verifier_etat():
    return {"status": "ok"}
