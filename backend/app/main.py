import asyncio
import hashlib
import json
import logging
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
    charge_job_credits,
    create_user,
    delete_user_data,
    fulfill_payment_order,
    get_cached,
    get_credit_balance,
    get_daily_spend_credits,
    get_daily_usage,
    get_user_by_email,
    increment_daily_usage,
    init_db,
    list_ledger_entries,
    list_user_jobs,
    load_job,
    refund_job_credits,
    save_job,
    save_payment_order,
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
from .services.auth import (
    create_session,
    delete_current_session,
    get_optional_user,
    hash_password,
    require_user,
    verify_password,
)
from .services.cleanup import cleanup_old_files
from .services.media import MediaError, probe_video_duration
from .services.payments import (
    calculate_job_credits,
    create_razorpay_order,
    verify_checkout_signature,
    verify_webhook_signature,
)
from .services.pipeline import (
    DailyCapExceeded,
    SegmentValidationError,
    build_cache_key,
    complete_voicing_pipeline,
    estimate_job_api_calls,
    run_dubbing_pipeline,
    run_redub_pipeline,
    validate_segments,
)
from .services.qa import answer_from_transcript
from .services.tokenizer import (
    STOP_WORDS,
    VOCAB_GLOSSES,
    compute_coverage as _compute_coverage,
    tokenize_text as _tokenize,
)

logger = logging.getLogger("bolsign")
if not logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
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
    spend = get_daily_spend_credits()
    return {
        "status": "ok",
        "mockMode": settings.MOCK_MODE,
        "ffmpegAvailable": settings.ffmpeg_available,
        "ffprobeAvailable": settings.ffprobe_available,
        "sarvamConfigured": settings.sarvam_configured,
        "razorpayConfigured": settings.razorpay_configured,
        "dailyApiRemaining": max(0, settings.DAILY_API_CAP - used),
        "dailyApiCap": settings.DAILY_API_CAP,
        "maxRedubsPerJob": settings.MAX_REDUBS_PER_JOB,
        "dailySpendCredits": spend,
        "dailySpendCapCredits": settings.DAILY_SPEND_CAP_CREDITS,
        "creditsPerMinute": settings.CREDITS_PER_MINUTE,
        "newUserFreeCredits": settings.NEW_USER_FREE_CREDITS,
        "authRequired": bool(settings.AUTH_REQUIRED or (not settings.MOCK_MODE and settings.sarvam_configured)),
        "maxUploadMb": settings.MAX_UPLOAD_MB,
        "maxVideoSeconds": settings.MAX_VIDEO_SECONDS,
    }


def _check_job_access(job: DubJob, request: Request) -> None:
    """Enforce private per-user job ownership when job has an owner."""
    if not job.userId:
        return
    user = get_optional_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Sign in to access this job.")
    if user["id"] != job.userId:
        raise HTTPException(status_code=403, detail="You do not have permission to access this job.")


@app.get("/api/pricing")
def get_pricing():
    return {
        "creditsPerMinute": settings.CREDITS_PER_MINUTE,
        "freeCredits": settings.NEW_USER_FREE_CREDITS,
        "packCredits": settings.CREDIT_PACK_CREDITS,
        "packPricePaise": settings.CREDIT_PACK_PRICE_PAISE,
        "currency": "INR",
        "maxVideoSeconds": settings.MAX_VIDEO_SECONDS,
        "dailySpendCapCredits": settings.DAILY_SPEND_CAP_CREDITS,
        "razorpayConfigured": settings.razorpay_configured,
        "razorpayKeyId": settings.RAZORPAY_KEY_ID if settings.razorpay_configured else None,
        "mockMode": settings.MOCK_MODE,
    }


@app.post("/api/auth/register")
def register(payload: dict, request: Request):
    _check_rate_limit(request)
    email = str(payload.get("email") or "").strip().lower()
    password = str(payload.get("password") or "")
    if not email or "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")
    if get_user_by_email(email):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user_id = f"usr_{uuid.uuid4().hex[:12]}"
    pw_hash, pw_salt = hash_password(password)
    user = create_user(user_id, email, pw_hash, pw_salt, free_credits=settings.NEW_USER_FREE_CREDITS)
    token = create_session(user_id)
    return {
        "token": token,
        "user": user,
        "credits": get_credit_balance(user_id),
    }


