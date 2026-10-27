# HelpDesk IA

**Support client assisté par intelligence artificielle**

## Présentation

HelpDesk IA est une application de support client qui aide les agents à traiter les tickets, à identifier les demandes des clients et à proposer des réponses à partir d'une base de connaissances, avec les sources utilisées.

L'agent conserve la décision finale : il peut valider, corriger ou rejeter une réponse proposée.

## Technologies

- Python 3.13
- FastAPI
- PostgreSQL
- scikit-learn
- Git et GitHub
- Docker

## Prérequis

- Python 3.13
- Git
- Visual Studio Code (recommandé)

## Installation locale

### 1. Cloner le dépôt

```powershell
git clone https://github.com/Marwa-Maqsoudi/HelpDesk-IA.git
cd HelpDesk-IA
```

### 2. Créer l'environnement virtuel

```powershell
py -3.13 -m venv .venv
```

### 3. Activer l'environnement sous Windows

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Installer les dépendances

```powershell
python -m pip install -r requirements.txt
```

### 5. Lancer l'API

```powershell
python -m uvicorn app.main:app --reload
```

### 6. Consulter la documentation de l'API

Ouvrir dans le navigateur :

- http://127.0.0.1:8000/
- http://127.0.0.1:8000/health
- http://127.0.0.1:8000/docs

## Tests

Dans le terminal :

```powershell
python -m pytest -v
```

## Équipe

- Marwa Maqsoudi
- Safaa Mounkid
- Hafssa Bouam

## Statut du projet

Initialisation du projet et première API FastAPI opérationnelles. Les fonctionnalités métier seront développées progressivement.
