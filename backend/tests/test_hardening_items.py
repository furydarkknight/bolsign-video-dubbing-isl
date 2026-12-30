import asyncio
import base64
import hashlib
import io
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.app import config, db, main
from backend.app.models import DubJob, PipelineStepState, TranscriptSegment
from backend.app.services.pipeline import (
    SegmentValidationError,
    build_cache_key,
    complete_voicing_pipeline,
    estimate_job_api_calls,
    validate_segments,
)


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
    monkeypatch.setattr(config.settings, "SARVAM_API_KEY", "test-key")
    monkeypatch.setattr(config.settings, "DAILY_API_CAP", 250)
    monkeypatch.setattr(config.settings, "DAILY_SPEND_CAP_CREDITS", 100)
    monkeypatch.setattr(config.settings, "MAX_REDUBS_PER_JOB", 2)
    monkeypatch.setattr(config.settings, "MAX_SEGMENTS_PER_JOB", 10)
    monkeypatch.setattr(config.settings, "MAX_SEGMENT_TEXT_CHARS", 200)
    monkeypatch.setattr(config.settings, "MAX_UPLOAD_MB", 5)
    monkeypatch.setattr(config.settings, "MAX_VIDEO_SECONDS", 120)
    monkeypatch.setattr(config.settings, "AUTH_REQUIRED", False)
    monkeypatch.setattr(config.settings, "RATE_LIMIT_PER_MIN", 100)

    main._rate_buckets.clear()
    db.init_db()
    return {"uploads": uploads, "outputs": outputs, "cache": cache}