@app.post("/api/auth/login")
def login(payload: dict, request: Request):
    _check_rate_limit(request)
    email = str(payload.get("email") or "").strip().lower()
    password = str(payload.get("password") or "")
    row = get_user_by_email(email)
    if not row or not verify_password(password, row["password_hash"], row["password_salt"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_session(row["id"])
    return {
        "token": token,
        "user": {"id": row["id"], "email": row["email"], "createdAt": row["created_at"]},
        "credits": get_credit_balance(row["id"]),
    }


@app.post("/api/auth/logout")
def logout(request: Request):
    delete_current_session(request)
    return {"ok": True}


@app.get("/api/auth/me")
def get_me(request: Request):
    user = require_user(request)
    return {
        "user": user,
        "credits": get_credit_balance(user["id"]),
        "ledger": list_ledger_entries(user["id"]),
    }


@app.delete("/api/auth/me")
def delete_my_data(request: Request):
    user = require_user(request)
    # Remove any output files belonging to this user's jobs
    for job in list_user_jobs(user["id"], limit=500):
        (settings.OUTPUTS_DIR / f"{job.id}.wav").unlink(missing_ok=True)
        (settings.OUTPUTS_DIR / f"{job.id}_dubbed.mp4").unlink(missing_ok=True)
    deleted = delete_user_data(user["id"])
    return {"ok": True, "deleted": deleted}


@app.get("/api/jobs", response_model=List[DubJob])
def list_my_jobs(request: Request):
    user = require_user(request)
    return list_user_jobs(user["id"])


@app.get("/api/credits")
def get_credits(request: Request):
    user = require_user(request)
    return {
        "balance": get_credit_balance(user["id"]),
        "creditsPerMinute": settings.CREDITS_PER_MINUTE,
        "ledger": list_ledger_entries(user["id"]),
    }


@app.post("/api/payments/razorpay/order")
async def create_credit_order(request: Request):
    _check_rate_limit(request)
    user = require_user(request)
    receipt = f"rcpt_{uuid.uuid4().hex[:12]}"
    try:
        order = await create_razorpay_order(
            amount_paise=settings.CREDIT_PACK_PRICE_PAISE,
            currency="INR",
            receipt=receipt,
            notes={"user_id": user["id"], "credits": str(settings.CREDIT_PACK_CREDITS)},
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Razorpay order creation failed: {exc}") from exc

    save_payment_order(
        order_id=order["id"],
        user_id=user["id"],
        credits=settings.CREDIT_PACK_CREDITS,
        amount_paise=settings.CREDIT_PACK_PRICE_PAISE,
        currency="INR",
        status="created",
    )
    return {
        "orderId": order["id"],
        "amountPaise": settings.CREDIT_PACK_PRICE_PAISE,
        "currency": "INR",
        "credits": settings.CREDIT_PACK_CREDITS,
        "keyId": settings.RAZORPAY_KEY_ID if settings.razorpay_configured else None,
        "mock": bool(order.get("mock", False)),
    }


@app.post("/api/payments/razorpay/verify")
def verify_credit_payment(payload: dict, request: Request):
    _check_rate_limit(request)
    user = require_user(request)
    order_id = str(payload.get("razorpay_order_id") or "").strip()
    payment_id = str(payload.get("razorpay_payment_id") or "").strip()
    signature = str(payload.get("razorpay_signature") or "").strip()
    if not order_id or not payment_id or not signature:
        raise HTTPException(status_code=400, detail="Missing Razorpay payment fields.")

    if not verify_checkout_signature(order_id, payment_id, signature):
        raise HTTPException(status_code=400, detail="Invalid Razorpay payment signature.")

    credited = fulfill_payment_order(order_id, payment_id)
    return {
        "ok": True,
        "credited": credited,
        "balance": get_credit_balance(user["id"]),
    }


@app.post("/api/payments/razorpay/webhook")
async def razorpay_webhook(request: Request):
    raw_body = await request.body()
    signature = request.headers.get("x-razorpay-signature", "")
    if not verify_webhook_signature(raw_body, signature):
        raise HTTPException(status_code=400, detail="Invalid webhook signature.")

    try:
        event = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=400, detail="Invalid webhook JSON.") from exc

    event_type = event.get("event", "")
    if event_type in {"order.paid", "payment.captured"}:
        pay_entity = (event.get("payload") or {}).get("payment", {}).get("entity", {})
        order_entity = (event.get("payload") or {}).get("order", {}).get("entity", {})
        order_id = pay_entity.get("order_id") or order_entity.get("id")
        payment_id = pay_entity.get("id") or f"wh_{order_id}"
        if order_id:
            fulfill_payment_order(order_id, payment_id)

    return {"status": "ok", "event": event_type}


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
            # Never reuse another job's file URLs! Only restore transcript segments.
            segments = [TranscriptSegment(**s) for s in cached["segments"]]
            job.segments = segments
            job.coverage = _compute_coverage(segments)
            job.dubbedAudioUrl = None
            job.dubbedVideoUrl = None
            job.steps = [
                PipelineStepState(
                    key=s.key,
                    label=s.label,
                    status="done" if s.key in {"extract", "transcribe", "translate", "signs"} else "pending",
                    detail=(
                        "Transcript loaded from cache"
                        if s.key in {"extract", "transcribe", "translate", "signs"}
                        else "Click Generate Voice & Video to create your own media"
                    ),
                )
                for s in job.steps
            ]
            job.status = "awaiting_review" if not is_mock else "ready"
            job.notice = "Transcript loaded from cache (no duplicate STT/translation cost). No other job's media URLs were reused."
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
            if job.userId and job.creditsCharged > 0:
                refund_job_credits(job.userId, job.id, job.creditsCharged)
                job.notice = f"Refunded {job.creditsCharged} credit(s) due to job error."
            save_job(job, file_hash=file_hash)
            return

        result = await run_dubbing_pipeline(
            job=job,
            upload_path=upload_path,
            file_hash=file_hash,
            cache_key=cache_key,
            tokenize_fn=_tokenize,
            coverage_fn=_compute_coverage,
            save_fn=save_job,
            review_before_voice=review_before_voice,
        )
        if result.status == "error" and result.userId and result.creditsCharged > 0:
            refund_job_credits(result.userId, result.id, result.creditsCharged)
            result.notice = f"Refunded {result.creditsCharged} credit(s) because processing failed."
            save_job(result, file_hash=file_hash)
    except Exception as exc:
        logger.exception("Unhandled background job error for job_id=%s", job_id)
        upload_path.unlink(missing_ok=True)
        job.status = "error"
        job.error = str(exc) or "Unexpected background processing error."
        if job.userId and job.creditsCharged > 0:
            refund_job_credits(job.userId, job.id, job.creditsCharged)
            job.notice = f"Refunded {job.creditsCharged} credit(s) because processing failed."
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

    is_mock = settings.MOCK_MODE or not settings.sarvam_configured
    require_auth_now = bool(settings.AUTH_REQUIRED or not is_mock)
    current_user = require_user(request) if require_auth_now else get_optional_user(request)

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

    # Enforce MAX_VIDEO_SECONDS on the server with ffprobe (non-blocking)
    try:
        duration = await asyncio.to_thread(probe_video_duration, upload_path, not is_mock)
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

    # Check estimated daily API cap & spending limit BEFORE starting live job
    credits_charged = 0
    user_id = current_user["id"] if current_user else None
    if not is_mock and not get_cached(cache_key):
        est_calls = estimate_job_api_calls(duration if duration is not None else 60.0)
        if get_daily_usage() + est_calls > settings.DAILY_API_CAP:
            upload_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=429,
                detail=f"Daily paid API cap reached (need ~{est_calls} calls, {max(0, settings.DAILY_API_CAP - get_daily_usage())} remaining).",
            )
        cost = calculate_job_credits(duration if duration is not None else 60.0)
        if get_daily_spend_credits() + cost > settings.DAILY_SPEND_CAP_CREDITS:
            upload_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=429,
                detail="Global daily spending limit reached. Please try again tomorrow.",
            )
        if user_id is not None:
            if not charge_job_credits(user_id, job_id, cost):
                upload_path.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=402,
                    detail=f"Insufficient credits. This video requires {cost} credit(s) ({settings.CREDITS_PER_MINUTE}/min).",
                )
            credits_charged = cost

    job = DubJob(
        id=job_id,
        userId=user_id,
        creditsCharged=credits_charged,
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
def get_job(job_id: str, request: Request):
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired after restart.")
    _check_job_access(job, request)
    return job


@app.get("/api/jobs/{job_id}/dubbed-audio")
def get_dubbed_audio(job_id: str, request: Request):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", job_id):
        raise HTTPException(status_code=400, detail="Invalid job ID.")
    job = load_job(job_id)
    if job:
        _check_job_access(job, request)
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
def get_dubbed_video(job_id: str, request: Request):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", job_id):
        raise HTTPException(status_code=400, detail="Invalid job ID.")
    job = load_job(job_id)
    if job:
        _check_job_access(job, request)
    outputs_root = settings.OUTPUTS_DIR.resolve()
    video_path = (outputs_root / f"{job_id}_dubbed.mp4").resolve()
    try:
        video_path.relative_to(outputs_root)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Dubbed video not found.") from exc
    if not video_path.is_file():
        raise HTTPException(status_code=404, detail="Dubbed video not found or expired.")
    return FileResponse(str(video_path), media_type="video/mp4", filename=f"{job_id}-dubbed.mp4")


def _find_job_upload(job_id: str) -> Path | None:
    for ext in ALLOWED_EXTS:
        candidate = settings.UPLOADS_DIR / f"{job_id}{ext}"
        if candidate.is_file():
            return candidate
    return None


@app.post("/api/jobs/{job_id}/voice", response_model=DubJob)
async def voice_reviewed_job(job_id: str, payload: RedubRequest, request: Request):
    """Complete voicing, merging, and MP4 muxing after the user reviews edits."""
    _check_rate_limit(request)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired.")
    _check_job_access(job, request)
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

    try:
        validate_segments(payload.segments, job.duration)
    except SegmentValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    prev_segments = list(job.segments)
    prev_target_lang = job.targetLang
    prev_locked_terms = list(job.lockedTerms)

    job.targetLang = payload.targetLang
    job.lockedTerms = payload.lockedTerms
    job.segments = payload.segments

    # Locate retained original upload for MP4 muxing (kept until job expires)
    upload_path = _find_job_upload(job_id)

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
            previous_segments=prev_segments,
            previous_target_lang=prev_target_lang,
            previous_locked_terms=prev_locked_terms,
            allow_retry_on_error=True,
        )
    except DailyCapExceeded as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc

    if updated.error and updated.status == "awaiting_review":
        if updated.userId and updated.creditsCharged > 0:
            refund_job_credits(updated.userId, updated.id, updated.creditsCharged)
            updated.notice = (
                f"Voicing failed ({updated.error}). Refunded {updated.creditsCharged} credit(s). "
                "Your edits and video are preserved—you can retry."
            )
            save_job(updated)
    return updated


@app.post("/api/jobs/{job_id}/redub", response_model=DubJob)
async def redub_job(job_id: str, payload: RedubRequest, request: Request):
    _check_rate_limit(request)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired.")
    _check_job_access(job, request)
    if payload.targetLang not in SUPPORTED_LANGUAGES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported language code. Supported: {', '.join(SUPPORTED_LANGUAGES)}.",
        )

    try:
        validate_segments(payload.segments, job.duration)
    except SegmentValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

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

    if job.redubCount >= settings.MAX_REDUBS_PER_JOB:
        raise HTTPException(
            status_code=429,
            detail=f"Re-dub limit reached ({settings.MAX_REDUBS_PER_JOB} per job). Please start a new job for further changes.",
        )

    upload_path = _find_job_upload(job_id)
    try:
        job, _, _ = await run_redub_pipeline(
            job=job,
            new_segments=payload.segments,
            target_lang=payload.targetLang,
            locked_terms=payload.lockedTerms,
            tokenize_fn=_tokenize,
            coverage_fn=_compute_coverage,
            upload_path=upload_path,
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
    _check_job_access(job, request)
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
