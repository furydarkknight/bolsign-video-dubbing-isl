import re
from pathlib import Path
from typing import Dict, List
import httpx
from ..config import settings
from .base import STTProvider, TranslateProvider, TTSProvider

SARVAM_BASE_URL = "https://api.sarvam.ai"


def _headers() -> Dict[str, str]:
    if not settings.SARVAM_API_KEY:
        raise RuntimeError("SARVAM_API_KEY is not configured.")
    return {"api-subscription-key": settings.SARVAM_API_KEY}


def _protect_terms(text: str, locked_terms: List[str]):
    mapping: Dict[str, str] = {}
    protected = text
    for idx, term in enumerate(sorted(set(locked_terms), key=len, reverse=True)):
        clean = term.strip()
        if not clean:
            continue
        token = f"__LOCK_{idx}__"
        pattern = re.compile(rf"\b{re.escape(clean)}\b", re.IGNORECASE)
        if pattern.search(protected):
            mapping[token] = clean
            protected = pattern.sub(token, protected)
    return protected, mapping


def _restore_terms(text: str, mapping: Dict[str, str]) -> str:
    restored = text
    for token, original in mapping.items():
        restored = restored.replace(token, original)
    return restored


class SarvamSTTProvider(STTProvider):
    """Uses Sarvam AI POST /speech-to-text (Saaras v4). Max 30s per sync request."""

    async def transcribe(self, audio_path: Path, source_lang: str) -> List[dict]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            with audio_path.open("rb") as f:
                files = {"file": (audio_path.name, f, "audio/wav")}
                data = {"model": "saaras:v4", "mode": "transcribe"}
                resp = await client.post(
                    f"{SARVAM_BASE_URL}/speech-to-text",
                    headers=_headers(),
                    files=files,
                    data=data,
                )
            resp.raise_for_status()
            payload = resp.json()
            transcript = (payload.get("transcript") or "").strip()
            if not transcript:
                return []
            return [{"start": 0.0, "end": 10.0, "text": transcript, "confidence": 0.92}]


class SarvamTranslateProvider(TranslateProvider):
    """Uses Sarvam AI POST /translate (Mayura v1)."""

    async def translate(
        self, text: str, source_lang: str, target_lang: str, locked_terms: List[str]
    ) -> str:
        if source_lang == target_lang or not text.strip():
            return text
        protected, mapping = _protect_terms(text, locked_terms)
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{SARVAM_BASE_URL}/translate",
                headers={**_headers(), "Content-Type": "application/json"},
                json={
                    "input": protected[:1000],
                    "source_language_code": source_lang,
                    "target_language_code": target_lang,
                    "model": "mayura:v1",
                    "mode": "modern-colloquial",
                },
            )
            resp.raise_for_status()
            translated = resp.json().get("translated_text", text)
            return _restore_terms(translated, mapping)


class SarvamTTSProvider(TTSProvider):
    """Uses Sarvam AI POST /text-to-speech (Bulbul v4-flash)."""

    async def synthesize(self, text: str, target_lang: str, out_path: Path) -> Path:
        import base64

        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                f"{SARVAM_BASE_URL}/text-to-speech",
                headers={**_headers(), "Content-Type": "application/json"},
                json={
                    "text": text[:2500],
                    "language_code": target_lang,
                    "model": "bulbul:v4-flash",
                    "speech_sample_rate": 22050,
                },
            )
            resp.raise_for_status()
            audios = resp.json().get("audios") or []
            if not audios:
                raise RuntimeError("Sarvam TTS returned no audio data.")
            out_path.write_bytes(base64.b64decode(audios[0]))
            return out_path
