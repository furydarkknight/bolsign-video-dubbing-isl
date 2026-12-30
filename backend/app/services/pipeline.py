import hashlib
import shutil
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from ..config import settings
from ..db import get_daily_usage, increment_daily_usage, set_cached
from ..models import CoverageStats, DubJob, PipelineStepState, TranscriptSegment
from ..providers.base import STTProvider, TranslateProvider, TTSProvider
from ..providers.sarvam import SarvamSTTProvider, SarvamTranslateProvider, SarvamTTSProvider
from .media import (
    extract_audio_wav,
    fit_audio_to_duration,
    merge_segment_audios,
    mux_audio_into_video,
    split_audio_chunks,
)


class DailyCapExceeded(RuntimeError):
    """Raised before making a paid API call when DAILY_API_CAP is reached."""


def normalize_locked_terms(locked_terms: List[str]) -> List[str]:
    return sorted({t.strip().lower() for t in locked_terms if t and t.strip()})


def build_cache_key(
    file_hash: str, source_lang: str, target_lang: str, locked_terms: List[str]
) -> str:
    """Cache key including file hash, language pair, and locked terms."""
    normalized = normalize_locked_terms(locked_terms)
    terms_digest = hashlib.sha256("|".join(normalized).encode("utf-8")).hexdigest()[:12]
    return f"{file_hash}:{source_lang}:{target_lang}:{terms_digest}"


def consume_paid_api_call() -> None:
    """Check and increment the daily cap right before each actual paid API call."""
    if get_daily_usage() >= settings.DAILY_API_CAP:
        raise DailyCapExceeded(
            f"Daily paid API cap ({settings.DAILY_API_CAP} calls) reached. Try again tomorrow or enable MOCK_MODE."
        )
    increment_daily_usage()


def get_sarvam_providers(on_api_call: Optional[Callable[[], None]] = None) -> Tuple[STTProvider, TranslateProvider, TTSProvider]:
    hook = on_api_call or consume_paid_api_call
    return (
        SarvamSTTProvider(on_api_call=hook),
        SarvamTranslateProvider(on_api_call=hook),
        SarvamTTSProvider(on_api_call=hook),
    )


def _set_step(
    job: DubJob,
    key: str,
    status: str,
    detail: Optional[str] = None,
) -> None:
    job.steps = [
        PipelineStepState(key=s.key, label=s.label, status=status, detail=detail)
        if s.key == key
        else s
        for s in job.steps
    ]


async def run_dubbing_pipeline(
    job: DubJob,
    upload_path: Path,
    file_hash: str,
    cache_key: str,
    tokenize_fn: Callable[[str, float, float, List[str]], list],
    coverage_fn: Callable[[List[TranscriptSegment]], CoverageStats],
    save_fn: Callable[[DubJob, Optional[str]], None],
    stt: Optional[STTProvider] = None,
    translator: Optional[TranslateProvider] = None,
    tts: Optional[TTSProvider] = None,
    review_before_voice: bool = False,
) -> DubJob:
    """Execute the full live dubbing pipeline.

    When review_before_voice=True, pauses after translate with status='awaiting_review'
    so the user can edit sourceText/translatedText before voicing runs.
    """
    if stt is None or translator is None or tts is None:
        d_stt, d_tr, d_tts = get_sarvam_providers()
        stt = stt or d_stt
        translator = translator or d_tr
        tts = tts or d_tts

    work_dir = settings.CACHE_DIR / f"work-{job.id}"
    work_dir.mkdir(parents=True, exist_ok=True)
    current_step = "extract"
    keep_upload = False

    try:
        # 1. Extract audio & split to fit Sarvam 30s REST limit (scalable via STT_CHUNK_SECONDS)
        _set_step(job, "extract", "running", "Extracting audio with FFmpeg")
        save_fn(job, file_hash)

        full_wav = work_dir / "full.wav"
        extract_audio_wav(upload_path, full_wav)
        chunks_dir = work_dir / "chunks"
        chunks = split_audio_chunks(
            full_wav, chunks_dir, max_chunk_seconds=settings.STT_CHUNK_SECONDS
        )
        _set_step(job, "extract", "done", f"{len(chunks)} audio chunk(s)")
        save_fn(job, file_hash)

        # 2. Transcribe each chunk with real timestamps
        current_step = "transcribe"
        _set_step(job, "transcribe", "running", f"Transcribing {len(chunks)} chunk(s)")
        save_fn(job, file_hash)

        raw_segments: List[dict] = []
        for chunk_path, offset in chunks:
            chunk_segs = await stt.transcribe(chunk_path, job.sourceLang)
            for s in chunk_segs:
                start = round(float(s["start"]) + offset, 2)
                end = round(float(s["end"]) + offset, 2)
                if job.duration > 0:
                    end = min(end, round(job.duration, 2))
                raw_segments.append(
                    {
                        "start": start,
                        "end": max(end, round(start + 0.2, 2)),
                        "text": s["text"],
                        "confidence": s.get("confidence", 0.92),
                    }
                )

        if not raw_segments:
            raise RuntimeError("No speech detected in the uploaded video.")

        _set_step(job, "transcribe", "done", f"{len(raw_segments)} segment(s)")
        save_fn(job, file_hash)

        # 3. Translate with term lock
        current_step = "translate"
        _set_step(job, "translate", "running", f"Translating to {job.targetLang}")
        save_fn(job, file_hash)

        segments: List[TranscriptSegment] = []
        for idx, rs in enumerate(raw_segments, start=1):
            translated = await translator.translate(
                rs["text"], job.sourceLang, job.targetLang, job.lockedTerms
            )
            segments.append(
                TranscriptSegment(
                    id=f"seg-{idx}",
                    start=rs["start"],
                    end=rs["end"],
                    sourceText=rs["text"],
                    translatedText=translated,
                    words=[],
                    confidence=rs["confidence"],
                )
            )
        _set_step(job, "translate", "done", f"{len(segments)} segment(s)")
        for seg in segments:
            seg.words = tokenize_fn(seg.sourceText, seg.start, seg.end, job.lockedTerms)
        job.segments = segments
        job.coverage = coverage_fn(segments)
        save_fn(job, file_hash)

        # Pause here if user wants to review & edit transcript/translation before voicing
        if review_before_voice:
            keep_upload = True
            _set_step(job, "voice", "pending", "Waiting for review")
            _set_step(job, "merge", "pending", "Waiting for review")
            _set_step(job, "signs", "done", f"{job.coverage.total} word(s)")
            job.status = "awaiting_review"
            job.notice = (
                "Transcript and translation are ready for review. Edit any text below, "
                "then click 'Generate Voice & Video' to create the dubbed audio and MP4."
            )
            save_fn(job, file_hash)
            return job

        return await complete_voicing_pipeline(
            job=job,
            segments=segments,
            upload_path=upload_path,
            file_hash=file_hash,
            cache_key=cache_key,
            tokenize_fn=tokenize_fn,
            coverage_fn=coverage_fn,
            save_fn=save_fn,
            tts=tts,
        )

    except Exception as exc:
        job.status = "error"
        job.error = str(exc) or "Dubbing pipeline failed."
        _set_step(job, current_step, "error", job.error)
        save_fn(job, file_hash)
        return job
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        if not keep_upload:
            upload_path.unlink(missing_ok=True)


