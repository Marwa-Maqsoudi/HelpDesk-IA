
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_accueil():
    reponse = client.get("/")

    assert reponse.status_code == 200
    assert reponse.json() == {
        "message": "Bienvenue dans HelpDesk IA !",
        "statut": "API opérationnelle",
    }


def test_verifier_etat():
    reponse = client.get("/health")

    assert reponse.status_code == 200
    assert reponse.json() == {"status": "ok"}
