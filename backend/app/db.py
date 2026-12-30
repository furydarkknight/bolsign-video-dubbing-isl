import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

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
                user_id TEXT,
                file_hash TEXT,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        # Safe migration for existing databases created before user_id column
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(jobs)").fetchall()}
        if "user_id" not in cols:
            conn.execute("ALTER TABLE jobs ADD COLUMN user_id TEXT")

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
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_spend (
                day TEXT PRIMARY KEY,
                credits INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS credit_ledger (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                delta INTEGER NOT NULL,
                reason TEXT NOT NULL,
                ref_id TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_ledger_reason_ref
            ON credit_ledger (reason, ref_id)
            WHERE ref_id IS NOT NULL
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS payment_orders (
                order_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                credits INTEGER NOT NULL,
                amount_paise INTEGER NOT NULL,
                currency TEXT NOT NULL,
                status TEXT NOT NULL,
                payment_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


# --- Jobs ---

def save_job(job: DubJob, file_hash: Optional[str] = None) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO jobs (id, user_id, file_hash, payload, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (job.id, job.userId, file_hash, job.model_dump_json(), job.createdAt),
        )
        conn.commit()


def load_job(job_id: str) -> Optional[DubJob]:
    with get_conn() as conn:
        row = conn.execute("SELECT payload FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not row:
            return None
        return DubJob.model_validate_json(row["payload"])


def list_user_jobs(user_id: str, limit: int = 20) -> List[DubJob]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT payload FROM jobs WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [DubJob.model_validate_json(r["payload"]) for r in rows]


# --- Cache ---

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


# --- Daily quotas ---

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


def get_daily_spend_credits() -> int:
    with get_conn() as conn:
        row = conn.execute("SELECT credits FROM daily_spend WHERE day = ?", (_today_key(),)).fetchone()
        return int(row["credits"]) if row else 0


def add_daily_spend_credits(delta: int) -> int:
    day = _today_key()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO daily_spend (day, credits) VALUES (?, ?)
            ON CONFLICT(day) DO UPDATE SET credits = MAX(0, credits + excluded.credits)
            """,
            (day, delta),
        )
        conn.commit()
        return get_daily_spend_credits()


# --- Users & Sessions ---

def create_user(user_id: str, email: str, password_hash: str, password_salt: str, free_credits: int) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    norm_email = email.strip().lower()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO users (id, email, password_hash, password_salt, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, norm_email, password_hash, password_salt, now),
        )
        if free_credits > 0:
            conn.execute(
                "INSERT INTO credit_ledger (user_id, delta, reason, ref_id, created_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, free_credits, "signup_bonus", f"signup:{user_id}", now),
            )
        conn.commit()
    return {"id": user_id, "email": norm_email, "createdAt": now}


def get_user_by_email(email: str) -> Optional[dict]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, email, password_hash, password_salt, created_at FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()
        return dict(row) if row else None


def save_session(token_hash: str, user_id: str, expires_at: str, created_at: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (token_hash, user_id, expires_at, created_at),
        )
        conn.commit()


def get_user_by_session(token_hash: str) -> Optional[dict]:
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.email, u.created_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ? AND s.expires_at > ?
            """,
            (token_hash, now_iso),
        ).fetchone()
        if not row:
            return None
        return {"id": row["id"], "email": row["email"], "createdAt": row["created_at"]}


def delete_session(token_hash: str) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
        conn.commit()


# --- Credit Ledger & Razorpay Orders ---

def get_credit_balance(user_id: str) -> int:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(delta), 0) AS bal FROM credit_ledger WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        return int(row["bal"]) if row else 0


def list_ledger_entries(user_id: str, limit: int = 50) -> List[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, delta, reason, ref_id, created_at
            FROM credit_ledger
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
        return [
            {
                "id": r["id"],
                "delta": r["delta"],
                "reason": r["reason"],
                "refId": r["ref_id"],
                "createdAt": r["created_at"],
            }
            for r in rows
        ]


def add_ledger_entry(user_id: str, delta: int, reason: str, ref_id: Optional[str] = None) -> bool:
    """Insert a ledger entry idempotently (returns False if (reason, ref_id) already exists)."""
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        try:
            conn.execute(
                "INSERT INTO credit_ledger (user_id, delta, reason, ref_id, created_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, delta, reason, ref_id, now),
            )
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False


def charge_job_credits(user_id: str, job_id: str, amount: int) -> bool:
    """Atomically verify balance >= amount and record debit in ledger."""
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT COALESCE(SUM(delta), 0) AS bal FROM credit_ledger WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        bal = int(row["bal"]) if row else 0
        if bal < amount:
            conn.rollback()
            return False
        conn.execute(
            "INSERT INTO credit_ledger (user_id, delta, reason, ref_id, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, -amount, "job_charge", job_id, now),
        )
        conn.commit()
    add_daily_spend_credits(amount)
    return True


def refund_job_credits(user_id: str, job_id: str, amount: int) -> bool:
    """Idempotently refund charged credits for a failed job."""
    if not user_id or amount <= 0:
        return False
    refunded = add_ledger_entry(user_id, amount, "job_refund", job_id)
    if refunded:
        add_daily_spend_credits(-amount)
    return refunded


def save_payment_order(
    order_id: str, user_id: str, credits: int, amount_paise: int, currency: str = "INR", status: str = "created"
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO payment_orders
            (order_id, user_id, credits, amount_paise, currency, status, payment_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?)
            """,
            (order_id, user_id, credits, amount_paise, currency, status, now, now),
        )
        conn.commit()


def get_payment_order(order_id: str) -> Optional[dict]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM payment_orders WHERE order_id = ?", (order_id,)).fetchone()
        return dict(row) if row else None


def fulfill_payment_order(order_id: str, payment_id: str) -> bool:
    """Idempotently mark order paid and credit user's ledger once (safe for duplicate webhooks)."""
    order = get_payment_order(order_id)
    if not order:
        return False
    now = datetime.now(timezone.utc).isoformat()
    credited = add_ledger_entry(
        order["user_id"], int(order["credits"]), "razorpay_purchase", order_id
    )
    with get_conn() as conn:
        conn.execute(
            "UPDATE payment_orders SET status = 'paid', payment_id = ?, updated_at = ? WHERE order_id = ?",
            (payment_id, now, order_id),
        )
        conn.commit()
    return credited


def delete_user_data(user_id: str) -> Dict[str, int]:
    """Delete all personal data for a user (Phase 5 delete-my-data support)."""
    with get_conn() as conn:
        j = conn.execute("DELETE FROM jobs WHERE user_id = ?", (user_id,)).rowcount or 0
        s = conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,)).rowcount or 0
        l = conn.execute("DELETE FROM credit_ledger WHERE user_id = ?", (user_id,)).rowcount or 0
        p = conn.execute("DELETE FROM payment_orders WHERE user_id = ?", (user_id,)).rowcount or 0
        u = conn.execute("DELETE FROM users WHERE id = ?", (user_id,)).rowcount or 0
        conn.commit()
        return {"users": u, "sessions": s, "jobs": j, "ledger": l, "orders": p}


# --- Expiration Cleanup ---

def delete_expired_records(retention_minutes: int) -> Dict[str, int]:
    """Delete expired job and cache rows older than retention_minutes."""
    cutoff_iso = (datetime.now(timezone.utc) - timedelta(minutes=retention_minutes)).isoformat()
    with get_conn() as conn:
        cur_jobs = conn.execute("DELETE FROM jobs WHERE created_at < ?", (cutoff_iso,))
        cur_cache = conn.execute("DELETE FROM cache WHERE created_at < ?", (cutoff_iso,))
        conn.execute("DELETE FROM sessions WHERE expires_at < ?", (datetime.now(timezone.utc).isoformat(),))
        conn.commit()
        return {
            "jobs": cur_jobs.rowcount if cur_jobs.rowcount is not None and cur_jobs.rowcount >= 0 else 0,
            "cache": cur_cache.rowcount if cur_cache.rowcount is not None and cur_cache.rowcount >= 0 else 0,
        }
