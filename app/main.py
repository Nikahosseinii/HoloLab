"""HoloLab API and web client. Start in the repository root with bash start.sh."""
import base64
import csv
import hashlib
import io
import os
import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from . import assistant, retrieval, storage

STATIC = storage.ROOT / "app/static"


@asynccontextmanager
async def lifespan(app):
    if os.getenv("HOLO_CONTAINER") and len(os.getenv("HOLO_TOKEN", "")) < 24:
        raise RuntimeError("Set HOLO_TOKEN to a long random password before starting Docker.")
    storage.initialize()
    yield


app = FastAPI(title="HoloLab", version="1.0", lifespan=lifespan)


@app.middleware("http")
async def protect(request: Request, call_next):
    password = os.getenv("HOLO_TOKEN")
    if request.url.path != "/health":
        if password:
            expected = "Basic " + base64.b64encode(("demo:" + password).encode()).decode()
            if not secrets.compare_digest(request.headers.get("authorization", "").encode(), expected.encode()):
                return Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="HoloLab"'})
        elif request.url.hostname not in ("localhost", "127.0.0.1", "::1", "testserver"):
            return Response(status_code=403)
        if request.headers.get("sec-fetch-site") == "cross-site" and request.method != "GET":
            return Response(status_code=403)
    result = await call_next(request)
    result.headers["X-Content-Type-Options"] = "nosniff"
    result.headers["X-Frame-Options"] = "DENY"
    result.headers["Cache-Control"] = "no-store"
    if request.url.path == "/":
        result.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
    return result


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/documents")
def documents():
    return {"items": storage.documents(), "demo_only": bool(os.getenv("HOLO_CONTAINER"))}


@app.post("/upload")
def upload(file: UploadFile):
    """Index one searchable PDF or UTF-8 text file. Discard the original bytes."""
    if os.getenv("HOLO_CONTAINER"):
        raise HTTPException(403, "Demo containers use the bundled primer only.")
    name = (file.filename or "").replace("\\", "/").split("/")[-1][:180]
    raw = file.file.read(retrieval.MAX_BYTES + 1)
    key = hashlib.sha256(raw).hexdigest()
    try:
        pages, chunks = retrieval.extract(name, raw)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    created = storage.add_document(key, name, pages, chunks)
    return {"id": key, "created": created, "pages": pages, "chunks": len(chunks)}


@app.delete("/documents/{key}")
def delete_document(key: str):
    if not storage.remove_document(key):
        raise HTTPException(404, "No removable document with this ID.")
    return {"removed": True}


@app.post("/ask")
def answer(request: assistant.Question):
    """Return an extract or cited local draft, tool trace and optional run."""
    if request.local_ai and os.getenv("HOLO_CONTAINER"):
        raise HTTPException(403, "Local models are disabled in demo containers.")
    if request.document_id and not any(d["id"] == request.document_id for d in storage.documents()):
        raise HTTPException(404, "Select an existing document.")
    return assistant.ask(request)


@app.post("/run-experiment")
def experiment(settings: assistant.Settings):
    """Compare fixed and adaptive communication on a shared synthetic trace."""
    return assistant.run_experiment(settings)


@app.get("/results")
def results():
    """Newest first. Keep up to 100 synthetic runs."""
    return storage.history()


@app.get("/results/{run_id}")
def result(run_id: int):
    run = storage.get_run(run_id)
    if run is None:
        raise HTTPException(404, "No saved run with this ID.")
    return run


@app.get("/results/{run_id}/csv")
def download_csv(run_id: int):
    run = result(run_id)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["step", "fixed_error", "adaptive_error"])
    for i, (fixed, adaptive) in enumerate(zip(run["fixed"]["errors"], run["adaptive"]["errors"]), 1):
        writer.writerow([i, fixed, adaptive])
    return Response(buffer.getvalue(), media_type="text/csv", headers={
        "Content-Disposition": f'attachment; filename="synthetic-{run_id}.csv"'})


@app.get("/results/{run_id}/report")
def download_report(run_id: int):
    run = result(run_id)
    lines = [f"# HoloLab · Synthetic run {run_id}", "", run["note"], "",
             f"UTC {run['created']} · {run['steps']} steps · seed {run['seed']} · "
             f"soft budget {run['budget_kb']:g} kB/step", "",
             "| Policy | Mean kB/step | Mean error | Outage | Over budget | Reuse / View / Refresh |",
             "|---|---:|---:|---:|---:|---:|"]
    for name in ("fixed", "adaptive"):
        p = run[name]
        a = p["actions"]
        lines.append(f"| {name.title()} | {p['mean_kb']:.2f} | {p['mean_error']:.5f} | "
                     f"{p['outage_rate']:.2%} | {p['over_budget_rate']:.2%} | "
                     f"{a['reuse']} / {a['view']} / {a['refresh']} |")
    diff = (run["adaptive"]["outage_rate"] - run["fixed"]["outage_rate"]) * 100
    lines += ["", f"Outage difference (adaptive minus fixed) = {diff:+.2f} percentage points.",
              "Both policies saw identical synthetic motion. A refresh costs 64 kB, a view "
              "update costs 24 kB and reuse costs zero. See docs/experiment.md for assumptions.", ""]
    return Response("\n".join(lines), media_type="text/markdown", headers={
        "Content-Disposition": f'attachment; filename="synthetic-{run_id}.md"'})


app.mount("/static", StaticFiles(directory=STATIC), name="static")
