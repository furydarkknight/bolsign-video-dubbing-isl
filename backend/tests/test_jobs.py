import hashlib
import io
import json
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.app import config, db, main
from backend.app.models import TranscriptSegment
from backend.app.services.pipeline import build_cache_key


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
    monkeypatch.setattr(config.settings, "MOCK_MODE", True)
    monkeypatch.setattr(config.settings, "SARVAM_API_KEY", "")
    monkeypatch.setattr(config.settings, "MAX_UPLOAD_MB", 5)
    monkeypatch.setattr(config.settings, "MAX_VIDEO_SECONDS", 120)
    monkeypatch.setattr(config.settings, "DAILY_API_CAP", 2)
    monkeypatch.setattr(config.settings, "RATE_LIMIT_PER_MIN", 30)

    main._rate_buckets.clear()
    db.init_db()
    return {"uploads": uploads, "outputs": outputs, "cache": cache}


class TestBackgroundJobs:
    def test_mock_mode_skips_steps_and_never_attaches_sample_transcript(self, isolated_env):
        client = TestClient(main.app)
        with patch("backend.app.main.probe_video_duration", return_value=14.2):
            res = client.post(
                "/api/jobs",
                files={"file": ("my-clip.mp4", io.BytesIO(b"video-bytes"), "video/mp4")},
                data={"rights_confirmed": "true", "source_lang": "en-IN", "target_lang": "hi-IN"},
            )
        assert res.status_code == 202
        created = res.json()
        assert created["status"] == "processing"
        assert all(step["status"] == "pending" for step in created["steps"])

        # TestClient runs FastAPI BackgroundTasks before returning, so GET reflects completion
        fetched = client.get(f"/api/jobs/{created['id']}")
        assert fetched.status_code == 200
        job = fetched.json()
        assert job["status"] == "ready"
        assert job["segments"] == []
        assert all(step["status"] == "skipped" for step in job["steps"])
        assert "no sample transcript" in (job["notice"] or "").lower()
        assert list(isolated_env["uploads"].iterdir()) == []

    def test_cache_hit_restores_segments_honestly(self, isolated_env):
        raw = b"cached-video-bytes"
        file_hash = hashlib.sha256(raw).hexdigest()
        cache_key = build_cache_key(file_hash, "en-IN", "hi-IN", [])
        seg = TranscriptSegment(
            id="seg-1",
            start=0.0,
            end=4.0,
            sourceText="Hello array",
            translatedText="नमस्ते array",
            words=[],
        )
        db.set_cached(cache_key, {"segments": [seg.model_dump()]})

        client = TestClient(main.app)
        with patch("backend.app.main.probe_video_duration", return_value=4.0):
            res = client.post(
                "/api/jobs",
                files={"file": ("cached.mp4", io.BytesIO(raw), "video/mp4")},
                data={"rights_confirmed": "true", "source_lang": "en-IN", "target_lang": "hi-IN"},
            )
        assert res.status_code == 202
        job = client.get(f"/api/jobs/{res.json()['id']}").json()
        assert job["status"] == "ready"
        assert len(job["segments"]) == 1
        assert job["segments"][0]["sourceText"] == "Hello array"
        assert "cache" in (job["notice"] or "").lower()

    def test_live_mode_respects_daily_cap(self, isolated_env, monkeypatch):
        monkeypatch.setattr(config.settings, "MOCK_MODE", False)
        monkeypatch.setattr(config.settings, "SARVAM_API_KEY", "test-key")
        db.increment_daily_usage()
        db.increment_daily_usage()

        client = TestClient(main.app)
        reg = client.post("/api/auth/register", json={"email": "cap@example.com", "password": "password123"}).json()
        with patch("backend.app.main.probe_video_duration", return_value=8.0):
            res = client.post(
                "/api/jobs",
                headers={"Authorization": f"Bearer {reg['token']}"},
                files={"file": ("live.mp4", io.BytesIO(b"live-bytes"), "video/mp4")},
                data={"rights_confirmed": "true"},
            )
        assert res.status_code == 429
        assert "daily paid api cap" in res.json()["detail"].lower()

    def test_redub_persists_edits_and_recomputes_coverage(self, isolated_env):
        client = TestClient(main.app)
        with patch("backend.app.main.probe_video_duration", return_value=5.0):
            res = client.post(
                "/api/jobs",
                files={"file": ("edit.mp4", io.BytesIO(b"edit-bytes"), "video/mp4")},
                data={"rights_confirmed": "true"},
            )
        job_id = res.json()["id"]

        redub_payload = {
            "targetLang": "ta-IN",
            "lockedTerms": ["array"],
            "segments": [
                {
                    "id": "seg-1",
                    "start": 0.0,
                    "end": 5.0,
                    "sourceText": "The array stores numbers",
                    "translatedText": "array எண்களை சேமிக்கிறது",
                    "words": [],
                }
            ],
        }
        r = client.post(
            f"/api/jobs/{job_id}/redub",
            data=json.dumps(redub_payload),
            headers={"Content-Type": "application/json"},
        )
        assert r.status_code == 200
        updated = r.json()
        assert updated["targetLang"] == "ta-IN"
        assert updated["lockedTerms"] == ["array"]
        assert updated["coverage"]["total"] == 4
        assert any(w["normalized"] == "array" and w["locked"] for w in updated["segments"][0]["words"])

    def test_get_missing_job_returns_404(self, isolated_env):
        client = TestClient(main.app)
        assert client.get("/api/jobs/nonexistent").status_code == 404
