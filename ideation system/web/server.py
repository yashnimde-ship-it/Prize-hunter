"""Local web UI for PrizeHunter.

Deliberately localhost-only. The pipeline writes a scaffold to disk and reads
API keys from .env on this machine, and Claude Code's credentials live in this
user's profile — none of that survives a move to a shared host, so the server
binds to 127.0.0.1 and runs one job at a time.

    python -m web.server          # then open http://127.0.0.1:8000

Progress streams over SSE by capturing the pipeline's stdout, which is why the
agents' print() calls are the single source of truth for both surfaces.
"""
from __future__ import annotations

import io
import json
import os
import queue
import sys
import threading
import time
import uuid
import zipfile
from contextlib import redirect_stdout
from dataclasses import dataclass, field

from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import run_pipeline  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RUNS_DIR = os.path.join(ROOT, "web_runs")

app = FastAPI(title="PrizeHunter")


@dataclass
class Job:
    id: str
    problem: str
    status: str = "running"          # running | done | error
    lines: list[str] = field(default_factory=list)
    events: queue.Queue = field(default_factory=queue.Queue)
    out_dir: str = ""
    result: dict | None = None
    error: str = ""


JOBS: dict[str, Job] = {}
_RUN_LOCK = threading.Lock()          # one pipeline at a time: stdout capture is global


class _LineWriter(io.TextIOBase):
    """Turn the pipeline's stdout into SSE lines as they are printed."""

    def __init__(self, job: Job):
        self.job = job
        self._buf = ""

    def _emit(self, line: str) -> None:
        self.job.lines.append(line)
        # seq lets a reconnecting client replay history and then skip the same
        # events still sitting in the queue.
        self.job.events.put({"type": "log", "line": line, "seq": len(self.job.lines)})

    def write(self, s: str) -> int:
        self._buf += s
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            self._emit(line)
        return len(s)

    def flush(self) -> None:
        if self._buf.strip():
            self._emit(self._buf)
        self._buf = ""


def _run_job(job: Job, context: str, rounds: int, concise: bool) -> None:
    writer = _LineWriter(job)
    try:
        with _RUN_LOCK, redirect_stdout(writer):
            result = run_pipeline(job.problem, context, rounds, job.out_dir, concise)
        writer.flush()
        job.result = result
        job.status = "done"
        job.events.put({"type": "done", "summary": {
            "winner": result["winner"],
            "elapsed": result["elapsed"],
            "uncited": result["uncited"],
            "scaffold_count": len(result["scaffold_files"]),
            "has_concise": bool(result["concise_path"]),
        }})
    except Exception as e:                       # noqa: BLE001 — surfaced to the UI
        writer.flush()
        job.status = "error"
        job.error = f"{type(e).__name__}: {e}"
        job.events.put({"type": "error", "message": job.error})
    finally:
        job.events.put({"type": "eof"})


DIST = os.path.join(HERE, "frontend", "dist")


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    """Serve the built React app, with a clear message if it hasn't been built."""
    built = os.path.join(DIST, "index.html")
    if os.path.exists(built):
        with open(built, encoding="utf-8") as fh:
            return HTMLResponse(fh.read())
    return HTMLResponse(
        "<h1>Frontend not built</h1>"
        "<p>Run <code>npm install &amp;&amp; npm run build</code> inside "
        "<code>web/frontend</code>, then reload.</p>",
        status_code=503,
    )


@app.post("/api/run")
async def start_run(problem: str = Form(""), context: str = Form(""),
                    rounds: int = Form(2), concise: bool = Form(False),
                    file: UploadFile | None = None) -> dict:
    text = problem.strip()
    if file is not None and file.filename:
        text = (await file.read()).decode("utf-8", errors="replace").strip()
    if not text:
        raise HTTPException(400, "Provide a problem statement, or upload a file.")
    if any(j.status == "running" for j in JOBS.values()):
        raise HTTPException(409, "A run is already in progress — wait for it to finish.")

    job = Job(id=uuid.uuid4().hex[:12], problem=text)
    job.out_dir = os.path.join(RUNS_DIR, job.id)
    os.makedirs(job.out_dir, exist_ok=True)
    JOBS[job.id] = job

    threading.Thread(target=_run_job, args=(job, context, max(0, rounds), concise),
                     daemon=True).start()
    return {"job_id": job.id}


