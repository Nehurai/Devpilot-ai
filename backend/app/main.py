from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.models.state import AgentState, Task
from app.workflows.planning_graph import PlanningWorkflow

app = FastAPI(title="DevPilot AI", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

planning_workflow = PlanningWorkflow()


@app.get("/")
def health() -> dict:
    return {"status": "ok", "project": "DevPilot AI"}


@app.post("/plan")
def create_plan(payload: dict) -> dict:
    issue = payload.get("issue", "")
    return planning_workflow.run(issue)
