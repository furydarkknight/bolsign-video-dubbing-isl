import base64
import io
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.app import config, db, main
from backend.app.config import SUPPORTED_LANGUAGES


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
    monkeypatch.setattr(config.settings, "DAILY_API_CAP", 100)
    monkeypatch.setattr(config.settings, "MAX_UPLOAD_MB", 5)
    monkeypatch.setattr(config.settings, "MAX_VIDEO_SECONDS", 120)
    monkeypatch.setattr(config.settings, "STT_CHUNK_SECONDS", 28.0)

    main._rate_buckets.clear()
    db.init_db()
    return {"uploads": uploads, "outputs": outputs, "cache": cache}


class TestAll11Languages:
    def test_supported_languages_count_is_11(self):
        assert len(SUPPORTED_LANGUAGES) == 11
        assert set(SUPPORTED_LANGUAGES) == {
            "en-IN", "hi-IN", "bn-IN", "ta-IN", "te-IN",
            "mr-IN", "gu-IN", "kn-IN", "ml-IN", "pa-IN", "od-IN",
        }

    @pytest.mark.parametrize("target_lang", SUPPORTED_LANGUAGES)
    def test_each_supported_language_passes_pipeline(self, isolated_env, target_lang):
        client = TestClient(main.app)

        async def _mock_post(url, headers=None, files=None, data=None, json=None):
            resp = MagicMock()
            resp.raise_for_status = MagicMock()
            if url.endswith("/speech-to-text"):
                resp.json.return_value = {
                    "segments": [
                        {"start_time_seconds": 0.0, "end_time_seconds": 3.0, "transcript": "Hello array"}
                    ]
                }
            elif url.endswith("/translate"):
                resp.json.return_value = {"translated_text": f"[{json['target_language_code']}] {json['input']}"}
            elif url.endswith("/text-to-speech"):
                resp.json.return_value = {"audios": [base64.b64encode(b"WAV").decode()]}
            return resp

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.post.side_effect = _mock_post

        def _fake_extract(v, out):
            out.write_bytes(b"wav")
            return out

        def _fake_split(w, d, max_chunk_seconds=28.0):
            d.mkdir(parents=True, exist_ok=True)
            c = d / "chunk_000.wav"
            c.write_bytes(b"c")
            return [(c, 0.0)]

        def _fake_fit(i, o, dur):
            o.write_bytes(i.read_bytes())
            return o

        def _fake_merge(sw, total, out):
            out.write_bytes(b"MERGED")
            return out

        def _fake_mux(v, a, out):
            out.write_bytes(b"MUXED_MP4")
            return out

        with (
            patch("backend.app.main.probe_video_duration", return_value=3.0),
            patch("backend.app.services.pipeline.extract_audio_wav", side_effect=_fake_extract),
            patch("backend.app.services.pipeline.split_audio_chunks", side_effect=_fake_split),
            patch("backend.app.services.pipeline.fit_audio_to_duration", side_effect=_fake_fit),
            patch("backend.app.services.pipeline.merge_segment_audios", side_effect=_fake_merge),
            patch("backend.app.services.pipeline.mux_audio_into_video", side_effect=_fake_mux),
            patch("backend.app.providers.sarvam.httpx.AsyncClient", return_value=mock_client),
        ):
            reg = client.post("/api/auth/register", json={"email": f"{target_lang}@example.com", "password": "password123"}).json()
            headers = {"Authorization": f"Bearer {reg['token']}"}
            res = client.post(
                "/api/jobs",
                headers=headers,
                files={"file": ("clip.mp4", io.BytesIO(f"v-{target_lang}".encode()), "video/mp4")},
                data={
                    "source_lang": "en-IN",
                    "target_lang": target_lang,
                    "rights_confirmed": "true",
                },
            )
            assert res.status_code == 202
            job = client.get(f"/api/jobs/{res.json()['id']}", headers=headers).json()
            assert job["status"] == "ready"
            assert job["targetLang"] == target_lang
            assert job["dubbedVideoUrl"].startswith(f"/api/jobs/{job['id']}/dubbed-video")

    def test_rejects_unsupported_language_code(self, isolated_env):
        client = TestClient(main.app)
        reg = client.post("/api/auth/register", json={"email": "badlang@example.com", "password": "password123"}).json()
        res = client.post(
            "/api/jobs",
            headers={"Authorization": f"Bearer {reg['token']}"},
            files={"file": ("clip.mp4", io.BytesIO(b"video"), "video/mp4")},
            data={"source_lang": "en-IN", "target_lang": "xx-YY", "rights_confirmed": "true"},
        )
        assert res.status_code == 400
        assert "Unsupported language" in res.json()["detail"]


