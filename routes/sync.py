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
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Request
from fastapi.responses import HTMLResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent
from fastapi.templating import Jinja2Templates

from scraper.sync import run_catalog_sync

router = APIRouter()
templates = Jinja2Templates(directory="templates")


class SyncLog:
    """Append-only message log for one sync run.

    Wraps asyncio.Queue interface so run_catalog_sync can call
    await queue.put() unchanged. Maintains a replay buffer so
    reconnected SSE clients catch up without missing messages.
    """

    def __init__(self) -> None:
        self.log: list[str | None] = []  # None = done sentinel

    async def put(self, item: str | None) -> None:
        self.log.append(item)


# Maps task_id → SyncLog; kept alive after completion for reconnect replay.
sync_queues: dict[str, SyncLog] = {}


@router.post("/sync/start", response_class=HTMLResponse)
async def start_sync(request: Request, background_tasks: BackgroundTasks) -> HTMLResponse:
    """Start a full catalog sync as a background task.

    Creates a fresh asyncio.Queue() INSIDE this handler (Pitfall 3 — creating it
    at module level fails because there is no running event loop at import time).

    Returns an HTML partial that replaces the trigger area: a disabled "Syncing..."
    button and the SSE log container bound to the new task_id.
    """
    task_id = str(uuid.uuid4())
    queue = SyncLog()
    sync_queues[task_id] = queue
    db = request.app.state.db

    async def _sync_and_record() -> None:
        await run_catalog_sync(queue, db)
        db["settings"].upsert(
            {"key": "last_synced_at", "value": datetime.now(timezone.utc).isoformat()},
            pk="key",
        )

    background_tasks.add_task(_sync_and_record)
    # Return the partial that shows the live log (replaces the form's trigger area).
    return templates.TemplateResponse(
        request,
        "sync/log_partial.html",
        {"task_id": task_id},
    )


@router.get("/sync/stream/{task_id}", response_class=EventSourceResponse)
async def sync_stream(task_id: str):
    """SSE stream for one sync run identified by task_id.

    Async generator route: yield ServerSentEvent directly so FastAPI's routing
    layer handles SSE encoding (raw EventSourceResponse wrapping bypasses that).

    Uses raw_data= for HTML fragments to avoid JSON-quoting the strings.
    """
    sync_log = sync_queues.get(task_id)
    if sync_log is None:
        yield ServerSentEvent(
            raw_data="<p class='sync-log__line sync-log__line--error'>"
                     "[error] Sync session not found. Please try again.</p>",
            event="log",
        )
        return

    # Replay-safe: iterate the log by index so reconnecting clients catch up.
    # New entries are appended by SyncLog.put(); None marks completion.
    idx = 0
    while True:
        if idx < len(sync_log.log):
            msg = sync_log.log[idx]
            idx += 1
            if msg is None:
                yield ServerSentEvent(
                    raw_data="<p class='sync-log__line'>Sync complete.</p>",
                    event="log",
                )
                yield ServerSentEvent(raw_data="", event="sync-done")
                return
            ts = datetime.now().strftime("%H:%M:%S")
            yield ServerSentEvent(
                raw_data=f"<p class='sync-log__line'>[{ts}] {msg}</p>",
                event="log",
            )
        else:
            await asyncio.sleep(0.1)
