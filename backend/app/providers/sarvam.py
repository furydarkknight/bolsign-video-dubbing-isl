import base64
import re
from pathlib import Path
from typing import Callable, Dict, List, Optional

import httpx

from ..config import settings
from ..services.media import probe_video_duration
from .base import STTProvider, TranslateProvider, TTSProvider

SARVAM_BASE_URL = "https://api.sarvam.ai"
TRANSLATE_MAX_CHARS = 1000
TTS_MAX_CHARS = 2500

ApiCallHook = Optional[Callable[[], None]]


def _headers() -> Dict[str, str]:
    if not settings.SARVAM_API_KEY:
        raise RuntimeError("SARVAM_API_KEY is not configured.")
    return {"api-subscription-key": settings.SARVAM_API_KEY}


def _protect_terms(text: str, locked_terms: List[str]):
    mapping: Dict[str, str] = {}
    protected = text
    for idx, term in enumerate(sorted({t.strip() for t in locked_terms if t.strip()}, key=len, reverse=True)):
        token = f"__LOCK_{idx}__"
        pattern = re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE)
        if pattern.search(protected):
            mapping[token] = term
            protected = pattern.sub(token, protected)
    return protected, mapping


def _restore_terms(text: str, mapping: Dict[str, str]) -> str:
    restored = text
    for token, original in mapping.items():
        restored = restored.replace(token, original)
    return restored


def _split_text_chunks(text: str, max_chars: int) -> List[str]:
    cleaned = text.strip()
    if len(cleaned) <= max_chars:
        return [cleaned] if cleaned else []

    chunks: List[str] = []
    remaining = cleaned
    while remaining:
        if len(remaining) <= max_chars:
            chunks.append(remaining)
            break
        split_at = max(
            remaining.rfind(". ", 0, max_chars),
            remaining.rfind("। ", 0, max_chars),
            remaining.rfind(" ", 0, max_chars),
        )
        if split_at <= 0:
            split_at = max_chars
        else:
            split_at += 1
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
    return [c for c in chunks if c]


def _group_words_into_segments(
    raw_words: List[dict],
    default_confidence: float = 0.92,
    pause_gap_sec: float = 0.7,
    max_words: int = 18,
    max_duration_sec: float = 7.5,
) -> List[dict]:
    """Group word-level STT timestamps into short sentence-friendly segments."""
    cleaned: List[dict] = []
    for w in raw_words:
        if not isinstance(w, dict):
            continue
        tok = str(w.get("word") or w.get("text") or "").strip()
        if not tok:
            continue
        start = float(w.get("start_time_seconds", w.get("start", 0.0)))
        end = float(w.get("end_time_seconds", w.get("end", start + 0.1)))
        conf = float(w.get("confidence", default_confidence))
        cleaned.append({"word": tok, "start": start, "end": max(end, start), "confidence": conf})

    if not cleaned:
        return []

    segments: List[dict] = []
    bucket: List[dict] = []

    def _flush() -> None:
        if not bucket:
            return
        start = bucket[0]["start"]
        end = max(bucket[-1]["end"], start + 0.2)
        text = " ".join(item["word"] for item in bucket).strip()
        avg_conf = sum(item["confidence"] for item in bucket) / len(bucket)
        segments.append(
            {
                "start": round(start, 2),
                "end": round(end, 2),
                "text": text,
                "confidence": round(avg_conf, 3),
            }
        )
        bucket.clear()

    for item in cleaned:
        if bucket:
            gap = item["start"] - bucket[-1]["end"]
            cur_dur = item["end"] - bucket[0]["start"]
            if gap >= pause_gap_sec or len(bucket) >= max_words or cur_dur > max_duration_sec:
                _flush()
        bucket.append(item)
        if item["word"].endswith((".", "?", "!", "।")):
            _flush()

    _flush()
    return segments


