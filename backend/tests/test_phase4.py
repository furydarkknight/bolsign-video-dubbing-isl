import base64
import io
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.app import config, db, main
from backend.app.models import TranscriptSegment
from backend.app.services.tokenizer import (
    STOP_WORDS,
    VOCAB_GLOSSES,
    compute_coverage,
    tokenize_text,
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
    monkeypatch.setattr(config.settings, "DAILY_API_CAP", 25)
    monkeypatch.setattr(config.settings, "MAX_UPLOAD_MB", 5)
    monkeypatch.setattr(config.settings, "MAX_VIDEO_SECONDS", 120)

    main._rate_buckets.clear()
    db.init_db()
    return {"uploads": uploads, "outputs": outputs, "cache": cache}


class TestSharedTokenizerAndNonLatin:
    def test_latin_vocab_plural_stopwords_and_locked_terms(self):
        words = tokenize_text("The arrays would store recursion.", 0.0, 5.0, ["array", "recursion"])
        by_word = {w.word: w for w in words}

        assert by_word["The"].status == "skipped"
        assert by_word["would"].status == "skipped"  # unified frontend+backend stop word
        assert by_word["arrays"].status == "signed"
        assert by_word["arrays"].normalized == "array"
        assert by_word["arrays"].locked is True
        assert by_word["store"].status == "signed"
        assert by_word["recursion."].status == "fingerspelled"
        assert by_word["recursion."].locked is True

    def test_hindi_devanagari_marked_unsupported_not_skipped(self):
        text = "आज हम डेटा संरचना सीखेंगे।"
        words = tokenize_text(text, 0.0, 4.0, [])
        assert len(words) == 5
        assert all(w.status == "unsupported" for w in words)
        assert not any(w.status == "skipped" for w in words)

        seg = TranscriptSegment(
            id="s1", start=0.0, end=4.0, sourceText=text, translatedText=text, words=words
        )
        cov = compute_coverage([seg])
        assert cov.islSupported is False
        assert cov.unsupported == 5
        assert cov.unsupportedPct == 100
        assert cov.skipped == 0
        assert cov.islNotice and "Latin" in cov.islNotice

    def test_mixed_script_handles_both_honestly(self):
        text = "एक array memory में store होता है"
        words = tokenize_text(text, 0.0, 5.0, ["array"])
        statuses = {w.word: w.status for w in words}
        assert statuses["array"] == "signed"
        assert statuses["memory"] == "signed"
        assert statuses["store"] == "signed"
        assert statuses["एक"] == "unsupported"
        assert statuses["में"] == "unsupported"

    def test_lexicon_and_tokenize_endpoints(self, isolated_env):
        client = TestClient(main.app)

        lex = client.get("/api/lexicon")
        assert lex.status_code == 200
        data = lex.json()
        assert set(data["vocab"]) == VOCAB_GLOSSES
        assert set(data["stopWords"]) == STOP_WORDS

        tok = client.post(
            "/api/tokenize",
            json={"text": "नमस्ते दुनिया", "start": 0, "end": 2, "lockedTerms": []},
        )
        assert tok.status_code == 200
        body = tok.json()
        assert all(w["status"] == "unsupported" for w in body["words"])
        assert body["coverage"]["islSupported"] is False


class TestEndToEndMockedSarvam:
    def test_full_api_flow_with_mocked_sarvam_http_responses(self, isolated_env):
        """End-to-end test: upload -> background pipeline (STT + Translate + TTS + Merge)
        -> GET job -> GET dubbed-audio -> Ask QA -> selective re-dub."""
        client = TestClient(main.app)
        stt_hits = 0
        tr_hits = 0
        tts_hits = 0

        async def _mock_post(url, headers=None, files=None, data=None, json=None):
            nonlocal stt_hits, tr_hits, tts_hits
            resp = MagicMock()
            resp.raise_for_status = MagicMock()
            if url.endswith("/speech-to-text"):
                stt_hits += 1
                resp.json.return_value = {
                    "segments": [
                        {
                            "start_time_seconds": 0.0,
                            "end_time_seconds": 4.0,
                            "transcript": "Hello and welcome to array basics.",
                        },
                        {
                            "start_time_seconds": 4.0,
                            "end_time_seconds": 8.0,
                            "transcript": "A pointer holds the memory address.",
                        },
                    ],
                    "language_probability": 0.96,
                }
            elif url.endswith("/translate"):
                tr_hits += 1
                resp.json.return_value = {"translated_text": f"HI: {json['input']}"}
            elif url.endswith("/text-to-speech"):
                tts_hits += 1
                resp.json.return_value = {
                    "audios": [base64.b64encode(f"WAV-{tts_hits}".encode()).decode()]
                }
            else:
                raise AssertionError(f"Unexpected Sarvam URL: {url}")
            return resp

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.post.side_effect = _mock_post

        def _fake_extract(video_path: Path, out_wav: Path):
            out_wav.write_bytes(b"full-wav")
            return out_wav

        def _fake_split(wav_path: Path, chunks_dir: Path, max_chunk_seconds=28.0):
            chunks_dir.mkdir(parents=True, exist_ok=True)
            c = chunks_dir / "chunk_000.wav"
            c.write_bytes(b"chunk-0")
            return [(c, 0.0)]

        def _fake_fit(in_wav: Path, out_wav: Path, target_duration: float):
            out_wav.write_bytes(in_wav.read_bytes())
            return out_wav

        def _fake_merge(seg_wavs, total_duration: float, out_wav: Path):
            combined = b"|".join(p.read_bytes() for p, _ in seg_wavs)
            out_wav.write_bytes(combined)
            return out_wav

        def _fake_mux(video_path: Path, dubbed_wav: Path, out_mp4: Path):
            out_mp4.write_bytes(b"MUXED_MP4")
            return out_mp4

        with (
            patch("backend.app.main.probe_video_duration", return_value=8.0),
            patch("backend.app.services.pipeline.extract_audio_wav", side_effect=_fake_extract),
            patch("backend.app.services.pipeline.split_audio_chunks", side_effect=_fake_split),
            patch("backend.app.services.pipeline.fit_audio_to_duration", side_effect=_fake_fit),
            patch("backend.app.services.pipeline.merge_segment_audios", side_effect=_fake_merge),
            patch("backend.app.services.pipeline.mux_audio_into_video", side_effect=_fake_mux),
            patch("backend.app.providers.sarvam.httpx.AsyncClient", return_value=mock_client),
        ):
            reg = client.post("/api/auth/register", json={"email": "e2e@example.com", "password": "password123"}).json()
            headers = {"Authorization": f"Bearer {reg['token']}"}

            # 1. Upload & queue job
            create_res = client.post(
                "/api/jobs",
                headers=headers,
                files={"file": ("lecture.mp4", io.BytesIO(b"video-data"), "video/mp4")},
                data={
                    "source_lang": "en-IN",
                    "target_lang": "hi-IN",
                    "locked_terms": json.dumps(["array", "pointer"]),
                    "rights_confirmed": "true",
                },
            )
            assert create_res.status_code == 202
            job_id = create_res.json()["id"]

            # 2. Fetch completed job
            job_res = client.get(f"/api/jobs/{job_id}", headers=headers)
            assert job_res.status_code == 200
            job = job_res.json()
            assert job["status"] == "ready"
            assert all(s["status"] == "done" for s in job["steps"])
            assert len(job["segments"]) == 2
            assert job["dubbedAudioUrl"].startswith(f"/api/jobs/{job_id}/dubbed-audio")
            assert "array" in job["segments"][0]["translatedText"]
            assert "__LOCK_" not in job["segments"][0]["translatedText"]

            # Paid calls: 1 STT + 2 translate + 2 TTS = 5
            assert (stt_hits, tr_hits, tts_hits) == (1, 2, 2)
            assert db.get_daily_usage() == 5

            # 3. Download real dubbed WAV (authenticated)
            audio_res = client.get(job["dubbedAudioUrl"], headers=headers)
            assert audio_res.status_code == 200
            assert audio_res.headers["content-type"].startswith("audio/wav")
            assert audio_res.content == b"WAV-1|WAV-2"

            # 4. Ask the Video uses the real transcribed segment
            ask_res = client.post(f"/api/jobs/{job_id}/ask", headers=headers, json={"question": "What does a pointer hold?"})
            assert ask_res.status_code == 200
            ask_data = ask_res.json()
            assert ask_data["found"] is True
            assert ask_data["citations"][0]["segmentId"] == "seg-2"

            # 5. Selective re-dub: edit seg-2 sourceText only -> 1 translate + 1 TTS call
            edited_segs = list(job["segments"])
            edited_segs[1] = {**edited_segs[1], "sourceText": "A pointer stores a memory reference."}
            redub_res = client.post(
                f"/api/jobs/{job_id}/redub",
                headers=headers,
                json={
                    "segments": edited_segs,
                    "targetLang": "hi-IN",
                    "lockedTerms": ["array", "pointer"],
                },
            )
            assert redub_res.status_code == 200
            assert (stt_hits, tr_hits, tts_hits) == (1, 3, 3)
            assert db.get_daily_usage() == 7
            redub_audio = client.get(redub_res.json()["dubbedAudioUrl"], headers=headers)
            assert redub_audio.content == b"WAV-1|WAV-3"
