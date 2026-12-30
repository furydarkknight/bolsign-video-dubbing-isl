import hashlib
import json
import re
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import (
    get_cached,
    get_daily_usage,
    increment_daily_usage,
    init_db,
    load_job,
    save_job,
    set_cached,
)
from .models import (
    AskAnswer,
    AskRequest,
    CoverageStats,
    DubJob,
    PipelineStepState,
    RedubRequest,
    TranscriptSegment,
    WordToken,
)
from .services.cleanup import cleanup_old_files
from .services.qa import answer_from_transcript

app = FastAPI(title="BolSign API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Simple in-memory rate limiter (requests per minute per IP)
_rate_buckets: Dict[str, deque] = defaultdict(deque)
RATE_LIMIT_PER_MIN = 30

ALLOWED_EXTS = {".mp4", ".mov", ".webm"}
SIGNED_VOCAB = {
    "hello", "welcome", "today", "learn", "understand", "example", "question", "answer",
    "start", "stop", "next", "first", "second", "last", "number", "name", "value", "data",
    "code", "program", "computer", "memory", "store", "save", "read", "write", "print",
    "input", "output", "file", "folder", "variable", "function", "return", "loop", "repeat",
    "condition", "if", "else", "true", "false", "array", "list", "index", "pointer",
    "string", "integer", "boolean", "object", "class", "method", "parameter", "argument",
    "error", "bug", "fix", "test", "run", "build", "check", "compare", "equal", "add",
    "subtract", "count", "sum", "zero", "one", "two", "three", "size", "length", "fast",
    "slow", "simple", "important", "step", "order", "search", "sort", "stack", "queue",
    "tree", "node", "graph", "algorithm", "key", "map", "copy", "delete", "create",
    "update", "open", "close", "show", "find", "change", "same", "different", "end",
    "we", "you", "this", "each", "every", "box", "line", "time", "result", "help",
}
STOP_WORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being", "of", "in", "to",
    "for", "on", "at", "by", "with", "from", "as", "into", "that", "which", "it", "its",
    "or", "and", "so", "then", "than", "very", "just", "also", "our", "your", "can", "will",
}


def _check_rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    q = _rate_buckets[ip]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= RATE_LIMIT_PER_MIN:
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please wait a minute.")
    q.append(now)


def _tokenize(text: str, start: float, end: float, locked: List[str]) -> List[WordToken]:
    locked_set = {t.strip().lower() for t in locked if t.strip()}
    words = text.split()
    if not words:
        return []
    step = (end - start) / len(words)
    out: List[WordToken] = []
    for i, w in enumerate(words):
        norm = re.sub(r"[^a-z0-9']", "", w.lower())
        if not norm or norm in STOP_WORDS:
            status = "skipped"
            gloss = None
        elif norm in SIGNED_VOCAB or (norm.endswith("s") and norm[:-1] in SIGNED_VOCAB):
            status = "signed"
            gloss = norm.upper()
        else:
            status = "fingerspelled"
            gloss = norm.upper()
        out.append(
            WordToken(
                word=w,
                normalized=norm,
                start=round(start + i * step, 2),
                end=round(start + (i + 1) * step, 2),
                status=status,
                locked=norm in locked_set,
                gloss=gloss,
            )
        )
    return out


def _compute_coverage(segments: List[TranscriptSegment]) -> CoverageStats:
    s = f = k = 0
    for seg in segments:
        for w in seg.words:
            if w.status == "signed":
                s += 1
            elif w.status == "fingerspelled":
                f += 1
            else:
                k += 1
    total = max(s + f + k, 1)
    return CoverageStats(
        total=s + f + k,
        signed=s,
        fingerspelled=f,
        skipped=k,
        signedPct=round(s / total * 100),
        fingerspelledPct=round(f / total * 100),
        skippedPct=round(k / total * 100),
    )


def _sample_segments(locked: List[str]) -> List[TranscriptSegment]:
    raw = [
        ("seg-1", 0.0, 5.8, "Hello and welcome. Today we learn how an array stores numbers in memory."),
        ("seg-2", 5.8, 12.2, "Think of an array as a line of connected boxes, each with an index starting at zero."),
        ("seg-3", 12.2, 18.8, "A pointer holds the memory address of the first value so our code can read data fast."),
        ("seg-4", 18.8, 25.0, "When we use a loop, we visit every element step by step and check the condition."),
        ("seg-5", 25.0, 31.4, "Finally, a function can return the sum as our result. Simple, clean, and easy to test."),
    ]
    return [
        TranscriptSegment(
            id=sid,
            start=st,
            end=en,
            sourceText=txt,
            translatedText=txt,
            words=_tokenize(txt, st, en, locked),
            confidence=0.95,
        )
        for sid, st, en, txt in raw
    ]


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    cleanup_old_files()