class TestReviewBeforeVoiceAndDubbedVideo:
    def test_review_before_voice_pauses_then_voices_and_muxes_mp4(self, isolated_env):
        client = TestClient(main.app)
        tts_inputs = []

        async def _mock_post(url, headers=None, files=None, data=None, json=None):
            resp = MagicMock()
            resp.raise_for_status = MagicMock()
            if url.endswith("/speech-to-text"):
                resp.json.return_value = {
                    "segments": [
                        {"start_time_seconds": 0.0, "end_time_seconds": 4.0, "transcript": "Hello array"}
                    ]
                }
            elif url.endswith("/translate"):
                resp.json.return_value = {"translated_text": "नमस्ते array"}
            elif url.endswith("/text-to-speech"):
                tts_inputs.append(json["text"])
                resp.json.return_value = {"audios": [base64.b64encode(b"WAVDATA").decode()]}
            return resp

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.post.side_effect = _mock_post

        def _fake_extract(v, out):
            out.write_bytes(b"wav")
            return out

        def _fake_split(w, d, max_chunk_seconds=28.0):
            d.mkdir(parents=True, exist_ok=True)
            c = d / "chunk_000.wav"
            c.write_bytes(b"c")
            return [(c, 0.0)]

        def _fake_fit(i, o, dur):
            o.write_bytes(i.read_bytes())
            return o

        def _fake_merge(sw, total, out):
            out.write_bytes(b"MERGED_WAV")
            return out

        def _fake_mux(v, a, out):
            out.write_bytes(b"MUXED_MP4_BYTES")
            return out

        with (
            patch("backend.app.main.probe_video_duration", return_value=4.0),
            patch("backend.app.services.pipeline.extract_audio_wav", side_effect=_fake_extract),
            patch("backend.app.services.pipeline.split_audio_chunks", side_effect=_fake_split),
            patch("backend.app.services.pipeline.fit_audio_to_duration", side_effect=_fake_fit),
            patch("backend.app.services.pipeline.merge_segment_audios", side_effect=_fake_merge),
            patch("backend.app.services.pipeline.mux_audio_into_video", side_effect=_fake_mux),
            patch("backend.app.providers.sarvam.httpx.AsyncClient", return_value=mock_client),
        ):
            reg = client.post("/api/auth/register", json={"email": "rev@example.com", "password": "password123"}).json()
            headers = {"Authorization": f"Bearer {reg['token']}"}
            res = client.post(
                "/api/jobs",
                headers=headers,
                files={"file": ("review.mp4", io.BytesIO(b"video-data"), "video/mp4")},
                data={
                    "source_lang": "en-IN",
                    "target_lang": "hi-IN",
                    "rights_confirmed": "true",
                    "review_before_voice": "true",
                },
            )
            assert res.status_code == 202
            job_id = res.json()["id"]

            # Stage 1: paused at awaiting_review; TTS NOT called yet!
            paused = client.get(f"/api/jobs/{job_id}", headers=headers).json()
            assert paused["status"] == "awaiting_review"
            assert tts_inputs == []
            step_map = {s["key"]: s["status"] for s in paused["steps"]}
            assert step_map["extract"] == "done"
            assert step_map["transcribe"] == "done"
            assert step_map["translate"] == "done"
            assert step_map["voice"] == "pending"
            assert step_map["merge"] == "pending"

            # Stage 2: user edits translation, then clicks Generate Voice & Video
            edited = list(paused["segments"])
            edited[0] = {**edited[0], "translatedText": "संपादित array पाठ"}
            voice_res = client.post(
                f"/api/jobs/{job_id}/voice",
                headers=headers,
                json={"segments": edited, "targetLang": "hi-IN", "lockedTerms": ["array"]},
            )
            assert voice_res.status_code == 200
            done = voice_res.json()
            assert done["status"] == "ready"
            assert tts_inputs == ["संपादित array पाठ"]
            assert done["dubbedVideoUrl"].startswith(f"/api/jobs/{job_id}/dubbed-video")
            assert all(s["status"] == "done" for s in done["steps"])

            # Verify MP4 download endpoint (authenticated)
            mp4 = client.get(done["dubbedVideoUrl"], headers=headers)
            assert mp4.status_code == 200
            assert mp4.headers["content-type"].startswith("video/mp4")
            assert mp4.content == b"MUXED_MP4_BYTES"

            # Source upload kept until job expiration so re-dub can rebuild MP4
            assert len(list(isolated_env["uploads"].iterdir())) == 1

    def test_dubbed_video_endpoint_validates_id_and_404(self, isolated_env):
        client = TestClient(main.app)
        assert client.get("/api/jobs/missing-id/dubbed-video").status_code == 404
        assert client.get("/api/jobs/bad$id/dubbed-video").status_code == 400
