import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional
from .config import settings
from .models import DubJob


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(settings.DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                file_hash TEXT,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cache (
                cache_key TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_usage (
                day TEXT PRIMARY KEY,
                count INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.commit()


def save_job(job: DubJob, file_hash: Optional[str] = None) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO jobs (id, file_hash, payload, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (job.id, file_hash, job.model_dump_json(), job.createdAt),
        )
        conn.commit()


def load_job(job_id: str) -> Optional[DubJob]:
    with get_conn() as conn:
        row = conn.execute("SELECT payload FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not row:
            return None
        return DubJob.model_validate_json(row["payload"])


def get_cached(cache_key: str) -> Optional[dict]:
    with get_conn() as conn:
        row = conn.execute("SELECT payload FROM cache WHERE cache_key = ?", (cache_key,)).fetchone()
        if not row:
            return None
        return json.loads(row["payload"])


def set_cached(cache_key: str, data: dict) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO cache (cache_key, payload, created_at) VALUES (?, ?, ?)",
            (cache_key, json.dumps(data), datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()


def _today_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def get_daily_usage() -> int:
    with get_conn() as conn:
        row = conn.execute("SELECT count FROM daily_usage WHERE day = ?", (_today_key(),)).fetchone()
        return int(row["count"]) if row else 0


def increment_daily_usage() -> int:
    day = _today_key()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO daily_usage (day, count) VALUES (?, 1)
            ON CONFLICT(day) DO UPDATE SET count = count + 1
            """,
            (day,),
        )
        conn.commit()
        return get_daily_usage()


def delete_expired_records(retention_minutes: int) -> Dict[str, int]:
    """Delete expired job and cache rows older than retention_minutes."""
    cutoff_iso = (datetime.now(timezone.utc) - timedelta(minutes=retention_minutes)).isoformat()
    with get_conn() as conn:
        cur_jobs = conn.execute("DELETE FROM jobs WHERE created_at < ?", (cutoff_iso,))
        cur_cache = conn.execute("DELETE FROM cache WHERE created_at < ?", (cutoff_iso,))
        conn.commit()
        return {
            "jobs": cur_jobs.rowcount if cur_jobs.rowcount is not None and cur_jobs.rowcount >= 0 else 0,
            "cache": cur_cache.rowcount if cur_cache.rowcount is not None and cur_cache.rowcount >= 0 else 0,
        }
