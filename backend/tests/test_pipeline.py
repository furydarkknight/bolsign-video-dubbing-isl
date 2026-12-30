import asyncio
import base64
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.app import config, db, main
from backend.app.models import DubJob, PipelineStepState, TranscriptSegment
from backend.app.providers.base import STTProvider, TranslateProvider, TTSProvider
from backend.app.providers.sarvam import (
    SarvamSTTProvider,
    SarvamTranslateProvider,
    SarvamTTSProvider,
)
from backend.app.services.pipeline import (
    DailyCapExceeded,
    build_cache_key,
    consume_paid_api_call,
    run_dubbing_pipeline,
    run_redub_pipeline,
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

    main._rate_buckets.clear()
    db.init_db()
    return {"uploads": uploads, "outputs": outputs, "cache": cache}


class _FakeSTT(STTProvider):
    def __init__(self, hook):
        self.hook = hook
        self.calls = 0

    async def transcribe(self, audio_path: Path, source_lang: str):
        self.hook()
        self.calls += 1
        return [
            {"start": 0.0, "end": 4.0, "text": f"Hello array chunk {self.calls}", "confidence": 0.94}
        ]


class _FakeTranslate(TranslateProvider):
    def __init__(self, hook):
        self.hook = hook
        self.calls = []

    async def translate(self, text: str, source_lang: str, target_lang: str, locked_terms):
        self.hook()
        self.calls.append((text, target_lang, list(locked_terms)))
        return f"[{target_lang}] {text}"


class _FakeTTS(TTSProvider):
    def __init__(self, hook):
        self.hook = hook
        self.calls = []

    async def synthesize(self, text: str, target_lang: str, out_path: Path) -> Path:
        self.hook()
        self.calls.append((text, target_lang))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"RIFFfakewav")
        return out_path


class TestCacheAndQuota:
    def test_cache_key_includes_locked_terms(self):
        k1 = build_cache_key("abc", "en-IN", "hi-IN", ["Array", "pointer"])
        k2 = build_cache_key("abc", "en-IN", "hi-IN", ["POINTER", "array"])
        k3 = build_cache_key("abc", "en-IN", "hi-IN", ["array", "loop"])
        k4 = build_cache_key("abc", "en-IN", "hi-IN", [])
        assert k1 == k2
        assert k1 != k3
        assert k1 != k4

    def test_daily_cap_counts_each_call_and_blocks_excess(self, isolated_env, monkeypatch):
        monkeypatch.setattr(config.settings, "DAILY_API_CAP", 3)
        consume_paid_api_call()
        consume_paid_api_call()
        consume_paid_api_call()
        assert db.get_daily_usage() == 3
        with pytest.raises(DailyCapExceeded):
            consume_paid_api_call()