async def complete_voicing_pipeline(
    job: DubJob,
    segments: List[TranscriptSegment],
    upload_path: Optional[Path],
    file_hash: Optional[str],
    cache_key: Optional[str],
    tokenize_fn: Callable[[str, float, float, List[str]], list],
    coverage_fn: Callable[[List[TranscriptSegment]], CoverageStats],
    save_fn: Callable[[DubJob, Optional[str]], None],
    tts: Optional[TTSProvider] = None,
) -> DubJob:
    """Run TTS synthesis, timing fit, audio merge, optional MP4 mux, and sign tokenization."""
    if tts is None:
        _, _, d_tts = get_sarvam_providers()
        tts = d_tts

    work_dir = settings.CACHE_DIR / f"voice-{job.id}"
    work_dir.mkdir(parents=True, exist_ok=True)
    current_step = "voice"

    try:
        # 4. Synthesize TTS speech & fit to segment timing
        _set_step(job, "voice", "running", "Synthesizing speech")
        save_fn(job, file_hash)

        fitted_wavs: List[Tuple[Path, float]] = []
        seg_audio_dir = settings.OUTPUTS_DIR / f"{job.id}_segs"
        seg_audio_dir.mkdir(parents=True, exist_ok=True)
        for seg in segments:
            seg_raw = work_dir / f"{seg.id}_raw.wav"
            seg_fit = seg_audio_dir / f"{seg.id}.wav"
            await tts.synthesize(seg.translatedText, job.targetLang, seg_raw)
            seg_dur = max(0.2, seg.end - seg.start)
            fit_audio_to_duration(seg_raw, seg_fit, seg_dur)
            fitted_wavs.append((seg_fit, seg.start))

        _set_step(job, "voice", "done", f"{len(fitted_wavs)} clip(s)")
        save_fn(job, file_hash)

        # 5. Merge fitted segments into dubbed WAV and mux into MP4 video if source exists
        current_step = "merge"
        _set_step(job, "merge", "running", "Merging dubbed audio")
        save_fn(job, file_hash)

        total_dur = max(job.duration, max(s.end for s in segments))
        out_wav = settings.OUTPUTS_DIR / f"{job.id}.wav"
        merge_segment_audios(fitted_wavs, total_dur, out_wav)
        job.dubbedAudioUrl = f"/api/jobs/{job.id}/dubbed-audio"

        if upload_path and upload_path.exists():
            out_mp4 = settings.OUTPUTS_DIR / f"{job.id}_dubbed.mp4"
            mux_audio_into_video(upload_path, out_wav, out_mp4)
            job.dubbedVideoUrl = f"/api/jobs/{job.id}/dubbed-video"
            _set_step(job, "merge", "done", "Dubbed audio & MP4 ready")
        else:
            _set_step(job, "merge", "done", "Dubbed audio ready")
        save_fn(job, file_hash)

        # 6. Prepare ISL vocabulary tokens & coverage
        current_step = "signs"
        _set_step(job, "signs", "running", "Tokenizing for ISL lookup")
        save_fn(job, file_hash)

        for seg in segments:
            seg.words = tokenize_fn(seg.sourceText, seg.start, seg.end, job.lockedTerms)
        job.segments = segments
        job.coverage = coverage_fn(segments)
        _set_step(job, "signs", "done", f"{job.coverage.total} word(s)")

        job.status = "ready"
        job.notice = "Live dubbing complete. Download your dubbed video and SRT captions before temporary storage expires."
        if cache_key:
            set_cached(
                cache_key,
                {
                    "segments": [s.model_dump() for s in segments],
                    "dubbedAudioUrl": job.dubbedAudioUrl,
                    "dubbedVideoUrl": job.dubbedVideoUrl,
                },
            )
        save_fn(job, file_hash)
        return job

    except Exception as exc:
        job.status = "error"
        job.error = str(exc) or "Voicing/merge pipeline failed."
        _set_step(job, current_step, "error", job.error)
        save_fn(job, file_hash)
        return job
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