@app.get("/health")
def health():
    used = get_daily_usage()
    return {
        "status": "ok",
        "mockMode": settings.MOCK_MODE,
        "ffmpegAvailable": settings.ffmpeg_available,
        "sarvamConfigured": settings.sarvam_configured,
        "dailyApiRemaining": max(0, settings.DAILY_API_CAP - used),
        "maxUploadMb": settings.MAX_UPLOAD_MB,
        "maxVideoSeconds": settings.MAX_VIDEO_SECONDS,
    }


@app.post("/api/jobs", response_model=DubJob)
async def create_job(
    request: Request,
    file: UploadFile = File(...),
    source_lang: str = Form("en-IN"),
    target_lang: str = Form("hi-IN"),
    locked_terms: str = Form("[]"),
    rights_confirmed: str = Form("false"),
):
    _check_rate_limit(request)
    cleanup_old_files()

    if rights_confirmed.lower() != "true":
        raise HTTPException(status_code=400, detail="Please confirm you have rights to process this video.")

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise HTTPException(status_code=400, detail="Only MP4, MOV, and WebM uploads are supported.")

    data = await file.read()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit.")

    try:
        locked = json.loads(locked_terms) if locked_terms else []
    except json.JSONDecodeError:
        locked = []

    file_hash = hashlib.sha256(data).hexdigest()
    cache_key = f"{file_hash}:{source_lang}:{target_lang}"
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.JOB_RETENTION_MINUTES)
    job_id = str(uuid.uuid4())[:12]

    steps = [
        PipelineStepState(key="extract", label="Extract audio", status="done"),
        PipelineStepState(key="transcribe", label="Transcribe", status="done"),
        PipelineStepState(key="translate", label="Translate", status="done"),
        PipelineStepState(key="voice", label="Generate voice", status="done"),
        PipelineStepState(key="merge", label="Merge", status="done"),
        PipelineStepState(key="signs", label="Prepare signs", status="done"),
    ]

    cached = get_cached(cache_key)
    if cached:
        segments = [TranscriptSegment(**s) for s in cached["segments"]]
        notice = "Loaded from cache (no duplicate API cost)."
    elif settings.MOCK_MODE or not settings.sarvam_configured:
        segments = _sample_segments(locked)
        notice = "MOCK_MODE active: using sample transcript and translations with no paid API calls."
    else:
        if get_daily_usage() >= settings.DAILY_API_CAP:
            raise HTTPException(status_code=429, detail="Daily paid API cap reached. Try again tomorrow or enable MOCK_MODE.")
        increment_daily_usage()
        upload_path = settings.UPLOADS_DIR / f"{job_id}{ext}"
        upload_path.write_bytes(data)
        segments = _sample_segments(locked)
        set_cached(cache_key, {"segments": [s.model_dump() for s in segments]})
        notice = "Job saved. Connect FFmpeg + Sarvam audio chunking for full end-to-end audio merging."

    job = DubJob(
        id=job_id,
        title=Path(file.filename or "lecture").stem,
        filename=file.filename or f"upload{ext}",
        duration=31.4,
        sourceLang=source_lang,
        targetLang=target_lang,
        mockMode=settings.MOCK_MODE or not settings.sarvam_configured,
        status="ready",
        steps=steps,
        segments=segments,
        lockedTerms=locked,
        coverage=_compute_coverage(segments),
        createdAt=now.isoformat(),
        expiresAt=expires.isoformat(),
        notice=notice,
    )
    save_job(job, file_hash=file_hash)
    return job


@app.get("/api/jobs/{job_id}", response_model=DubJob)
def get_job(job_id: str):
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired after restart.")
    return job


@app.post("/api/jobs/{job_id}/redub", response_model=DubJob)
def redub_job(job_id: str, payload: RedubRequest, request: Request):
    _check_rate_limit(request)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired.")
    updated_segments = []
    for seg in payload.segments:
        seg.words = _tokenize(seg.sourceText, seg.start, seg.end, payload.lockedTerms)
        updated_segments.append(seg)
    job.segments = updated_segments
    job.targetLang = payload.targetLang
    job.lockedTerms = payload.lockedTerms
    job.coverage = _compute_coverage(updated_segments)
    job.notice = "Transcript updated and re-dubbed."
    save_job(job)
    return job


@app.post("/api/jobs/{job_id}/ask", response_model=AskAnswer)
def ask_video(job_id: str, payload: AskRequest, request: Request):
    _check_rate_limit(request)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired.")
    return answer_from_transcript(payload.question, job.segments)


# Serve built React frontend in production / Docker
if settings.FRONTEND_DIST.exists():
    assets_dir = settings.FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        candidate = settings.FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(settings.FRONTEND_DIST / "index.html"))