class TestSarvamProviders:
    def test_stt_parses_saaras_v4_segments(self, isolated_env, tmp_path):
        wav = tmp_path / "chunk.wav"
        wav.write_bytes(b"wav")
        hits = []
        provider = SarvamSTTProvider(on_api_call=lambda: hits.append(1))

        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {
            "segments": [
                {"start_time_seconds": 0.5, "end_time_seconds": 3.2, "transcript": "Hello world"}
            ],
            "language_probability": 0.98,
        }
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.post.return_value = mock_resp

        with patch("backend.app.providers.sarvam.httpx.AsyncClient", return_value=mock_client):
            segs = asyncio.run(provider.transcribe(wav, "en-IN"))

        assert len(hits) == 1
        assert segs == [{"start": 0.5, "end": 3.2, "text": "Hello world", "confidence": 0.98}]
        sent_data = mock_client.post.call_args.kwargs["data"]
        assert sent_data["model"] == "saaras:v4"
        assert sent_data["timestamp_granularity"] == "word"
        assert sent_data["language_code"] == "en-IN"

    def test_stt_groups_word_timestamps_into_short_sentence_segments(self, isolated_env, tmp_path):
        wav = tmp_path / "chunk.wav"
        wav.write_bytes(b"wav")
        hits = []
        provider = SarvamSTTProvider(on_api_call=lambda: hits.append(1))

        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {
            "words": [
                {"word": "Hello", "start": 0.0, "end": 0.4},
                {"word": "world.", "start": 0.45, "end": 0.9},
                {"word": "Arrays", "start": 1.1, "end": 1.5},
                {"word": "store", "start": 1.6, "end": 1.9},
                # Large pause gap >= 0.7s forces a segment break even without punctuation
                {"word": "data", "start": 2.9, "end": 3.3},
                {"word": "fast", "start": 3.4, "end": 3.8},
            ],
            "language_probability": 0.97,
        }
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.post.return_value = mock_resp

        with patch("backend.app.providers.sarvam.httpx.AsyncClient", return_value=mock_client):
            segs = asyncio.run(provider.transcribe(wav, "en-IN"))

        assert len(segs) == 3
        assert segs[0]["text"] == "Hello world."
        assert (segs[0]["start"], segs[0]["end"]) == (0.0, 0.9)
        assert segs[1]["text"] == "Arrays store"
        assert (segs[1]["start"], segs[1]["end"]) == (1.1, 1.9)
        assert segs[2]["text"] == "data fast"
        assert (segs[2]["start"], segs[2]["end"]) == (2.9, 3.8)

    def test_silence_detection_parsing_and_splitting(self):
        from backend.app.services.media import (
            choose_silence_split_points,
            parse_silencedetect_output,
        )

        stderr = (
            "[silencedetect @ 0x1] silence_start: 12.0\n"
            "[silencedetect @ 0x1] silence_end: 13.0 | silence_duration: 1.0\n"
            "[silencedetect @ 0x1] silence_start: 24.0\n"
            "[silencedetect @ 0x1] silence_end: 25.0 | silence_duration: 1.0\n"
            "[silencedetect @ 0x1] silence_start: 48.0\n"
            "[silencedetect @ 0x1] silence_end: 49.0 | silence_duration: 1.0\n"
        )
        silences = parse_silencedetect_output(stderr, total_duration=55.0)
        assert silences == [(12.0, 13.0), (24.0, 25.0), (48.0, 49.0)]

        # Should split at 24.5 (midpoint of 24-25s) and 48.5 (midpoint of 48-49s), never mid-speech!
        windows = choose_silence_split_points(55.0, silences, max_chunk_seconds=28.0)
        assert windows == [(0.0, 24.5), (24.5, 48.5), (48.5, 55.0)]
        assert all((en - st) <= 28.0 for st, en in windows)

    def test_translate_protects_locked_terms_and_chunks_long_text(self, isolated_env):
        hits = []
        provider = SarvamTranslateProvider(on_api_call=lambda: hits.append(1))

        async def _fake_post(url, headers=None, json=None):
            r = MagicMock()
            r.raise_for_status = MagicMock()
            r.json.return_value = {"translated_text": f"TR({json['input']})"}
            return r

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.post.side_effect = _fake_post

        long_text = ("An array stores values. " * 60).strip()
        with patch("backend.app.providers.sarvam.httpx.AsyncClient", return_value=mock_client):
            out = asyncio.run(provider.translate(long_text, "en-IN", "hi-IN", ["array"]))

        assert len(hits) >= 2  # split into multiple <= 1000-char requests
        assert "array" in out
        assert "__LOCK_" not in out

    def test_tts_decodes_base64_audio(self, isolated_env, tmp_path):
        hits = []
        provider = SarvamTTSProvider(on_api_call=lambda: hits.append(1))
        out_wav = tmp_path / "out.wav"

        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {"audios": [base64.b64encode(b"WAVDATA").decode()]}
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.post.return_value = mock_resp

        with patch("backend.app.providers.sarvam.httpx.AsyncClient", return_value=mock_client):
            result = asyncio.run(provider.synthesize("नमस्ते", "hi-IN", out_wav))

        assert len(hits) == 1
        assert result == out_wav
        assert out_wav.read_bytes() == b"WAVDATA"
        sent_json = mock_client.post.call_args.kwargs["json"]
        assert sent_json["model"] == "bulbul:v4-flash"
        assert sent_json["language_code"] == "hi-IN"


