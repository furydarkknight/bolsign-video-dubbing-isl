import hashlib
import json
import re
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List
from urllib.parse import unquote

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import SUPPORTED_LANGUAGES, settings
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
from .services.media import MediaError, probe_video_duration
from .services.pipeline import (
    DailyCapExceeded,
    build_cache_key,
    complete_voicing_pipeline,
    run_dubbing_pipeline,
    run_redub_pipeline,
)
from .services.qa import answer_from_transcript
from .services.tokenizer import (
    STOP_WORDS,
    VOCAB_GLOSSES,
    compute_coverage as _compute_coverage,
    tokenize_text as _tokenize,
)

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
RATE_LIMIT_PER_MIN = settings.RATE_LIMIT_PER_MIN
UPLOAD_CHUNK_SIZE = 1024 * 1024  # 1 MiB

ALLOWED_EXTS = {".mp4", ".mov", ".webm"}
SIGNED_VOCAB = VOCAB_GLOSSES  # backward-compatible alias


def _get_client_ip(request: Request) -> str:
    """Return client IP safely behind trusted reverse proxies.

    When TRUSTED_PROXY_HOPS == 0 (direct access), ignore X-Forwarded-For / X-Real-IP
    so clients cannot spoof them.
    When TRUSTED_PROXY_HOPS > 0 (e.g. Render sets RENDER=true, 1 edge hop),
    read the entry appended by the trusted proxy from the RIGHT side of
    X-Forwarded-For so client-prepended spoofed entries are ignored.
    """
    direct_ip = request.client.host if request.client else "unknown"
    hops = settings.TRUSTED_PROXY_HOPS
    if hops <= 0:
        return direct_ip
    xff = request.headers.get("x-forwarded-for", "")
    if not xff:
        return direct_ip
    parts = [p.strip() for p in xff.split(",") if p.strip()]
    idx = len(parts) - hops
    if idx < 0:
        return direct_ip
    return parts[idx]


def _check_rate_limit(request: Request) -> None:
    ip = _get_client_ip(request)
    now = time.time()
    q = _rate_buckets[ip]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= settings.RATE_LIMIT_PER_MIN:
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please wait a minute.")
    q.append(now)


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
        "ffprobeAvailable": settings.ffprobe_available,
        "sarvamConfigured": settings.sarvam_configured,
        "dailyApiRemaining": max(0, settings.DAILY_API_CAP - used),
        "maxUploadMb": settings.MAX_UPLOAD_MB,
        "maxVideoSeconds": settings.MAX_VIDEO_SECONDS,
    }


def _initial_steps() -> List[PipelineStepState]:
    return [
        PipelineStepState(key="extract", label="Extract audio", status="pending"),
        PipelineStepState(key="transcribe", label="Transcribe", status="pending"),
        PipelineStepState(key="translate", label="Translate", status="pending"),
        PipelineStepState(key="voice", label="Generate voice", status="pending"),
        PipelineStepState(key="merge", label="Merge", status="pending"),
        PipelineStepState(key="signs", label="Prepare signs", status="pending"),
    ]


