# DevPilot AI

DevPilot AI is an autonomous software engineering team MVP that turns a GitHub-style issue into a structured engineering workflow.

## What is included
- A backend workflow engine that plans work for an issue
- A simple API endpoint to run the workflow
- A minimal frontend demo page to submit issues

## Run locally

### Backend
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
Open [frontend/index.html](frontend/index.html) in a browser, or serve it with any static file server.

## Verification
Run the tests:
```bash
cd backend
python -m unittest discover -s tests -v
```
