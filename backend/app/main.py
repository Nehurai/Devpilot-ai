from __future__ import annotations

import asyncio
import json

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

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


# ─── Health ───────────────────────────────────────────────────────────────────

@app.get("/")
async def root() -> dict:
    return {"message": "Welcome to DevPilot AI", "version": settings.APP_VERSION}


# ─── Legacy endpoints (backwards compat) ─────────────────────────────────────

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


# ─── Synchronous full pipeline ────────────────────────────────────────────────

@app.post("/run-full-workflow")
async def run_full_workflow(payload: dict) -> dict:
    issue = payload.get("issue", "")
    thread_id = payload.get("thread_id", "default_thread")
    return planning_workflow.run_full(issue, thread_id)


# ─── SSE Streaming pipeline ───────────────────────────────────────────────────

@app.get("/stream-workflow")
async def stream_workflow(issue: str) -> StreamingResponse:
    """
    Server-Sent Events endpoint.  Connect with:
      EventSource('/stream-workflow?issue=...')

    Events emitted:
      agent_start  — {"agent": str, "status"?: str}
      agent_done   — {"agent": str, ...metrics}
      log          — {"message": str}
      retry        — {"attempt": int, "reason": str}
      human_gate   — {"status": "WAITING_FOR_APPROVAL", "state": {...}}
      error        — {"message": str}
      done         — {"state": {...}}
    """
    async def event_generator():
        try:
            async for chunk in planning_workflow.stream_full(issue):
                yield chunk
        except Exception as exc:
            yield f"event: error\ndata: {json.dumps({'message': str(exc)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/stream-workflow")
async def stream_workflow_post(payload: dict) -> StreamingResponse:
    """POST variant of the SSE endpoint (useful from fetch with body)."""
    issue = payload.get("issue", "")

    async def event_generator():
        try:
            async for chunk in planning_workflow.stream_full(issue):
                yield chunk
        except Exception as exc:
            yield f"event: error\ndata: {json.dumps({'message': str(exc)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ─── Human Gate ───────────────────────────────────────────────────────────────

@app.post("/approve")
async def approve_workflow(payload: dict) -> dict:
    state_payload = payload.get("state", {})
    state_payload["approval_status"] = "APPROVED"
    thread_id = payload.get("thread_id", "default_thread")
    return planning_workflow.resume_workflow(state_payload, thread_id)


@app.post("/reject")
async def reject_workflow(payload: dict) -> dict:
    state_payload = payload.get("state", {})
    feedback = payload.get("feedback", "No feedback provided.")
    state_payload["approval_status"] = "REJECTED"
    state_payload["approval_feedback"] = feedback
    thread_id = payload.get("thread_id", "default_thread")
    return planning_workflow.resume_workflow(state_payload, thread_id)