async def _process_job_background(
    job_id: str,
    upload_path: Path,
    file_hash: str,
    cache_key: str,
    source_lang: str,
    target_lang: str,
    locked: List[str],
    is_mock: bool,
    review_before_voice: bool = False,
) -> None:
    """Process a queued job in the background, persisting real step status."""
    job = load_job(job_id)
    if not job:
        upload_path.unlink(missing_ok=True)
        return

    try:
        cached = get_cached(cache_key)
        if cached:
            upload_path.unlink(missing_ok=True)
            segments = [TranscriptSegment(**s) for s in cached["segments"]]
            job.segments = segments
            job.coverage = _compute_coverage(segments)
            job.dubbedAudioUrl = cached.get("dubbedAudioUrl")
            job.dubbedVideoUrl = cached.get("dubbedVideoUrl")
            job.steps = [
                PipelineStepState(
                    key=s.key,
                    label=s.label,
                    status="done",
                    detail="Loaded from cache",
                )
                for s in job.steps
            ]
            job.status = "ready"
            job.notice = "Loaded from cache (no duplicate API cost)."
            save_job(job, file_hash=file_hash)
            return

        if is_mock:
            # Never attach the sample transcript to a user's uploaded video.
            upload_path.unlink(missing_ok=True)
            reason = (
                "Skipped — MOCK_MODE is active"
                if settings.MOCK_MODE
                else "Skipped — SARVAM_API_KEY is not configured"
            )
            job.steps = [
                PipelineStepState(key=s.key, label=s.label, status="skipped", detail=reason)
                for s in job.steps
            ]
            job.segments = []
            job.coverage = CoverageStats()
            job.status = "ready"
            job.notice = (
                f"{reason}. Your video was validated, but no sample transcript was attached. "
                "Enable live mode with SARVAM_API_KEY to dub your own video, or click 'Load sample lecture' to preview sample data."
            )
            save_job(job, file_hash=file_hash)
            return

        if get_daily_usage() >= settings.DAILY_API_CAP:
            upload_path.unlink(missing_ok=True)
            job.status = "error"
            job.error = "Daily paid API cap reached. Try again tomorrow or enable MOCK_MODE."
            job.steps = [
                PipelineStepState(
                    key=s.key,
                    label=s.label,
                    status="error" if s.key == "extract" else "skipped",
                    detail="Daily paid API cap reached" if s.key == "extract" else "Not run",
                )
                for s in job.steps
            ]
            save_job(job, file_hash=file_hash)
            return

        await run_dubbing_pipeline(
            job=job,
            upload_path=upload_path,
            file_hash=file_hash,
            cache_key=cache_key,
            tokenize_fn=_tokenize,
            coverage_fn=_compute_coverage,
            save_fn=save_job,
            review_before_voice=review_before_voice,
        )
    except Exception as exc:
        upload_path.unlink(missing_ok=True)
        job.status = "error"
        job.error = str(exc) or "Unexpected background processing error."
        save_job(job, file_hash=file_hash)


@app.post("/api/jobs", response_model=DubJob, status_code=202)
async def create_job(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    source_lang: str = Form("en-IN"),
    target_lang: str = Form("hi-IN"),
    locked_terms: str = Form("[]"),
    rights_confirmed: str = Form("false"),
    review_before_voice: str = Form("false"),
):
    _check_rate_limit(request)
    cleanup_old_files()

    if rights_confirmed.lower() != "true":
        raise HTTPException(status_code=400, detail="Please confirm you have rights to process this video.")

    if source_lang not in SUPPORTED_LANGUAGES or target_lang not in SUPPORTED_LANGUAGES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported language code. Supported: {', '.join(SUPPORTED_LANGUAGES)}.",
        )

    want_review = review_before_voice.strip().lower() in {"1", "true", "yes", "on"}

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise HTTPException(status_code=400, detail="Only MP4, MOV, and WebM uploads are supported.")

    try:
        locked = json.loads(locked_terms) if locked_terms else []
    except json.JSONDecodeError:
        locked = []

    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.JOB_RETENTION_MINUTES)
    job_id = str(uuid.uuid4())[:12]
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    upload_path = settings.UPLOADS_DIR / f"{job_id}{ext}"

    # Stream upload to disk while enforcing MAX_UPLOAD_MB and computing SHA-256
    hasher = hashlib.sha256()
    total_bytes = 0
    try:
        with upload_path.open("wb") as out:
            while True:
                chunk = await file.read(UPLOAD_CHUNK_SIZE)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit.",
                    )
                hasher.update(chunk)
                out.write(chunk)
    except HTTPException:
        upload_path.unlink(missing_ok=True)
        raise
    except Exception:
        upload_path.unlink(missing_ok=True)
        raise

    if total_bytes == 0:
        upload_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    # Enforce MAX_VIDEO_SECONDS on the server with ffprobe
    is_mock = settings.MOCK_MODE or not settings.sarvam_configured
    try:
        duration = probe_video_duration(upload_path, required=not is_mock)
    except MediaError as exc:
        upload_path.unlink(missing_ok=True)
        status_code = 503 if "not available" in str(exc).lower() else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc

    if duration is not None and duration > settings.MAX_VIDEO_SECONDS:
        upload_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail=f"Video exceeds the {settings.MAX_VIDEO_SECONDS}-second limit ({duration:.1f}s).",
        )

    file_hash = hasher.hexdigest()
    cache_key = build_cache_key(file_hash, source_lang, target_lang, locked)

    job = DubJob(
        id=job_id,
        title=Path(file.filename or "lecture").stem,
        filename=file.filename or f"upload{ext}",
        duration=round(duration, 2) if duration is not None else 0.0,
        sourceLang=source_lang,
        targetLang=target_lang,
        mockMode=is_mock,
        status="processing",
        steps=_initial_steps(),
        segments=[],
        lockedTerms=locked,
        coverage=CoverageStats(),
        createdAt=now.isoformat(),
        expiresAt=expires.isoformat(),
        notice="Queued for processing…",
    )
    save_job(job, file_hash=file_hash)

    background_tasks.add_task(
        _process_job_background,
        job_id,
        upload_path,
        file_hash,
        cache_key,
        source_lang,
        target_lang,
        locked,
        is_mock,
        want_review,
    )
    return job


