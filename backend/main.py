import json
import logging
import os
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from anthropic import AsyncAnthropic  # noqa: E402
from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.responses import StreamingResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from backend.agent import research  # noqa: E402

log = logging.getLogger("uvicorn.error")
app = FastAPI(title="AI Research Agent")

# The site is public, so only this many reports can run per day (UTC).
DAILY_LIMIT = int(os.getenv("DAILY_LIMIT", "15"))
usage = {"day": "", "count": 0}


class Question(BaseModel):
    question: str = Field(min_length=5, max_length=300)


def count_report() -> None:
    today = datetime.now(UTC).date().isoformat()
    if usage["day"] != today:
        usage.update(day=today, count=0)
    if usage["count"] >= DAILY_LIMIT:
        raise HTTPException(429, "Today's free reports are used up. Please come back tomorrow.")
    usage["count"] += 1


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/research")
async def run_research(body: Question):
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise HTTPException(503, "ANTHROPIC_API_KEY is missing. Add it and restart the app.")
    count_report()

    async def events():
        try:
            async with AsyncAnthropic() as client:
                async for event in research(client, body.question):
                    yield json.dumps(event) + "\n"
        except Exception:
            log.exception("Research failed")
            message = "Something went wrong while researching. Please try again."
            yield json.dumps({"type": "error", "message": message}) + "\n"

    # One JSON object per line. The header stops proxies from holding the stream back.
    return StreamingResponse(
        events(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# In production FastAPI also serves the built React app, so everything is one deploy.
DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")
