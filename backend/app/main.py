from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import settings
from app.models.context import AgentContext
from app.models.task import Task
from app.workflows.planning_graph import PlanningWorkflow

app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
planning_workflow = PlanningWorkflow()


@app.get("/")
async def root() -> dict:
    return {"message": "Welcome to DevPilot AI", "version": settings.APP_VERSION}


@app.post("/plan")
async def create_plan(payload: dict) -> dict:
    issue = payload.get("issue", "")
    return planning_workflow.run(issue)


@app.post("/generate-file")
async def generate_file(payload: dict) -> dict:
    issue = payload.get("issue", "")
    task = Task(**payload.get("task", {}))
    context_payload = payload.get("context") or {}
    context = AgentContext(**context_payload)
    return planning_workflow.generate_file(issue=issue, task=task, context=context)


@app.post("/run-full-workflow")
async def run_full_workflow(payload: dict) -> dict:
    issue = payload.get("issue", "")
    return planning_workflow.run_full(issue)


@app.post("/approve")
async def approve_workflow(payload: dict) -> dict:
    state_payload = payload.get("state", {})
    state_payload["approval_status"] = "APPROVED"
    return planning_workflow.resume_workflow(state_payload)


@app.post("/reject")
async def reject_workflow(payload: dict) -> dict:
    state_payload = payload.get("state", {})
    feedback = payload.get("feedback", "No feedback provided.")
    state_payload["approval_status"] = "REJECTED"
    state_payload["approval_feedback"] = feedback
    return planning_workflow.resume_workflow(state_payload)