@app.get("/api/jobs/{job_id}", response_model=DubJob)
def get_job(job_id: str):
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired after restart.")
    return job


@app.get("/api/jobs/{job_id}/dubbed-audio")
def get_dubbed_audio(job_id: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", job_id):
        raise HTTPException(status_code=400, detail="Invalid job ID.")
    outputs_root = settings.OUTPUTS_DIR.resolve()
    audio_path = (outputs_root / f"{job_id}.wav").resolve()
    try:
        audio_path.relative_to(outputs_root)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Dubbed audio not found.") from exc
    if not audio_path.is_file():
        raise HTTPException(status_code=404, detail="Dubbed audio not found or expired.")
    return FileResponse(str(audio_path), media_type="audio/wav", filename=f"{job_id}-dubbed.wav")


@app.get("/api/jobs/{job_id}/dubbed-video")
def get_dubbed_video(job_id: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", job_id):
        raise HTTPException(status_code=400, detail="Invalid job ID.")
    outputs_root = settings.OUTPUTS_DIR.resolve()
    video_path = (outputs_root / f"{job_id}_dubbed.mp4").resolve()
    try:
        video_path.relative_to(outputs_root)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Dubbed video not found.") from exc
    if not video_path.is_file():
        raise HTTPException(status_code=404, detail="Dubbed video not found or expired.")
    return FileResponse(str(video_path), media_type="video/mp4", filename=f"{job_id}-dubbed.mp4")


@app.post("/api/jobs/{job_id}/voice", response_model=DubJob)
async def voice_reviewed_job(job_id: str, payload: RedubRequest, request: Request):
    """Complete voicing, merging, and MP4 muxing after the user reviews edits."""
    _check_rate_limit(request)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired.")
    if payload.targetLang not in SUPPORTED_LANGUAGES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported language code. Supported: {', '.join(SUPPORTED_LANGUAGES)}.",
        )
    if job.mockMode or settings.MOCK_MODE or not settings.sarvam_configured:
        raise HTTPException(
            status_code=400,
            detail="Voicing requires live mode with SARVAM_API_KEY configured.",
        )

    job.targetLang = payload.targetLang
    job.lockedTerms = payload.lockedTerms
    job.segments = payload.segments

    # Locate retained original upload for MP4 muxing (if still on disk)
    upload_path = None
    for ext in ALLOWED_EXTS:
        candidate = settings.UPLOADS_DIR / f"{job_id}{ext}"
        if candidate.is_file():
            upload_path = candidate
            break

    try:
        updated = await complete_voicing_pipeline(
            job=job,
            segments=payload.segments,
            upload_path=upload_path,
            file_hash=None,
            cache_key=None,
            tokenize_fn=_tokenize,
            coverage_fn=_compute_coverage,
            save_fn=save_job,
        )
    except DailyCapExceeded as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    finally:
        if upload_path:
            upload_path.unlink(missing_ok=True)
    return updated


@app.post("/api/jobs/{job_id}/redub", response_model=DubJob)
async def redub_job(job_id: str, payload: RedubRequest, request: Request):
    _check_rate_limit(request)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired.")
    if payload.targetLang not in SUPPORTED_LANGUAGES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported language code. Supported: {', '.join(SUPPORTED_LANGUAGES)}.",
        )

    if job.mockMode or settings.MOCK_MODE or not settings.sarvam_configured:
        updated_segments = []
        for seg in payload.segments:
            seg.words = _tokenize(seg.sourceText, seg.start, seg.end, payload.lockedTerms)
            updated_segments.append(seg)
        job.segments = updated_segments
        job.targetLang = payload.targetLang
        job.lockedTerms = payload.lockedTerms
        job.coverage = _compute_coverage(updated_segments)
        job.notice = "Transcript updated in MOCK_MODE (audio was not regenerated)."
        save_job(job)
        return job

    try:
        job, _, _ = await run_redub_pipeline(
            job=job,
            new_segments=payload.segments,
            target_lang=payload.targetLang,
            locked_terms=payload.lockedTerms,
            tokenize_fn=_tokenize,
            coverage_fn=_compute_coverage,
        )
    except DailyCapExceeded as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except MediaError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    save_job(job)
    return job


