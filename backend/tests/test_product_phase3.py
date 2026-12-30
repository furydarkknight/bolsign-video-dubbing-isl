import hashlib
import hmac
import io
import json
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.app import config, db, main
from backend.app.services.payments import calculate_job_credits


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    uploads = data_dir / "uploads"
    outputs = data_dir / "outputs"
    cache = data_dir / "cache"
    db_path = data_dir / "bolsign.db"
    for d in (data_dir, uploads, outputs, cache):
        d.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(config.settings, "DATA_DIR", data_dir)
    monkeypatch.setattr(config.settings, "UPLOADS_DIR", uploads)
    monkeypatch.setattr(config.settings, "OUTPUTS_DIR", outputs)
    monkeypatch.setattr(config.settings, "CACHE_DIR", cache)
    monkeypatch.setattr(config.settings, "DB_PATH", db_path)
    monkeypatch.setattr(config.settings, "MOCK_MODE", False)
    monkeypatch.setattr(config.settings, "SARVAM_API_KEY", "test-sarvam-key")
    monkeypatch.setattr(config.settings, "RAZORPAY_KEY_ID", "rzp_test_123")
    monkeypatch.setattr(config.settings, "RAZORPAY_KEY_SECRET", "rzp_secret_abc")
    monkeypatch.setattr(config.settings, "RAZORPAY_WEBHOOK_SECRET", "wh_secret_xyz")
    monkeypatch.setattr(config.settings, "NEW_USER_FREE_CREDITS", 3)
    monkeypatch.setattr(config.settings, "CREDITS_PER_MINUTE", 1)
    monkeypatch.setattr(config.settings, "DAILY_SPEND_CAP_CREDITS", 10)
    monkeypatch.setattr(config.settings, "DAILY_API_CAP", 250)
    monkeypatch.setattr(config.settings, "MAX_UPLOAD_MB", 5)
    monkeypatch.setattr(config.settings, "MAX_VIDEO_SECONDS", 120)
    monkeypatch.setattr(config.settings, "RATE_LIMIT_PER_MIN", 100)
    monkeypatch.setattr(config.settings, "AUTH_REQUIRED", False)

    main._rate_buckets.clear()
    db.init_db()
    return {"uploads": uploads, "outputs": outputs, "cache": cache}


def _sign(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


class TestAuthAndPrivateJobs:
    def test_register_grants_3_free_credits_and_login_works(self, isolated_env):
        client = TestClient(main.app)

        r = client.post("/api/auth/register", json={"email": "alice@example.com", "password": "password123"})
        assert r.status_code == 200
        body = r.json()
        assert body["credits"] == 3
        token = body["token"]

        # Duplicate registration rejected
        dup = client.post("/api/auth/register", json={"email": "alice@example.com", "password": "password123"})
        assert dup.status_code == 409

        # Wrong password rejected
        bad = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "wrongpassword"})
        assert bad.status_code == 401

        # /api/auth/me returns user, balance, and signup bonus ledger entry
        me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["credits"] == 3
        assert me.json()["ledger"][0]["reason"] == "signup_bonus"

    def test_private_jobs_isolated_per_user(self, isolated_env):
        client = TestClient(main.app)
        t1 = client.post("/api/auth/register", json={"email": "u1@example.com", "password": "password123"}).json()["token"]
        t2 = client.post("/api/auth/register", json={"email": "u2@example.com", "password": "password123"}).json()["token"]

        with patch("backend.app.main.probe_video_duration", return_value=30.0):
            res = client.post(
                "/api/jobs",
                headers={"Authorization": f"Bearer {t1}"},
                files={"file": ("secret.mp4", io.BytesIO(b"video1"), "video/mp4")},
                data={"rights_confirmed": "true"},
            )
        assert res.status_code == 202
        job_id = res.json()["id"]

        # Unauthenticated rejected
        assert client.get(f"/api/jobs/{job_id}").status_code == 401
        # Other user rejected
        assert client.get(f"/api/jobs/{job_id}", headers={"Authorization": f"Bearer {t2}"}).status_code == 403
        # Owner allowed
        assert client.get(f"/api/jobs/{job_id}", headers={"Authorization": f"Bearer {t1}"}).status_code == 200

        # List jobs returns only owner's jobs
        assert len(client.get("/api/jobs", headers={"Authorization": f"Bearer {t1}"}).json()) == 1
        assert len(client.get("/api/jobs", headers={"Authorization": f"Bearer {t2}"}).json()) == 0


