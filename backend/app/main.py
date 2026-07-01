from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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


@app.post("/workflow/run")
def run_workflow(issue: dict) -> dict:
    request_text = issue.get("issue", "")
    return workflow.run(request_text)
