from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.models.agent_state import AgentState
from app.workflows.issue_workflow import DevPilotWorkflow

app = FastAPI(title="DevPilot AI", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

workflow = DevPilotWorkflow()


@app.get("/")
def health() -> dict:
    return {"status": "ok", "project": "DevPilot AI"}


@app.post("/plan")
def create_plan(payload: dict) -> dict:
    issue = payload.get("issue", "")
    state = AgentState(issue=issue)

    tasks = []
    normalized = issue.strip().lower()
    if "jwt" in normalized or "auth" in normalized:
        tasks = [
            "Design authentication flow",
            "Implement auth middleware",
            "Add tests for auth",
            "Document auth usage",
        ]
    else:
        tasks = [
            "Break down the feature request",
            "Implement the core change",
            "Validate the change",
            "Document the result",
        ]

    state.tasks = tasks
    state.status = "planned"
    state.current_agent = "Planner"
    state.next_agent = "BackendEngineer"
    return state.model_dump()


@app.post("/workflow/run")
def run_workflow(issue: dict) -> dict:
    request_text = issue.get("issue", "")
    return workflow.run(request_text)
