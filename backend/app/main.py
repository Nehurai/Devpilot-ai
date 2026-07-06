from fastapi import FastAPI

from app.config.settings import settings
from app.workflows.planning_graph import PlanningWorkflow

app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION)
planning_workflow = PlanningWorkflow()


@app.get("/")
async def root() -> dict:
    return {"message": "Welcome to DevPilot AI", "version": settings.APP_VERSION}


@app.post("/plan")
async def create_plan(payload: dict) -> dict:
    issue = payload.get("issue", "")
    return planning_workflow.run(issue)
