from __future__ import annotations
import json
import os
import asyncio
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sse_starlette.sse import EventSourceResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from src.safety.guard import check as safety_check
from src.classifier import classify
from src.agents.portfolio_health import run as portfolio_health_run

load_dotenv()

app = FastAPI(title="Valura AI", version="1.0.0")

PIPELINE_TIMEOUT = 30  # seconds


# ---------------------------------------------------------------------------
# Request schema
# ---------------------------------------------------------------------------

class QueryRequest(BaseModel):
    query: str
    user: dict = {}
    history: list[str] = []
    session_id: str = ""


# ---------------------------------------------------------------------------
# Stub response for unimplemented agents
# ---------------------------------------------------------------------------

def stub_response(agent: str, entities: dict, intent: str) -> dict:
    return {
        "type": "stub",
        "classified_intent": intent,
        "extracted_entities": entities,
        "target_agent": agent,
        "message": (
            f"The {agent} agent is not yet implemented in this build. "
            f"Your query has been classified correctly and would be routed here in production."
        ),
    }


# ---------------------------------------------------------------------------
# SSE stream generator
# ---------------------------------------------------------------------------

async def stream_response(query: str, user: dict, history: list[str]) -> AsyncGenerator[dict, None]:

    # Step 1 — Safety guard
    verdict = safety_check(query)
    if verdict.blocked:
        yield {
            "event": "error",
            "data": json.dumps({
                "type": "blocked",
                "category": verdict.category,
                "message": verdict.message,
            })
        }
        return

    # Step 2 — Classify intent
    try:
        result = classify(query, history=history)
    except Exception as exc:
        yield {
            "event": "error",
            "data": json.dumps({"type": "classifier_error", "message": str(exc)})
        }
        return

    # Emit classification metadata
    yield {
        "event": "metadata",
        "data": json.dumps({
            "agent": result.agent,
            "entities": result.entities,
            "safety_verdict": result.safety_verdict,
        })
    }

    # Step 3 — Route to agent
    agent = result.agent

    if agent == "portfolio_health":
        try:
            report = portfolio_health_run(user)
            # Stream the report in chunks
            yield {
                "event": "chunk",
                "data": json.dumps({"type": "portfolio_health", "report": report})
            }
        except Exception as exc:
            yield {
                "event": "error",
                "data": json.dumps({"type": "agent_error", "agent": agent, "message": str(exc)})
            }

    else:
        # All other agents return a structured stub
        response = stub_response(agent, result.entities, result.agent)
        yield {
            "event": "chunk",
            "data": json.dumps(response)
        }

    # Done
    yield {"event": "done", "data": json.dumps({"message": "Stream complete"})}


# ---------------------------------------------------------------------------
# Main endpoint
# ---------------------------------------------------------------------------

@app.post("/query")
async def query_endpoint(request: QueryRequest):
    async def generator():
        try:
            async with asyncio.timeout(PIPELINE_TIMEOUT):
                async for event in stream_response(
                    request.query,
                    request.user,
                    request.history,
                ):
                    yield event
        except asyncio.TimeoutError:
            yield {
                "event": "error",
                "data": json.dumps({
                    "type": "timeout",
                    "message": f"Pipeline exceeded {PIPELINE_TIMEOUT}s timeout."
                })
            }
        except Exception as exc:
            yield {
                "event": "error",
                "data": json.dumps({"type": "internal_error", "message": str(exc)})
            }

    return EventSourceResponse(generator())


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    return {"status": "ok", "service": "valura-ai"}