async def run_redub_pipeline(
    job: DubJob,
    new_segments: List[TranscriptSegment],
    target_lang: str,
    locked_terms: List[str],
    tokenize_fn: Callable[[str, float, float, List[str]], list],
    coverage_fn: Callable[[List[TranscriptSegment]], CoverageStats],
    translator: Optional[TranslateProvider] = None,
    tts: Optional[TTSProvider] = None,
) -> Tuple[DubJob, int, int]:
    """Re-dub edited segments: regenerate translation when source/lang/terms changed,
    and regenerate TTS audio for changed segments.

    Returns (updated_job, retranslated_count, resynthesized_count).
    """
    if translator is None or tts is None:
        _, d_tr, d_tts = get_sarvam_providers()
        translator = translator or d_tr
        tts = tts or d_tts

    old_by_id = {s.id: s for s in job.segments}
    lang_changed = target_lang != job.targetLang
    terms_changed = normalize_locked_terms(locked_terms) != normalize_locked_terms(job.lockedTerms)

    work_dir = settings.CACHE_DIR / f"redub-{job.id}"
    work_dir.mkdir(parents=True, exist_ok=True)

    seg_audio_dir = settings.OUTPUTS_DIR / f"{job.id}_segs"
    seg_audio_dir.mkdir(parents=True, exist_ok=True)

    retranslated = 0
    resynthesized = 0
    updated_segments: List[TranscriptSegment] = []
    fitted_wavs: List[Tuple[Path, float]] = []

    try:
        for seg in new_segments:
            prev = old_by_id.get(seg.id)
            source_changed = prev is None or prev.sourceText.strip() != seg.sourceText.strip()
            translation_manual_edit = (
                prev is not None
                and prev.translatedText.strip() != seg.translatedText.strip()
                and not source_changed
            )

            need_translate = source_changed or lang_changed or (terms_changed and not translation_manual_edit)
            if need_translate:
                seg.translatedText = await translator.translate(
                    seg.sourceText, job.sourceLang, target_lang, locked_terms
                )
                retranslated += 1

            seg_fit = seg_audio_dir / f"{seg.id}.wav"
            need_tts = need_translate or translation_manual_edit or not seg_fit.exists()
            seg.words = tokenize_fn(seg.sourceText, seg.start, seg.end, locked_terms)
            updated_segments.append(seg)

            if need_tts:
                seg_raw = work_dir / f"{seg.id}_raw.wav"
                await tts.synthesize(seg.translatedText, target_lang, seg_raw)
                fit_audio_to_duration(seg_raw, seg_fit, max(0.2, seg.end - seg.start))
                resynthesized += 1
            fitted_wavs.append((seg_fit, seg.start))

        if fitted_wavs:
            total_dur = max(job.duration, max(s.end for s in updated_segments))
            out_wav = settings.OUTPUTS_DIR / f"{job.id}.wav"
            merge_segment_audios(fitted_wavs, total_dur, out_wav)
            job.dubbedAudioUrl = f"/api/jobs/{job.id}/dubbed-audio"

        job.segments = updated_segments
        job.targetLang = target_lang
        job.lockedTerms = locked_terms
        job.coverage = coverage_fn(updated_segments)
        job.notice = (
            f"Re-dub complete: {retranslated} segment(s) retranslated, "
            f"{resynthesized} audio clip(s) regenerated."
        )
        return job, retranslated, resynthesized
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