@app.get("/api/lexicon")
def get_lexicon():
    """Return the single backend source of truth for ISL vocab slots and stop-words."""
    return {
        "vocab": sorted(VOCAB_GLOSSES),
        "stopWords": sorted(STOP_WORDS),
        "supportedScript": "Latin (English)",
        "note": "Placeholder vocabulary slots pending licensed SiGML gesture assets.",
    }


@app.post("/api/tokenize")
def api_tokenize(payload: dict):
    text = str(payload.get("text") or "")
    start = float(payload.get("start", 0.0))
    end = float(payload.get("end", 1.0))
    locked = payload.get("lockedTerms") or []
    words = _tokenize(text, start, end, locked)
    temp_seg = TranscriptSegment(
        id="preview", start=start, end=end, sourceText=text, translatedText=text, words=words
    )
    return {"words": [w.model_dump() for w in words], "coverage": _compute_coverage([temp_seg]).model_dump()}


@app.post("/api/jobs/{job_id}/ask", response_model=AskAnswer)
def ask_video(job_id: str, payload: AskRequest, request: Request):
    _check_rate_limit(request)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired.")
    return answer_from_transcript(payload.question, job.segments)


def _safe_spa_path(dist_root: Path, full_path: str) -> Path | None:
    """Resolve full_path strictly inside dist_root. Returns None on any traversal."""
    decoded = full_path
    for _ in range(3):
        next_decoded = unquote(decoded)
        if next_decoded == decoded:
            break
        decoded = next_decoded

    if "\x00" in decoded or decoded.startswith(("/", "\\")) or "\\" in decoded:
        return None
    if Path(decoded).is_absolute():
        return None

    root = dist_root.resolve()
    try:
        candidate = (root / decoded).resolve()
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate


# Serve built React frontend in production / Docker
def register_spa_routes(application: FastAPI, dist_dir: Path) -> None:
    resolved_dist = dist_dir.resolve()
    assets_dir = resolved_dist / "assets"
    if assets_dir.exists():
        application.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @application.get("/{full_path:path}")
    def serve_spa(full_path: str, request: Request):
        raw_path = request.scope.get("raw_path", b"").decode("latin-1", errors="ignore")
        if full_path.startswith("api/") or full_path == "api":
            return JSONResponse({"detail": "Not found"}, status_code=404)
        if raw_path.startswith("//"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        candidate = _safe_spa_path(resolved_dist, full_path)
        if candidate is None:
            return JSONResponse({"detail": "Not found"}, status_code=404)
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(resolved_dist / "index.html"))


if settings.FRONTEND_DIST.exists():
    register_spa_routes(app, settings.FRONTEND_DIST)
