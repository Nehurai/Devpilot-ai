# DevPilot AI

DevPilot AI is an autonomous software engineering team MVP that turns a software issue into a structured plan and generates backend source files for selected tasks.

## v0.3 MVP

Current flow:

```text
Browser
-> Next.js
-> POST /plan
-> FastAPI
-> ManagerAgent
-> PlannerAgent
-> Gemini
-> Execution Plan
-> Select Backend Task
-> POST /generate-file
-> BackendEngineerAgent
-> Source File
-> Browser
```

## What Is Included

- `PlannerAgent` for converting an issue into structured tasks
- `ManagerAgent` for creating `AgentState`, coordinating the planner, and deciding the next agent
- LangGraph planning workflow
- FastAPI `POST /plan` endpoint
- FastAPI `POST /generate-file` endpoint
- Next.js dashboard for generating and viewing execution plans
- Backend Engineer agent for generating one source file from one task
- Sandboxed filesystem service for generated files
- Generated files panel in the dashboard
- Execution timeline for agent observability
- Unit tests for parser, planner, manager, backend engineer, filesystem, and API behavior

## Run Locally

### Backend

```powershell
cd backend
python -m venv ..\.venv
..\.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

The backend runs at:

```text
http://127.0.0.1:8000
```

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

The dashboard runs at:

```text
http://localhost:3000
```

If your backend runs somewhere else, create `frontend/.env.local`:

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

## API

### Generate Plan

```http
POST /plan
Content-Type: application/json
```

```json
{
  "issue": "Build JWT Authentication"
}
```

Response shape:

```json
{
  "issue": "Build JWT Authentication",
  "tasks": [],
  "generated_files": [],
  "logs": [],
  "timeline": [
    {
      "agent": "Planner",
      "status": "completed",
      "started_at": "2026-07-09T00:00:00+00:00",
      "ended_at": "2026-07-09T00:00:01+00:00",
      "duration_ms": 1000
    }
  ],
  "current_agent": "Manager",
  "next_agent": "BackendEngineer",
  "status": "planned"
}
```

### Generate One Backend File

```http
POST /generate-file
Content-Type: application/json
```

```json
{
  "issue": "Build JWT Authentication",
  "task": {
    "id": 2,
    "title": "JWT Utility",
    "priority": "HIGH",
    "status": "PENDING",
    "owner": "BackendEngineer",
    "estimated_minutes": 60,
    "depends_on": [1]
  },
  "context": {
    "project_type": "FastAPI REST API",
    "language": "Python",
    "framework": "FastAPI",
    "coding_style": "Small, typed modules with clear names and minimal dependencies",
    "output_directory": "generated"
  }
}
```

Response includes:

```json
{
  "status": "file_generated",
  "generated_files": [
    {
      "path": "C:\\Users\\hp\\OneDrive\\Desktop\\Devpilot-ai\\backend\\generated\\src\\auth\\jwt.py",
      "status": "CREATED",
      "agent": "BackendEngineer",
      "task_id": 2
    }
  ]
}
```

## Verification

```powershell
cd backend
python -m pytest
```

Expected:

```text
19 passed
```