def event_stream(job: Job):
    """SSE generator for one job. Module-level so it can be tested directly.

    Replays what was printed before this client connected, then drops the queued
    copies of those same lines — otherwise every stage that ran before the
    browser attached shows up twice.
    """
    replayed = len(job.lines)
    for seq, line in enumerate(job.lines[:replayed], 1):
        yield f"data: {json.dumps({'type': 'log', 'line': line, 'seq': seq})}\n\n"
    if job.status != "running":
        yield f"data: {json.dumps({'type': 'eof'})}\n\n"
        return
    while True:
        try:
            ev = job.events.get(timeout=15)
        except queue.Empty:
            yield ": keep-alive\n\n"             # keeps browsers from timing the stream out
            continue
        if ev["type"] == "eof":
            break
        if ev.get("type") == "log" and ev.get("seq", 1 << 30) <= replayed:
            continue                              # already sent in the replay above
        yield f"data: {json.dumps(ev)}\n\n"


@app.get("/api/stream/{job_id}")
def stream(job_id: str) -> StreamingResponse:
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "Unknown job")
    return StreamingResponse(event_stream(job), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})


@app.get("/api/report/{job_id}")
def report(job_id: str, kind: str = "detailed") -> Response:
    job = JOBS.get(job_id)
    if not job or not job.result:
        raise HTTPException(404, "No report yet")
    path = job.result["concise_path"] if kind == "concise" else job.result["report_path"]
    if not path or not os.path.exists(path):
        raise HTTPException(404, f"No {kind} report for this run")
    with open(path, encoding="utf-8") as fh:
        return Response(fh.read(), media_type="text/plain; charset=utf-8")


@app.get("/api/report/{job_id}/pdf")
def report_pdf(job_id: str, kind: str = "detailed") -> Response:
    """The same report the tab shows, as a PDF — whole content, same order.

    Imported lazily so a missing PDF dependency costs the run nothing: the
    reports still stream and download as markdown, only this button fails.
    """
    job = JOBS.get(job_id)
    if not job or not job.result:
        raise HTTPException(404, "No report yet")
    path = job.result["concise_path"] if kind == "concise" else job.result["report_path"]
    if not path or not os.path.exists(path):
        raise HTTPException(404, f"No {kind} report for this run")

    try:
        from web.pdf import markdown_to_pdf
    except Exception as e:                       # noqa: BLE001 — surfaced to the UI
        raise HTTPException(
            503, f"PDF support is not installed ({type(e).__name__}). "
                 f"Run: pip install markdown xhtml2pdf") from e

    with open(path, encoding="utf-8") as fh:
        md = fh.read()

    label = "Plain English" if kind == "concise" else "Full report"
    meta = " ".join(job.problem.split())
    if len(meta) > 150:
        meta = meta[:150] + "..."
    if job.result.get("winner"):
        meta = f"{job.result['winner']} — {meta}"

    try:
        pdf = markdown_to_pdf(md, f"PrizeHunter — {label}", meta)
    except Exception as e:                       # noqa: BLE001
        raise HTTPException(500, f"Could not build the PDF: {e}") from e

    name = os.path.splitext(os.path.basename(path))[0]
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{name}.pdf"'})


@app.get("/api/scaffold/{job_id}")
def scaffold_zip(job_id: str) -> Response:
    job = JOBS.get(job_id)
    if not job or not job.result:
        raise HTTPException(404, "No scaffold yet")
    root = os.path.join(job.out_dir, "scaffold")
    if not os.path.isdir(root):
        raise HTTPException(404, "This run produced no scaffold")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for dirpath, _, names in os.walk(root):
            for n in names:
                full = os.path.join(dirpath, n)
                z.write(full, os.path.relpath(full, root))
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition":
                             f'attachment; filename="scaffold-{job_id}.zip"'})


@app.get("/api/runs")
def list_runs() -> list[dict]:
    return [{"id": j.id, "status": j.status, "problem": j.problem[:120],
             "winner": (j.result or {}).get("winner")}
            for j in reversed(list(JOBS.values()))]


# Hashed JS/CSS bundles. Mounted last so it never shadows the /api routes.
if os.path.isdir(os.path.join(DIST, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")),
              name="assets")


if __name__ == "__main__":
    import uvicorn

    os.makedirs(RUNS_DIR, exist_ok=True)
    if not os.path.exists(os.path.join(DIST, "index.html")):
        print("! frontend/dist is missing - run `npm run build` in web/frontend")
    print("PrizeHunter UI -> http://127.0.0.1:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")
