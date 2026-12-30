import os
import shutil
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


def _bool_env(name: str, default: bool = True) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return int(raw.strip())


def _default_trusted_proxy_hops() -> int:
    raw = os.getenv("TRUSTED_PROXY_HOPS")
    if raw is not None and raw.strip():
        return max(0, int(raw.strip()))
    # Render sets RENDER=true in production behind its single edge proxy.
    return 1 if _bool_env("RENDER", False) else 0


SUPPORTED_LANGUAGES = (
    "en-IN",
    "hi-IN",
    "bn-IN",
    "ta-IN",
    "te-IN",
    "mr-IN",
    "gu-IN",
    "kn-IN",
    "ml-IN",
    "pa-IN",
    "od-IN",
)


class Settings:
    MOCK_MODE: bool = _bool_env("MOCK_MODE", True)
    PORT: int = _int_env("PORT", 8000)
    MAX_UPLOAD_MB: int = _int_env("MAX_UPLOAD_MB", 60)
    MAX_VIDEO_SECONDS: int = _int_env("MAX_VIDEO_SECONDS", 120)
    STT_CHUNK_SECONDS: float = float(os.getenv("STT_CHUNK_SECONDS", "28.0"))
    JOB_RETENTION_MINUTES: int = _int_env("JOB_RETENTION_MINUTES", 45)
    DAILY_API_CAP: int = _int_env("DAILY_API_CAP", 250)
    MAX_REDUBS_PER_JOB: int = _int_env("MAX_REDUBS_PER_JOB", 3)
    MAX_SEGMENTS_PER_JOB: int = _int_env("MAX_SEGMENTS_PER_JOB", 120)
    MAX_SEGMENT_TEXT_CHARS: int = _int_env("MAX_SEGMENT_TEXT_CHARS", 1500)
    DAILY_SPEND_CAP_CREDITS: int = _int_env("DAILY_SPEND_CAP_CREDITS", 100)
    CREDITS_PER_MINUTE: int = _int_env("CREDITS_PER_MINUTE", 1)
    NEW_USER_FREE_CREDITS: int = _int_env("NEW_USER_FREE_CREDITS", 3)
    CREDIT_PACK_CREDITS: int = _int_env("CREDIT_PACK_CREDITS", 10)
    CREDIT_PACK_PRICE_PAISE: int = _int_env("CREDIT_PACK_PRICE_PAISE", 4900)
    AUTH_REQUIRED: bool = _bool_env("AUTH_REQUIRED", False)
    TRUSTED_PROXY_HOPS: int = _default_trusted_proxy_hops()
    RATE_LIMIT_PER_MIN: int = _int_env("RATE_LIMIT_PER_MIN", 30)
    SARVAM_API_KEY: str = os.getenv("SARVAM_API_KEY", "").strip()
    RAZORPAY_KEY_ID: str = os.getenv("RAZORPAY_KEY_ID", "").strip()
    RAZORPAY_KEY_SECRET: str = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
    RAZORPAY_WEBHOOK_SECRET: str = os.getenv("RAZORPAY_WEBHOOK_SECRET", "").strip()

    STT_PROVIDER: str = os.getenv("STT_PROVIDER", "sarvam").strip().lower()
    TRANSLATE_PROVIDER: str = os.getenv("TRANSLATE_PROVIDER", "sarvam").strip().lower()
    TTS_PROVIDER: str = os.getenv("TTS_PROVIDER", "sarvam").strip().lower()

    DATA_DIR: Path = Path(os.getenv("DATA_DIR", "./data")).resolve()
    UPLOADS_DIR: Path = DATA_DIR / "uploads"
    OUTPUTS_DIR: Path = DATA_DIR / "outputs"
    CACHE_DIR: Path = DATA_DIR / "cache"
    DB_PATH: Path = DATA_DIR / "bolsign.db"
    FRONTEND_DIST: Path = Path(__file__).resolve().parents[2] / "frontend" / "dist"

    @property
    def ffmpeg_available(self) -> bool:
        return shutil.which("ffmpeg") is not None

    @property
    def ffprobe_available(self) -> bool:
        return shutil.which("ffprobe") is not None

    @property
    def sarvam_configured(self) -> bool:
        return bool(self.SARVAM_API_KEY)

    @property
    def razorpay_configured(self) -> bool:
        return bool(self.RAZORPAY_KEY_ID and self.RAZORPAY_KEY_SECRET)


settings = Settings()
for d in (settings.DATA_DIR, settings.UPLOADS_DIR, settings.OUTPUTS_DIR, settings.CACHE_DIR):
    d.mkdir(parents=True, exist_ok=True)
