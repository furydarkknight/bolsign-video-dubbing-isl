import shutil
import time
from typing import Dict
from ..config import settings
from ..db import delete_expired_records


def cleanup_expired() -> Dict[str, int]:
    """Remove expired temporary files/folders and database job/cache rows."""
    cutoff = time.time() - (settings.JOB_RETENTION_MINUTES * 60)
    files_removed = 0
    for folder in (settings.UPLOADS_DIR, settings.OUTPUTS_DIR, settings.CACHE_DIR):
        if not folder.exists():
            continue
        for item in folder.iterdir():
            try:
                if item.stat().st_mtime >= cutoff:
                    continue
                if item.is_file():
                    item.unlink()
                    files_removed += 1
                elif item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
                    files_removed += 1
            except OSError:
                pass

    db_removed = delete_expired_records(settings.JOB_RETENTION_MINUTES)
    return {
        "files": files_removed,
        "jobs": db_removed["jobs"],
        "cache": db_removed["cache"],
    }


def cleanup_old_files() -> int:
    """Backward-compatible wrapper returning total removed files + DB rows."""
    stats = cleanup_expired()
    return stats["files"] + stats["jobs"] + stats["cache"]
