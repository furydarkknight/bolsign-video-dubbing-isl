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


class Settings:
    MOCK_MODE: bool = _bool_env("MOCK_MODE", True)
    PORT: int = int(os.getenv("PORT", "8000"))
    MAX_UPLOAD_MB: int = int(os.getenv("MAX_UPLOAD_MB", "60"))
    MAX_VIDEO_SECONDS: int = int(os.getenv("MAX_VIDEO_SECONDS", "120"))
    JOB_RETENTION_MINUTES: int = int(os.getenv("JOB_RETENTION_MINUTES", "45"))
    DAILY_API_CAP: int = int(os.getenv("DAILY_API_CAP", "25"))
    SARVAM_API_KEY: str = os.getenv("SARVAM_API_KEY", "").strip()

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
    def sarvam_configured(self) -> bool:
        return bool(self.SARVAM_API_KEY)


settings = Settings()
for d in (settings.DATA_DIR, settings.UPLOADS_DIR, settings.OUTPUTS_DIR, settings.CACHE_DIR):
    d.mkdir(parents=True, exist_ok=True)