class TestCreditsRefundsAndSpendCap:
    def test_credit_pricing_per_minute_rounded_up(self, isolated_env):
        assert calculate_job_credits(1) == 1
        assert calculate_job_credits(60) == 1
        assert calculate_job_credits(61) == 2
        assert calculate_job_credits(120) == 2

    def test_failed_job_automatically_refunds_credits(self, isolated_env):
        client = TestClient(main.app)
        reg = client.post("/api/auth/register", json={"email": "refund@example.com", "password": "password123"}).json()
        token = reg["token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Trigger failure in pipeline (no ffmpeg installed / mocked error)
        with (
            patch("backend.app.main.probe_video_duration", return_value=75.0),  # costs 2 credits
            patch("backend.app.services.pipeline.extract_audio_wav", side_effect=RuntimeError("boom")),
        ):
            res = client.post(
                "/api/jobs",
                headers=headers,
                files={"file": ("fail.mp4", io.BytesIO(b"fail-video"), "video/mp4")},
                data={"rights_confirmed": "true"},
            )
        assert res.status_code == 202
        job = client.get(f"/api/jobs/{res.json()['id']}", headers=headers).json()
        assert job["status"] == "error"
        assert job["creditsCharged"] == 2
        assert "refunded 2" in (job["notice"] or "").lower()

        # Balance restored to 3 and ledger has signup_bonus (+3), job_charge (-2), job_refund (+2)
        me = client.get("/api/auth/me", headers=headers).json()
        assert me["credits"] == 3
        reasons = {entry["reason"] for entry in me["ledger"]}
        assert {"signup_bonus", "job_charge", "job_refund"}.issubset(reasons)
        assert db.get_daily_spend_credits() == 0

    def test_insufficient_credits_returns_402(self, isolated_env):
        client = TestClient(main.app)
        reg = client.post("/api/auth/register", json={"email": "broke@example.com", "password": "password123"}).json()
        token = reg["token"]
        db.add_ledger_entry(reg["user"]["id"], -3, "manual_adjust", "adj-1")

        with patch("backend.app.main.probe_video_duration", return_value=30.0):
            res = client.post(
                "/api/jobs",
                headers={"Authorization": f"Bearer {token}"},
                files={"file": ("v.mp4", io.BytesIO(b"bytes"), "video/mp4")},
                data={"rights_confirmed": "true"},
            )
        assert res.status_code == 402

    def test_global_daily_spend_cap_returns_429(self, isolated_env, monkeypatch):
        monkeypatch.setattr(config.settings, "DAILY_SPEND_CAP_CREDITS", 1)
        db.add_daily_spend_credits(1)
        client = TestClient(main.app)
        reg = client.post("/api/auth/register", json={"email": "cap@example.com", "password": "password123"}).json()

        with patch("backend.app.main.probe_video_duration", return_value=30.0):
            res = client.post(
                "/api/jobs",
                headers={"Authorization": f"Bearer {reg['token']}"},
                files={"file": ("v.mp4", io.BytesIO(b"bytes"), "video/mp4")},
                data={"rights_confirmed": "true"},
            )
        assert res.status_code == 429


class TestRazorpayAndDeleteMyData:
    def test_razorpay_verify_and_duplicate_webhook_idempotency(self, isolated_env):
        client = TestClient(main.app)
        reg = client.post("/api/auth/register", json={"email": "pay@example.com", "password": "password123"}).json()
        user_id = reg["user"]["id"]
        headers = {"Authorization": f"Bearer {reg['token']}"}

        # Seed a created order (10 credits)
        db.save_payment_order("order_test_001", user_id, credits=10, amount_paise=4900)

        # Invalid signature rejected
        bad = client.post(
            "/api/payments/razorpay/verify",
            headers=headers,
            json={
                "razorpay_order_id": "order_test_001",
                "razorpay_payment_id": "pay_001",
                "razorpay_signature": "bad_sig",
            },
        )
        assert bad.status_code == 400

        # Valid checkout signature fulfills order (+10 credits -> total 13)
        valid_sig = _sign("rzp_secret_abc", b"order_test_001|pay_001")
        ok = client.post(
            "/api/payments/razorpay/verify",
            headers=headers,
            json={
                "razorpay_order_id": "order_test_001",
                "razorpay_payment_id": "pay_001",
                "razorpay_signature": valid_sig,
            },
        )
        assert ok.status_code == 200
        assert ok.json()["credited"] is True
        assert ok.json()["balance"] == 13

        # Duplicate webhook with valid raw HMAC signature does NOT double-credit
        raw_payload = json.dumps(
            {
                "event": "order.paid",
                "payload": {
                    "payment": {"entity": {"id": "pay_001", "order_id": "order_test_001"}},
                },
            }
        ).encode("utf-8")
        bad_wh = client.post(
            "/api/payments/razorpay/webhook",
            content=raw_payload,
            headers={"X-Razorpay-Signature": "invalid", "Content-Type": "application/json"},
        )
        assert bad_wh.status_code == 400

        wh_sig = _sign("wh_secret_xyz", raw_payload)
        wh1 = client.post(
            "/api/payments/razorpay/webhook",
            content=raw_payload,
            headers={"X-Razorpay-Signature": wh_sig, "Content-Type": "application/json"},
        )
        assert wh1.status_code == 200
        assert db.get_credit_balance(user_id) == 13  # still 13, not 23!

    def test_delete_my_data_removes_account_and_jobs(self, isolated_env):
        client = TestClient(main.app)
        reg = client.post("/api/auth/register", json={"email": "del@example.com", "password": "password123"}).json()
        headers = {"Authorization": f"Bearer {reg['token']}"}

        d = client.delete("/api/auth/me", headers=headers)
        assert d.status_code == 200
        assert d.json()["deleted"]["users"] == 1
        assert client.get("/api/auth/me", headers=headers).status_code == 401
