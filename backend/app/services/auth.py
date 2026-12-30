import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, Request

from .. import db

SESSION_TTL_DAYS = 7


def hash_password(password: str, salt_hex: Optional[str] = None) -> tuple[str, str]:
    """Hash password with scrypt and a random 16-byte salt."""
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return dk.hex(), salt.hex()


def verify_password(password: str, stored_hash: str, salt_hex: str) -> bool:
    computed, _ = hash_password(password, salt_hex=salt_hex)
    return hmac.compare_digest(computed, stored_hash)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=SESSION_TTL_DAYS)
    db.save_session(hash_session_token(token), user_id, expires.isoformat(), now.isoformat())
    return token


def _extract_bearer(request: Request) -> Optional[str]:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return None
    token = auth[7:].strip()
    return token or None


def get_optional_user(request: Request) -> Optional[dict]:
    token = _extract_bearer(request)
    if not token:
        return None
    return db.get_user_by_session(hash_session_token(token))


def require_user(request: Request) -> dict:
    user = get_optional_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in to continue.")
    return user


def delete_current_session(request: Request) -> None:
    token = _extract_bearer(request)
    if token:
        db.delete_session(hash_session_token(token))