class TestFullPipelineAndRedub:
    def test_pipeline_end_to_end_with_mocked_ffmpeg_and_sarvam(self, isolated_env):
        upload_path = isolated_env["uploads"] / "job1.mp4"
        upload_path.write_bytes(b"video-bytes")

        job = DubJob(
            id="job1",
            title="Test",
            filename="job1.mp4",
            duration=40.0,
            sourceLang="en-IN",
            targetLang="hi-IN",
            mockMode=False,
            status="processing",
            steps=[
                PipelineStepState(key="extract", label="Extract audio"),
                PipelineStepState(key="transcribe", label="Transcribe"),
                PipelineStepState(key="translate", label="Translate"),
                PipelineStepState(key="voice", label="Generate voice"),
                PipelineStepState(key="merge", label="Merge"),
                PipelineStepState(key="signs", label="Prepare signs"),
            ],
            lockedTerms=["array"],
            createdAt="2026-12-30T00:00:00+00:00",
        )
        cache_key = build_cache_key("hash1", "en-IN", "hi-IN", ["array"])

        def _fake_extract(video_path: Path, out_wav: Path):
            out_wav.write_bytes(b"wav")
            return out_wav

        def _fake_split(wav_path: Path, chunks_dir: Path, max_chunk_seconds=28.0):
            chunks_dir.mkdir(parents=True, exist_ok=True)
            c1 = chunks_dir / "chunk_000.wav"
            c2 = chunks_dir / "chunk_001.wav"
            c1.write_bytes(b"c1")
            c2.write_bytes(b"c2")
            return [(c1, 0.0), (c2, 28.0)]

        def _fake_fit(in_wav: Path, out_wav: Path, target_duration: float):
            out_wav.write_bytes(in_wav.read_bytes())
            return out_wav

        def _fake_merge(seg_wavs, total_duration: float, out_wav: Path):
            out_wav.write_bytes(b"MERGED_WAV")
            return out_wav

        def _fake_mux(video_path: Path, dubbed_wav: Path, out_mp4: Path):
            out_mp4.write_bytes(b"MUXED_MP4")
            return out_mp4

        stt = _FakeSTT(consume_paid_api_call)
        tr = _FakeTranslate(consume_paid_api_call)
        tts = _FakeTTS(consume_paid_api_call)

        with (
            patch("backend.app.services.pipeline.extract_audio_wav", side_effect=_fake_extract),
            patch("backend.app.services.pipeline.split_audio_chunks", side_effect=_fake_split),
            patch("backend.app.services.pipeline.fit_audio_to_duration", side_effect=_fake_fit),
            patch("backend.app.services.pipeline.merge_segment_audios", side_effect=_fake_merge),
            patch("backend.app.services.pipeline.mux_audio_into_video", side_effect=_fake_mux),
        ):
            done_job = asyncio.run(
                run_dubbing_pipeline(
                    job=job,
                    upload_path=upload_path,
                    file_hash="hash1",
                    cache_key=cache_key,
                    tokenize_fn=main._tokenize,
                    coverage_fn=main._compute_coverage,
                    save_fn=db.save_job,
                    stt=stt,
                    translator=tr,
                    tts=tts,
                )
            )

        assert done_job.status == "ready"
        assert all(s.status == "done" for s in done_job.steps)
        assert len(done_job.segments) == 2
        assert done_job.segments[0].start == 0.0
        assert done_job.segments[1].start == 28.0
        assert done_job.dubbedAudioUrl == "/api/jobs/job1/dubbed-audio?v=1"
        # 2 STT chunks + 2 translate + 2 TTS = 6 paid API calls counted!
        assert db.get_daily_usage() == 6
        assert upload_path.exists()  # kept on disk until job expiration so re-dub can rebuild MP4
        assert db.get_cached(cache_key) is not None

        # Verify dubbed-audio endpoint serves the real WAV file
        client = TestClient(main.app)
        res = client.get("/api/jobs/job1/dubbed-audio")
        assert res.status_code == 200
        assert res.headers["content-type"].startswith("audio/wav")
        assert res.content == b"MERGED_WAV"

        # Now test re-dub: edit ONLY seg-1 sourceText; seg-2 untouched -> only 1 translate + 1 TTS call!
        seg1 = done_job.segments[0].model_copy(update={"sourceText": "Updated array lecture"})
        seg2 = done_job.segments[1].model_copy()
        tr2 = _FakeTranslate(consume_paid_api_call)
        tts2 = _FakeTTS(consume_paid_api_call)

        with (
            patch("backend.app.services.pipeline.fit_audio_to_duration", side_effect=_fake_fit),
            patch("backend.app.services.pipeline.merge_segment_audios", side_effect=_fake_merge),
        ):
            redubbed, retranslated, resynthesized = asyncio.run(
                run_redub_pipeline(
                    job=done_job,
                    new_segments=[seg1, seg2],
                    target_lang="hi-IN",
                    locked_terms=["array"],
                    tokenize_fn=main._tokenize,
                    coverage_fn=main._compute_coverage,
                    translator=tr2,
                    tts=tts2,
                )
            )

        assert retranslated == 1
        assert resynthesized == 1
        assert len(tr2.calls) == 1
        assert len(tts2.calls) == 1
        assert db.get_daily_usage() == 8  # 6 initial + 1 translate + 1 TTS
        assert redubbed.segments[0].translatedText == "[hi-IN] Updated array lecture"

    def test_dubbed_audio_endpoint_validates_id_and_404(self, isolated_env):
        client = TestClient(main.app)
        assert client.get("/api/jobs/missing-id/dubbed-audio").status_code == 404
        assert client.get("/api/jobs/bad$id/dubbed-audio").status_code == 400