class SarvamSTTProvider(STTProvider):
    """Uses Sarvam AI POST /speech-to-text (Saaras v4). Max 30s per sync REST request."""

    def __init__(self, on_api_call: ApiCallHook = None):
        self._on_api_call = on_api_call

    async def transcribe(self, audio_path: Path, source_lang: str) -> List[dict]:
        if self._on_api_call:
            self._on_api_call()

        data = {
            "model": "saaras:v4",
            "mode": "transcribe",
            "timestamp_granularity": "word",
        }
        if source_lang and source_lang.lower() not in {"auto", "unknown"}:
            data["language_code"] = source_lang

        async with httpx.AsyncClient(timeout=60.0) as client:
            with audio_path.open("rb") as f:
                files = {"file": (audio_path.name, f, "audio/wav")}
                resp = await client.post(
                    f"{SARVAM_BASE_URL}/speech-to-text",
                    headers=_headers(),
                    files=files,
                    data=data,
                )
            resp.raise_for_status()
            payload = resp.json()

        default_conf = float(payload.get("language_probability", 0.92))

        # Primary saaras:v4 word-level timestamp format -> group into short sentences
        raw_words = payload.get("words")
        if isinstance(raw_words, list) and raw_words:
            grouped = _group_words_into_segments(raw_words, default_confidence=default_conf)
            if grouped:
                return grouped

        # Segment timestamp format fallback
        raw_segments = payload.get("segments")
        if isinstance(raw_segments, list) and raw_segments:
            out: List[dict] = []
            for seg in raw_segments:
                txt = (seg.get("transcript") or seg.get("text") or "").strip()
                if not txt:
                    continue
                start = float(seg.get("start_time_seconds", seg.get("start", 0.0)))
                end = float(seg.get("end_time_seconds", seg.get("end", start + 1.0)))
                out.append(
                    {
                        "start": round(start, 2),
                        "end": round(max(end, start + 0.2), 2),
                        "text": txt,
                        "confidence": float(seg.get("confidence", default_conf)),
                    }
                )
            if out:
                return out

        # Legacy timestamps object format fallback
        legacy = payload.get("timestamps")
        if isinstance(legacy, dict) and legacy.get("words"):
            words = legacy.get("words") or []
            starts = legacy.get("start_time_seconds") or []
            ends = legacy.get("end_time_seconds") or []
            text = " ".join(str(w) for w in words).strip()
            if text:
                start = float(starts[0]) if starts else 0.0
                end = float(ends[-1]) if ends else (probe_video_duration(audio_path, required=False) or 10.0)
                return [{"start": round(start, 2), "end": round(max(end, start + 0.2), 2), "text": text, "confidence": 0.9}]

        # Plain transcript fallback using actual chunk duration
        transcript = (payload.get("transcript") or "").strip()
        if not transcript:
            return []
        chunk_dur = probe_video_duration(audio_path, required=False) or 10.0
        return [{"start": 0.0, "end": round(chunk_dur, 2), "text": transcript, "confidence": 0.9}]


class SarvamTranslateProvider(TranslateProvider):
    """Uses Sarvam AI POST /translate (Mayura v1, max 1,000 chars per request)."""

    def __init__(self, on_api_call: ApiCallHook = None):
        self._on_api_call = on_api_call

    async def translate(
        self, text: str, source_lang: str, target_lang: str, locked_terms: List[str]
    ) -> str:
        if source_lang == target_lang or not text.strip():
            return text

        chunks = _split_text_chunks(text, TRANSLATE_MAX_CHARS - 64)
        translated_parts: List[str] = []

        async with httpx.AsyncClient(timeout=30.0) as client:
            for chunk in chunks:
                protected, mapping = _protect_terms(chunk, locked_terms)
                if self._on_api_call:
                    self._on_api_call()
                resp = await client.post(
                    f"{SARVAM_BASE_URL}/translate",
                    headers={**_headers(), "Content-Type": "application/json"},
                    json={
                        "input": protected[:TRANSLATE_MAX_CHARS],
                        "source_language_code": source_lang,
                        "target_language_code": target_lang,
                        "model": "mayura:v1",
                        "mode": "modern-colloquial",
                    },
                )
                resp.raise_for_status()
                translated = resp.json().get("translated_text", chunk)
                translated_parts.append(_restore_terms(translated, mapping))

        return " ".join(translated_parts).strip()


class SarvamTTSProvider(TTSProvider):
    """Uses Sarvam AI POST /text-to-speech (Bulbul v4-flash, max 2,500 chars)."""

    def __init__(self, on_api_call: ApiCallHook = None):
        self._on_api_call = on_api_call

    async def synthesize(self, text: str, target_lang: str, out_path: Path) -> Path:
        cleaned = text.strip()
        if not cleaned:
            raise RuntimeError("Cannot synthesize empty text.")
        if len(cleaned) > TTS_MAX_CHARS:
            raise RuntimeError(f"Segment text exceeds Sarvam TTS {TTS_MAX_CHARS}-character limit.")

        if self._on_api_call:
            self._on_api_call()

        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                f"{SARVAM_BASE_URL}/text-to-speech",
                headers={**_headers(), "Content-Type": "application/json"},
                json={
                    "text": cleaned,
                    "language_code": target_lang,
                    "model": "bulbul:v4-flash",
                    "speech_sample_rate": 22050,
                },
            )
            resp.raise_for_status()
            audios = resp.json().get("audios") or []
            if not audios:
                raise RuntimeError("Sarvam TTS returned no audio data.")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(base64.b64decode(audios[0]))
            return out_path
