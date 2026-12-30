import hashlib
import hmac
import math
import uuid
from typing import Optional

import httpx

from ..config import settings

RAZORPAY_ORDERS_URL = "https://api.razorpay.com/v1/orders"


def calculate_job_credits(duration_seconds: float) -> int:
    """Price credits per minute of video, rounded up."""
    secs = max(1.0, float(duration_seconds))
    minutes = math.ceil(secs / 60.0)
    return minutes * settings.CREDITS_PER_MINUTE


def verify_checkout_signature(
    order_id: str, payment_id: str, signature: str, key_secret: Optional[str] = None
) -> bool:
    """Verify Razorpay Checkout signature: HMAC-SHA256(key_secret, 'order_id|payment_id')."""
    secret = key_secret if key_secret is not None else settings.RAZORPAY_KEY_SECRET
    if not secret or not signature:
        return False
    msg = f"{order_id}|{payment_id}".encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.strip())


def verify_webhook_signature(
    raw_body: bytes, signature: str, webhook_secret: Optional[str] = None
) -> bool:
    """Verify Razorpay Webhook signature: HMAC-SHA256(webhook_secret, raw_body)."""
    secret = webhook_secret if webhook_secret is not None else settings.RAZORPAY_WEBHOOK_SECRET
    if not secret or not signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.strip())


async def create_razorpay_order(
    amount_paise: int,
    currency: str,
    receipt: str,
    notes: dict,
) -> dict:
    """Create a Razorpay order in test/live mode via REST API.

    In MOCK_MODE when Razorpay keys are absent, returns a clearly labelled mock order.
    """
    if not settings.razorpay_configured:
        if settings.MOCK_MODE:
            return {
                "id": f"order_mock_{uuid.uuid4().hex[:12]}",
                "amount": amount_paise,
                "currency": currency,
                "receipt": receipt,
                "status": "created",
                "mock": True,
            }
        raise RuntimeError("RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET are not configured.")

    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            RAZORPAY_ORDERS_URL,
            auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET),
            json={
                "amount": amount_paise,
                "currency": currency,
                "receipt": receipt,
                "notes": notes,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        data["mock"] = False
        return data
