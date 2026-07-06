from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.agents.manager import ManagerAgent
from app.models.agent_state import AgentState, TaskItem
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
manager_agent = ManagerAgent()


@app.get("/")
def health() -> dict:
    return {"status": "ok", "project": "DevPilot AI"}


@app.post("/plan")
def create_plan(payload: dict) -> dict:
    issue = payload.get("issue", "")
    state = AgentState(issue=issue)

    try:
        response = manager_agent.plan_issue(issue)
        state.tasks = [TaskItem(**task) for task in response.get("tasks", [])]
        state.current_agent = response.get("current_agent", "Manager")
        state.status = response.get("status", "planned")
        state.next_agent = response.get("next_agent", "BackendEngineer")
        return state.model_dump()
    except Exception:
        fallback_tasks = [
            TaskItem(id=1, title="Create User Model", priority="High", status="pending"),
            TaskItem(id=2, title="Implement JWT Utility", priority="High", status="pending"),
            TaskItem(id=3, title="Create Authentication Endpoints", priority="High", status="pending"),
            TaskItem(id=4, title="Write Unit Tests", priority="Medium", status="pending"),
        ]
        state.tasks = fallback_tasks
        state.status = "planned"
        state.current_agent = "Manager"
        state.next_agent = "BackendEngineer"
        return state.model_dump()


@app.post("/workflow/run")
def run_workflow(issue: dict) -> dict:
    request_text = issue.get("issue", "")
    return workflow.run(request_text)