def _register_headers(client: TestClient, email: str = "user@example.com") -> dict:
    res = client.post("/api/auth/register", json={"email": email, "password": "password123"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


class TestHardeningItems:
    def test_item2_voice_retranslates_changed_source_keeps_manual_translation(self, isolated_env):
        client = TestClient(main.app)
        headers = _register_headers(client, "item2@example.com")
        tr_calls = []

        seg1 = TranscriptSegment(id="seg-1", start=0.0, end=3.0, sourceText="Hello array", translatedText="OLD1")
        seg2 = TranscriptSegment(id="seg-2", start=3.0, end=6.0, sourceText="Use loop", translatedText="OLD2")
        job = DubJob(
            id="job-item2",
            userId=client.get("/api/auth/me", headers=headers).json()["user"]["id"],
            duration=6.0,
            title="t",
            filename="t.mp4",
            sourceLang="en-IN",
            targetLang="hi-IN",
            mockMode=False,
            status="awaiting_review",
            segments=[seg1, seg2],
            steps=[
                PipelineStepState(key="extract", label="Extract", status="done"),
                PipelineStepState(key="transcribe", label="Transcribe", status="done"),
                PipelineStepState(key="translate", label="Translate", status="done"),
                PipelineStepState(key="voice", label="Voice", status="pending"),
                PipelineStepState(key="merge", label="Merge", status="pending"),
                PipelineStepState(key="signs", label="Signs", status="done"),
            ],
            lockedTerms=["array"],
            createdAt="2026-12-30T00:00:00+00:00",
        )
        db.save_job(job)

        async def _mock_post(url, headers=None, files=None, data=None, json=None):
            r = MagicMock()
            r.raise_for_status = MagicMock()
            if url.endswith("/translate"):
                tr_calls.append(json["input"])
                r.json.return_value = {"translated_text": f"NEW_TR({json['input']})"}
            elif url.endswith("/text-to-speech"):
                r.json.return_value = {"audios": [base64.b64encode(b"WAV").decode()]}
            return r

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.post.side_effect = _mock_post

        def _fake_fit(i, o, d):
            o.write_bytes(b"fit")
            return o

        def _fake_merge(sw, total, o):
            o.write_bytes(b"merged")
            return o

        # seg-1: source changed -> MUST retranslate
        # seg-2: manual translation edit only -> MUST keep manual translation
        payload = {
            "targetLang": "hi-IN",
            "lockedTerms": ["array"],
            "segments": [
                {"id": "seg-1", "start": 0.0, "end": 3.0, "sourceText": "Updated array text", "translatedText": "OLD1"},
                {"id": "seg-2", "start": 3.0, "end": 6.0, "sourceText": "Use loop", "translatedText": "MANUAL_HI"},
            ],
        }

        with (
            patch("backend.app.services.pipeline.fit_audio_to_duration", side_effect=_fake_fit),
            patch("backend.app.services.pipeline.merge_segment_audios", side_effect=_fake_merge),
            patch("backend.app.providers.sarvam.httpx.AsyncClient", return_value=mock_client),
        ):
            res = client.post(f"/api/jobs/{job.id}/voice", headers=headers, json=payload)

        assert res.status_code == 200
        done = res.json()
        assert len(tr_calls) == 1
        assert "NEW_TR(" in done["segments"][0]["translatedText"]
        assert done["segments"][1]["translatedText"] == "MANUAL_HI"

    def test_item3_redub_rebuilds_mp4_and_bumps_media_version(self, isolated_env):
        client = TestClient(main.app)
        headers = _register_headers(client, "item3@example.com")
        uid = client.get("/api/auth/me", headers=headers).json()["user"]["id"]
        upload = isolated_env["uploads"] / "job-item3.mp4"
        upload.write_bytes(b"orig-mp4")

        seg1 = TranscriptSegment(id="seg-1", start=0.0, end=4.0, sourceText="Hello", translatedText="नमस्ते")
        job = DubJob(
            id="job-item3",
            userId=uid,
            duration=4.0,
            title="t",
            filename="t.mp4",
            sourceLang="en-IN",
            targetLang="hi-IN",
            mockMode=False,
            status="ready",
            mediaVersion=1,
            dubbedAudioUrl="/api/jobs/job-item3/dubbed-audio?v=1",
            dubbedVideoUrl="/api/jobs/job-item3/dubbed-video?v=1",
            segments=[seg1],
            createdAt="2026-12-30T00:00:00+00:00",
        )
        db.save_job(job)

        mux_calls = []

        def _fake_fit(i, o, d):
            o.write_bytes(b"fit")
            return o

        def _fake_merge(sw, total, o):
            o.write_bytes(b"wav-v2")
            return o

        def _fake_mux(v, a, o):
            mux_calls.append((v, a, o))
            o.write_bytes(b"mp4-v2")
            return o

        async def _mock_post(url, headers=None, files=None, data=None, json=None):
            r = MagicMock()
            r.raise_for_status = MagicMock()
            if url.endswith("/text-to-speech"):
                r.json.return_value = {"audios": [base64.b64encode(b"WAV2").decode()]}
            return r

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.post.side_effect = _mock_post

        with (
            patch("backend.app.services.pipeline.fit_audio_to_duration", side_effect=_fake_fit),
            patch("backend.app.services.pipeline.merge_segment_audios", side_effect=_fake_merge),
            patch("backend.app.services.pipeline.mux_audio_into_video", side_effect=_fake_mux),
            patch("backend.app.providers.sarvam.httpx.AsyncClient", return_value=mock_client),
        ):
            res = client.post(
                "/api/jobs/job-item3/redub",
                headers=headers,
                json={
                    "targetLang": "hi-IN",
                    "lockedTerms": [],
                    "segments": [{"id": "seg-1", "start": 0.0, "end": 4.0, "sourceText": "Hello", "translatedText": "हेलो"}],
                },
            )
        assert res.status_code == 200
        out = res.json()
        assert len(mux_calls) == 1
        assert out["mediaVersion"] == 2
        assert out["dubbedAudioUrl"].endswith("?v=2")
        assert out["dubbedVideoUrl"].endswith("?v=2")
        assert upload.exists()  # kept until job expires

    def test_item4_voicing_failure_refunds_and_allows_retry(self, isolated_env):
        client = TestClient(main.app)
        headers = _register_headers(client, "item4@example.com")
        uid = client.get("/api/auth/me", headers=headers).json()["user"]["id"]
        db.charge_job_credits(uid, "job-item4", 2)

        seg1 = TranscriptSegment(id="seg-1", start=0.0, end=4.0, sourceText="Hello", translatedText="नमस्ते")
        job = DubJob(
            id="job-item4",
            userId=uid,
            creditsCharged=2,
            duration=4.0,
            title="t",
            filename="t.mp4",
            sourceLang="en-IN",
            targetLang="hi-IN",
            mockMode=False,
            status="awaiting_review",
            segments=[seg1],
            steps=[
                PipelineStepState(key="voice", label="Voice", status="pending"),
                PipelineStepState(key="merge", label="Merge", status="pending"),
                PipelineStepState(key="signs", label="Signs", status="done"),
            ],
            createdAt="2026-12-30T00:00:00+00:00",
        )
        db.save_job(job)

        with patch("backend.app.providers.sarvam.SarvamTTSProvider.synthesize", side_effect=RuntimeError("TTS down")):
            res = client.post(
                "/api/jobs/job-item4/voice",
                headers=headers,
                json={"targetLang": "hi-IN", "lockedTerms": [], "segments": [seg1.model_dump()]},
            )
        assert res.status_code == 200
        after = res.json()
        assert after["status"] == "awaiting_review"  # retryable!
        assert "refunded 2" in (after["notice"] or "").lower()
        assert db.get_credit_balance(uid) == 3  # refunded back to starter 3

    def test_item5_segment_validation_and_redub_limit(self, isolated_env):
        with pytest.raises(SegmentValidationError, match="Too many segments"):
            validate_segments(
                [TranscriptSegment(id=f"s{i}", start=float(i), end=float(i + 0.5), sourceText="a", translatedText="b") for i in range(11)],
                max_duration=60.0,
            )
        with pytest.raises(SegmentValidationError, match="exceeds 200"):
            validate_segments(
                [TranscriptSegment(id="s1", start=0.0, end=2.0, sourceText="x" * 201, translatedText="b")],
                max_duration=60.0,
            )
        with pytest.raises(SegmentValidationError, match="greater than start"):
            validate_segments(
                [TranscriptSegment(id="s1", start=3.0, end=2.0, sourceText="a", translatedText="b")],
                max_duration=60.0,
            )

        client = TestClient(main.app)
        headers = _register_headers(client, "item5@example.com")
        uid = client.get("/api/auth/me", headers=headers).json()["user"]["id"]
        job = DubJob(
            id="job-item5",
            userId=uid,
            duration=10.0,
            redubCount=2,  # == MAX_REDUBS_PER_JOB set in fixture
            title="t",
            filename="t.mp4",
            sourceLang="en-IN",
            targetLang="hi-IN",
            mockMode=False,
            status="ready",
            segments=[TranscriptSegment(id="s1", start=0.0, end=3.0, sourceText="a", translatedText="b")],
            createdAt="2026-12-30T00:00:00+00:00",
        )
        db.save_job(job)
        res = client.post(
            "/api/jobs/job-item5/redub",
            headers=headers,
            json={"targetLang": "hi-IN", "lockedTerms": [], "segments": [j.model_dump() for j in job.segments]},
        )
        assert res.status_code == 429
        assert "re-dub limit" in res.json()["detail"].lower()

    def test_item6_daily_cap_checked_before_starting_using_estimate(self, isolated_env, monkeypatch):
        monkeypatch.setattr(config.settings, "DAILY_API_CAP", 5)
        est = estimate_job_api_calls(60.0)
        assert est > 5

        client = TestClient(main.app)
        headers = _register_headers(client, "item6@example.com")
        with patch("backend.app.main.probe_video_duration", return_value=60.0):
            res = client.post(
                "/api/jobs",
                headers=headers,
                files={"file": ("big.mp4", io.BytesIO(b"video"), "video/mp4")},
                data={"rights_confirmed": "true"},
            )
        assert res.status_code == 429
        assert "daily paid api cap" in res.json()["detail"].lower()

    def test_item7_cache_never_reuses_another_jobs_file_urls(self, isolated_env):
        raw = b"shared-video-bytes"
        file_hash = hashlib.sha256(raw).hexdigest()
        cache_key = build_cache_key(file_hash, "en-IN", "hi-IN", [])
        db.set_cached(
            cache_key,
            {
                "segments": [
                    TranscriptSegment(id="seg-1", start=0.0, end=4.0, sourceText="Hi", translatedText="नमस्ते").model_dump()
                ],
                "dubbedAudioUrl": "/api/jobs/other-user-job/dubbed-audio",
                "dubbedVideoUrl": "/api/jobs/other-user-job/dubbed-video",
            },
        )
        client = TestClient(main.app)
        headers = _register_headers(client, "item7@example.com")
        with patch("backend.app.main.probe_video_duration", return_value=4.0):
            res = client.post(
                "/api/jobs",
                headers=headers,
                files={"file": ("mine.mp4", io.BytesIO(raw), "video/mp4")},
                data={"rights_confirmed": "true"},
            )
        assert res.status_code == 202
        job = client.get(f"/api/jobs/{res.json()['id']}", headers=headers).json()
        assert job["dubbedAudioUrl"] is None
        assert job["dubbedVideoUrl"] is None
        assert job["status"] == "awaiting_review"

    def test_item9_live_mode_requires_auth(self, isolated_env):
        client = TestClient(main.app)
        with patch("backend.app.main.probe_video_duration", return_value=5.0):
            res = client.post(
                "/api/jobs",
                files={"file": ("anon.mp4", io.BytesIO(b"video"), "video/mp4")},
                data={"rights_confirmed": "true"},
            )
        assert res.status_code == 401
