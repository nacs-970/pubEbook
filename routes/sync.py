"""
Sync routes: trigger a full catalog sync and stream live progress via SSE.

POST /sync/start  — start background sync, return the SSE log partial HTML
GET  /sync/stream/{task_id} — server-sent event stream for one sync run
GET  /sync        — render sync page (registered in main.py, not here)

Design decisions (per plan 01-02 + PATTERNS.md):
  - Queue created INSIDE handler (not at module level) — RESEARCH Pitfall 3.
  - Uses fastapi.sse native module (RESEARCH Pitfall 7: avoid third-party SSE libs).
  - run_catalog_sync called as a BackgroundTask so the event loop stays free.
  - Timestamps are added by the SSE generator, not the sync worker, so the
    CLI drainer and HTTP drainer produce matching formatted lines.
"""
import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Request
from fastapi.responses import HTMLResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent
from fastapi.templating import Jinja2Templates

from scraper.sync import run_catalog_sync

router = APIRouter()
templates = Jinja2Templates(directory="templates")

# Maps task_id → asyncio.Queue; entries removed on sync completion.
sync_queues: dict[str, asyncio.Queue] = {}


@router.post("/sync/start", response_class=HTMLResponse)
async def start_sync(request: Request, background_tasks: BackgroundTasks) -> HTMLResponse:
    """Start a full catalog sync as a background task.

    Creates a fresh asyncio.Queue() INSIDE this handler (Pitfall 3 — creating it
    at module level fails because there is no running event loop at import time).

    Returns an HTML partial that replaces the trigger area: a disabled "Syncing..."
    button and the SSE log container bound to the new task_id.
    """
    task_id = str(uuid.uuid4())
    # Queue created here — inside the running event loop.  Never at module level.
    queue: asyncio.Queue = asyncio.Queue()
    sync_queues[task_id] = queue
    db = request.app.state.db
    background_tasks.add_task(run_catalog_sync, queue, db)
    # Return the partial that shows the live log (replaces the form's trigger area).
    return templates.TemplateResponse(
        request,
        "sync/log_partial.html",
        {"task_id": task_id},
    )


@router.get("/sync/stream/{task_id}")
async def sync_stream(task_id: str) -> EventSourceResponse:
    """SSE stream for one sync run identified by task_id.

    Reads messages from the asyncio.Queue created by POST /sync/start and
    yields them as ServerSentEvent objects:
      - Progress lines: event="log", data="<p>[HH:MM:SS] Syncing: ...</p>"
      - On None sentinel: yield completion line (event="log") + close signal
        (event="sync-done"), then remove queue from sync_queues.

    Uses fastapi.sse native module (RESEARCH Pitfall 7: avoid third-party SSE libs).
    """

    async def event_generator() -> AsyncIterator[ServerSentEvent]:
        queue = sync_queues.get(task_id)
        if not queue:
            # Unknown task_id — surface as an error line; client will handle.
            yield ServerSentEvent(
                data="<p class='sync-log__line sync-log__line--error'>"
                     "[error] Sync session not found. Please try again.</p>",
                event="log",
            )
            return

        while True:
            msg = await queue.get()
            if msg is None:
                # Sentinel — sync complete.
                yield ServerSentEvent(
                    data="<p class='sync-log__line'>Sync complete.</p>",
                    event="log",
                )
                yield ServerSentEvent(data="", event="sync-done")
                # Clean up queue entry.
                sync_queues.pop(task_id, None)
                break

            ts = datetime.now().strftime("%H:%M:%S")
            yield ServerSentEvent(
                data=f"<p class='sync-log__line'>[{ts}] {msg}</p>",
                event="log",
            )

    return EventSourceResponse(event_generator())
