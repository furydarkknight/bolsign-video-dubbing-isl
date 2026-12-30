import time
from pathlib import Path
from ..config import settings


def cleanup_old_files() -> int:
    """Remove temporary uploaded/output files older than JOB_RETENTION_MINUTES."""
    cutoff = time.time() - (settings.JOB_RETENTION_MINUTES * 60)
    removed = 0
    for folder in (settings.UPLOADS_DIR, settings.OUTPUTS_DIR):
        if not folder.exists():
            continue
        for item in folder.iterdir():
            if item.is_file() and item.stat().st_mtime < cutoff:
                try:
                    item.unlink()
                    removed += 1
                except OSError:
                    pass
    return removed
