import io
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app import config, db, main
from backend.app.models import DubJob
from backend.app.services.cleanup import cleanup_expired
from backend.app.services.media import MediaError, probe_video_duration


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
    monkeypatch.setattr(config.settings, "MAX_UPLOAD_MB", 1)
    monkeypatch.setattr(config.settings, "MAX_VIDEO_SECONDS", 120)
    monkeypatch.setattr(config.settings, "JOB_RETENTION_MINUTES", 45)
    monkeypatch.setattr(config.settings, "TRUSTED_PROXY_HOPS", 0)
    monkeypatch.setattr(config.settings, "RATE_LIMIT_PER_MIN", 30)

    main._rate_buckets.clear()
    db.init_db()
    return {
        "data_dir": data_dir,
        "uploads": uploads,
        "outputs": outputs,
        "cache": cache,
        "db_path": db_path,
    }


@pytest.fixture()
def spa_app(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html><body>SPA INDEX</body></html>", encoding="utf-8")
    (dist / "robots.txt").write_text("User-agent: *", encoding="utf-8")
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP SECRET", encoding="utf-8")

    test_app = FastAPI()
    main.register_spa_routes(test_app, dist)
    return test_app, dist, secret


class TestPathTraversal:
    def test_safe_spa_path_rejects_traversal(self, spa_app):
        _, dist, _ = spa_app
        assert main._safe_spa_path(dist, "../secret.txt") is None
        assert main._safe_spa_path(dist, "%2e%2e/secret.txt") is None
        assert main._safe_spa_path(dist, "%2e%2e%2fsecret.txt") is None
        assert main._safe_spa_path(dist, "%252e%252e%252fsecret.txt") is None
        assert main._safe_spa_path(dist, "//etc/passwd") is None
        assert main._safe_spa_path(dist, "/etc/passwd") is None
        assert main._safe_spa_path(dist, "..\\secret.txt") is None
        assert main._safe_spa_path(dist, "foo/../../secret.txt") is None
        assert main._safe_spa_path(dist, "index.html\x00.png") is None

    def test_serve_spa_blocks_dotdot_encoded_and_abs(self, spa_app):
        test_app, _, _ = spa_app
        client = TestClient(test_app)

        # Call the registered serve_spa endpoint directly with unnormalized inputs
        # (httpx normalizes raw "/../" before sending, unlike raw curl/sockets)
        class _DummyReq:
            def __init__(self, raw_path: str):
                self.scope = {"raw_path": raw_path.encode("latin-1")}

        serve_spa_fn = next(
            r.endpoint for r in test_app.routes if getattr(r, "name", None) == "serve_spa"
        )
        for bad_raw in (
            "../secret.txt",
            "%2e%2e/secret.txt",
            "%2e%2e%2fsecret.txt",
            "%252e%252e%252fsecret.txt",
            "//etc/passwd",
            "/etc/passwd",
        ):
            res = serve_spa_fn(bad_raw, _DummyReq("/" + bad_raw))
            assert res.status_code == 404, f"Expected 404 for raw {bad_raw}, got {res.status_code}"

        # Encoded traversal & double-slash sent over HTTP via TestClient
        for bad_http in (
            "/%2e%2e/secret.txt",
            "/%2e%2e%2fsecret.txt",
            "/%252e%252e%252fsecret.txt",
            "/%2fetc/passwd",
        ):
            res = client.get(bad_http)
            assert "TOP SECRET" not in res.text
            assert res.status_code == 404, f"Expected 404 for {bad_http}, got {res.status_code}: {res.text}"

        # Raw "//etc/passwd" sent directly as ASGI scope (httpx collapses "//" on client side)
        assert serve_spa_fn("etc/passwd", _DummyReq("//etc/passwd")).status_code == 404
        assert serve_spa_fn("/etc/passwd", _DummyReq("//etc/passwd")).status_code == 404

        # Even if client normalizes "/../secret.txt" -> "/secret.txt", it must never leak the secret
        res_norm = client.get("/../secret.txt")
        assert "TOP SECRET" not in res_norm.text

    def test_serve_spa_allows_valid_file_and_spa_route(self, spa_app):
        test_app, _, _ = spa_app
        client = TestClient(test_app)

        r_file = client.get("/robots.txt")
        assert r_file.status_code == 200
        assert "User-agent:" in r_file.text

        r_route = client.get("/workspace")
        assert r_route.status_code == 200
        assert "SPA INDEX" in r_route.text

        r_api = client.get("/api/does-not-exist")
        assert r_api.status_code == 404


class TestStreamingUploadLimit:
    def test_rejects_oversized_upload_and_removes_partial_file(self, isolated_env):
        client = TestClient(main.app)
        oversized = b"x" * (1024 * 1024 + 10)  # > 1 MB limit set in fixture

        with patch("backend.app.main.probe_video_duration", return_value=10.0):
            res = client.post(
                "/api/jobs",
                files={"file": ("big.mp4", io.BytesIO(oversized), "video/mp4")},
                data={"rights_confirmed": "true"},
            )

        assert res.status_code == 413
        assert list(isolated_env["uploads"].iterdir()) == []

    def test_rejects_empty_upload(self, isolated_env):
        client = TestClient(main.app)
        res = client.post(
            "/api/jobs",
            files={"file": ("empty.mp4", io.BytesIO(b""), "video/mp4")},
            data={"rights_confirmed": "true"},
        )
        assert res.status_code == 400
        assert list(isolated_env["uploads"].iterdir()) == []


class TestVideoDurationLimit:
    def test_rejects_video_over_120_seconds(self, isolated_env):
        client = TestClient(main.app)
        with patch("backend.app.main.probe_video_duration", return_value=121.5):
            res = client.post(
                "/api/jobs",
                files={"file": ("long.mp4", io.BytesIO(b"fake-video"), "video/mp4")},
                data={"rights_confirmed": "true"},
            )
        assert res.status_code == 400
        assert "120-second" in res.json()["detail"]
        assert list(isolated_env["uploads"].iterdir()) == []

    def test_accepts_video_at_120_seconds(self, isolated_env):
        client = TestClient(main.app)
        with patch("backend.app.main.probe_video_duration", return_value=120.0):
            res = client.post(
                "/api/jobs",
                files={"file": ("ok.mp4", io.BytesIO(b"fake-video"), "video/mp4")},
                data={"rights_confirmed": "true"},
            )
        assert res.status_code == 200
        assert res.json()["duration"] == 120.0

    def test_rejects_invalid_video_metadata(self, isolated_env):
        client = TestClient(main.app)
        with patch("backend.app.main.probe_video_duration", side_effect=MediaError("Could not read video metadata: invalid")):
            res = client.post(
                "/api/jobs",
                files={"file": ("bad.mp4", io.BytesIO(b"not-a-video"), "video/mp4")},
                data={"rights_confirmed": "true"},
            )
        assert res.status_code == 400
        assert list(isolated_env["uploads"].iterdir()) == []

    def test_probe_requires_ffprobe_in_live_mode(self, tmp_path):
        dummy = tmp_path / "a.mp4"
        dummy.write_bytes(b"data")
        with patch("backend.app.services.media.shutil.which", return_value=None):
            assert probe_video_duration(dummy, required=False) is None
            with pytest.raises(MediaError, match="ffprobe is not available"):
                probe_video_duration(dummy, required=True)


class TestRateLimitingProxy:
    def test_ignores_spoofed_xff_when_no_trusted_proxy(self, isolated_env, monkeypatch):
        monkeypatch.setattr(config.settings, "TRUSTED_PROXY_HOPS", 0)
        monkeypatch.setattr(config.settings, "RATE_LIMIT_PER_MIN", 2)
        client = TestClient(main.app)

        for i in range(2):
            res = client.post(
                "/api/jobs",
                headers={"X-Forwarded-For": f"10.0.0.{i}"},
                files={"file": ("x.txt", io.BytesIO(b"a"), "text/plain")},
                data={"rights_confirmed": "true"},
            )
            assert res.status_code == 400  # fails ext validation after rate limit check

        # Third request with a spoofed different X-Forwarded-For must still hit 429
        res3 = client.post(
            "/api/jobs",
            headers={"X-Forwarded-For": "10.0.0.99"},
            files={"file": ("x.txt", io.BytesIO(b"a"), "text/plain")},
            data={"rights_confirmed": "true"},
        )
        assert res3.status_code == 429

    def test_uses_rightmost_entry_behind_trusted_proxy(self, isolated_env, monkeypatch):
        monkeypatch.setattr(config.settings, "TRUSTED_PROXY_HOPS", 1)
        monkeypatch.setattr(config.settings, "RATE_LIMIT_PER_MIN", 2)
        client = TestClient(main.app)

        # Client tries to spoof different left-side IPs while real proxy IP stays 203.0.113.5
        for i in range(2):
            res = client.post(
                "/api/jobs",
                headers={"X-Forwarded-For": f"1.2.3.{i}, 203.0.113.5"},
                files={"file": ("x.txt", io.BytesIO(b"a"), "text/plain")},
                data={"rights_confirmed": "true"},
            )
            assert res.status_code == 400

        res_blocked = client.post(
            "/api/jobs",
            headers={"X-Forwarded-For": "9.9.9.9, 203.0.113.5"},
            files={"file": ("x.txt", io.BytesIO(b"a"), "text/plain")},
            data={"rights_confirmed": "true"},
        )
        assert res_blocked.status_code == 429

        # A different real client IP appended by the proxy still has its own quota
        res_other = client.post(
            "/api/jobs",
            headers={"X-Forwarded-For": "1.2.3.4, 198.51.100.7"},
            files={"file": ("x.txt", io.BytesIO(b"a"), "text/plain")},
            data={"rights_confirmed": "true"},
        )
        assert res_other.status_code == 400


class TestExpirationCleanup:
    def test_deletes_expired_files_jobs_and_cache_rows(self, isolated_env):
        old_ts = (datetime.now(timezone.utc) - timedelta(minutes=60)).isoformat()
        fresh_ts = datetime.now(timezone.utc).isoformat()

        # Expired and fresh DB jobs
        old_job = DubJob(id="old-job", title="Old", filename="old.mp4", createdAt=old_ts)
        fresh_job = DubJob(id="fresh-job", title="Fresh", filename="fresh.mp4", createdAt=fresh_ts)
        db.save_job(old_job)
        db.save_job(fresh_job)

        # Expired and fresh cache rows
        with db.get_conn() as conn:
            conn.execute(
                "INSERT INTO cache (cache_key, payload, created_at) VALUES (?, ?, ?)",
                ("old-key", "{}", old_ts),
            )
            conn.execute(
                "INSERT INTO cache (cache_key, payload, created_at) VALUES (?, ?, ?)",
                ("fresh-key", "{}", fresh_ts),
            )
            conn.commit()

        # Expired and fresh files
        old_file = isolated_env["uploads"] / "old.mp4"
        fresh_file = isolated_env["outputs"] / "fresh.wav"
        old_cache_file = isolated_env["cache"] / "old.bin"
        old_file.write_bytes(b"old")
        fresh_file.write_bytes(b"fresh")
        old_cache_file.write_bytes(b"old-cache")
        past_mtime = time.time() - (60 * 60)
        os.utime(old_file, (past_mtime, past_mtime))
        os.utime(old_cache_file, (past_mtime, past_mtime))

        stats = cleanup_expired()
        assert stats == {"files": 2, "jobs": 1, "cache": 1}

        assert db.load_job("old-job") is None
        assert db.load_job("fresh-job") is not None
        assert db.get_cached("old-key") is None
        assert db.get_cached("fresh-key") is not None
        assert not old_file.exists()
        assert not old_cache_file.exists()
        assert fresh_file.exists()
