
from fastapi import FastAPI

app = FastAPI(
    title="HelpDesk IA",
    description="Support client assisté par intelligence artificielle",
    version="0.1.0",
)


@app.get("/")
def accueil():
    return {
        "message": "Bienvenue dans HelpDesk IA !",
        "statut": "API opérationnelle",
    }


@app.get("/health")
def verifier_etat():
    return {"status": "ok"}
