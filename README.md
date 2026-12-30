# BolSign

> **Any lecture, in your language, whether you listen to it or watch it signed.**

BolSign is a web app that dubs short educational videos (up to 2 minutes) into Indian languages and presents a synced **Indian Sign Language (ISL)** word-level companion beside the player.

## What Works Today

- **Landing page**: Dark navy & royal blue aurora theme with interactive preview, supported languages strip, workflow overview, feature bento grid, and accessibility limits.
- **Sample lecture mode (`MOCK_MODE=true`, default, no API key required)**:
  - Clearly labelled **Sample data** lecture (`CS101 · Arrays, Pointers & Loops`) for previewing captions, SRT download, vocabulary coverage, tech-term lock, word replay, and Ask the Video.
  - Uploading your own video in `MOCK_MODE` validates the file size and duration (when `ffprobe` is installed), skips live steps honestly (`status: "skipped"`), and **never** attaches the sample transcript to your video.
- **Live dubbing pipeline (`MOCK_MODE=false` + `SARVAM_API_KEY` + FFmpeg/FFprobe)**:
  - Background job processing (`POST /api/jobs` → `202 Accepted`, polled via `GET /api/jobs/{id}`) with real step statuses (`pending`, `running`, `done`, `skipped`, `error`) and persisted errors.
  - Extracts mono 16 kHz WAV with FFmpeg and splits into `<= 28s` chunks to fit Sarvam's 30s REST limit.
  - Transcribes with Sarvam `saaras:v4` (`timestamp_granularity="segment"`), translates with `mayura:v1` (term lock + chunking for `> 1,000` chars), synthesizes with `bulbul:v4-flash`, time-fits each clip to its segment window (`atempo` + `apad`), and merges into `GET /api/jobs/{id}/dubbed-audio`.
  - Original / Dubbed toggle switches between the uploaded video's audio and the real merged dubbed WAV.
  - Selective re-dub (`POST /api/jobs/{id}/redub`): re-translates only when source text, target language, or locked terms change, and re-synthesizes TTS audio only for changed segments (reusing cached segment WAVs).
  - Counts **every actual paid Sarvam API call** (STT chunks, translate chunks, TTS calls) against `DAILY_API_CAP`.
  - Cache key includes file hash, language pair, and normalized **locked terms**.
- **Security & cleanup**:
  - Path traversal protection in `serve_spa` (URL-decoding, null-byte/backslash/leading-slash checks, `.resolve()` + `relative_to()` containment inside `FRONTEND_DIST`).
  - Streaming upload size enforcement (`MAX_UPLOAD_MB`) with partial-file cleanup on failure.
  - Server-side `MAX_VIDEO_SECONDS` (120s) enforcement via `ffprobe`.
  - Proxy-safe rate limiting (`TRUSTED_PROXY_HOPS`; defaults to `1` on Render and `0` locally so spoofable headers are ignored).
  - Automatic deletion of expired files, segment directories, SQLite `jobs`, and `cache` rows after `JOB_RETENTION_MINUTES`.
- **Shared tokenizer & honest ISL vocabulary coverage**:
  - Single backend source of truth (`backend/app/services/tokenizer.py`), exposed via `GET /api/lexicon` and `POST /api/tokenize`.
  - Coverage meter labels matched words as **in vocab** (not "signed") while poses remain placeholder rigs.
  - Non-Latin source text words are marked `unsupported` (with an explicit notice) instead of being silently stripped and marked `skipped`.
  - Changing the target language on the sample lecture prompts before discarding unsaved transcript edits.

## Architecture

- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS v4, Framer Motion, Lucide icons (`frontend/src/lib/api.ts`)
- **Backend**: Python 3.10+, FastAPI, SQLite, FFmpeg/FFprobe, pytest
- **Providers** (`backend/app/providers/sarvam.py`):
  - `POST https://api.sarvam.ai/speech-to-text` (`saaras:v4`, `timestamp_granularity="segment"`, max 30s/request)
  - `POST https://api.sarvam.ai/translate` (`mayura:v1`, max 1,000 chars/request)
  - `POST https://api.sarvam.ai/text-to-speech` (`bulbul:v4-flash`, max 2,500 chars/request)

## ISL Avatar & Licensing Notice

- **Beta label**: Word-level vocabulary companion, **not** a replacement for a certified human ISL interpreter. ISL grammar differs from English.
- **No invented signs**: Unknown words are fingerspelled; non-Latin words are marked `unsupported`. The built-in ~110 programming vocabulary slots render a clearly labelled placeholder rig until licensed SiGML assets are added.
- **CWASA / SiGML licensing**: UEA's standard open CWASA release is CC BY-SA for academic/unmodified hosted use. Standalone commercial deployment requires contacting `cmp_virtualsigning@uea.ac.uk`.

## Local Setup

### 1. Backend
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
cp .env.example .env
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173

### 3. Run Backend Tests
```bash
pip install pytest
pytest -v
```
Tests cover path traversal, streaming upload limits, `ffprobe` duration enforcement, proxy-safe rate limiting, DB+file expiration cleanup, background job `MOCK_MODE` honesty, cache keys with locked terms, per-call quota counting, shared tokenizer & non-Latin handling, and an end-to-end flow with mocked Sarvam HTTP responses.

## Environment Variables

See `.env.example` for the full list:

| Variable | Default | Description |
| --- | --- | --- |
| `MOCK_MODE` | `true` | Run with sample lecture data and no paid API calls |
| `PORT` | `10000` | Server port (Render sets this automatically) |
| `SARVAM_API_KEY` | _(empty)_ | Required only when `MOCK_MODE=false` (server-side only) |
| `MAX_UPLOAD_MB` | `60` | Maximum streaming upload size in MB |
| `MAX_VIDEO_SECONDS` | `120` | Maximum video duration in seconds (verified with `ffprobe`) |
| `JOB_RETENTION_MINUTES` | `45` | Auto-delete temporary files, jobs, and cache rows after this age |
| `DAILY_API_CAP` | `25` | Daily cap on actual paid Sarvam API calls |
| `TRUSTED_PROXY_HOPS` | `0` (`1` on Render) | Number of trusted reverse proxies appended to `X-Forwarded-For` |

## Deploy on Render (Docker Free Plan)

1. Push this repository to GitHub (`main` branch).
2. In Render, click **New +** -> **Blueprint** and select `furydarkknight/bolsign-video-dubbing-isl`.
3. Render reads `render.yaml` (`MOCK_MODE=true`, `TRUSTED_PROXY_HOPS=1`), builds the multi-stage `Dockerfile` (React + FastAPI + FFmpeg/FFprobe), and checks `/health`.
4. To enable live dubbing, add `SARVAM_API_KEY` in the Render dashboard environment settings and set `MOCK_MODE=false`.
5. Free Render services sleep after inactivity and lose local disk files on restart, so download your SRT captions when ready.

## Limitations

- Single-instance processing and temporary local storage (`data/`, SQLite, `uploads/`, `outputs/`).
- `ffmpeg` and `ffprobe` are required for real audio extraction, duration checks, and dubbed audio merging (installed automatically in Docker).
- ISL avatar uses placeholder poses for ~110 English/Latin programming vocabulary slots pending licensed SiGML gesture assets; non-Latin source text is flagged `unsupported` for ISL lookup.
- Frontend `vite build` / `tsc` verification requires Node.js (`npm`), which may not be installed in Python-only environments.
