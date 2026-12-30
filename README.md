# BolSign

> **Any lecture, in your language, whether you listen to it or watch it signed.**

BolSign is a web app that dubs short educational videos (up to 2 minutes) into Indian languages and presents a synced **Indian Sign Language (ISL)** word-level avatar companion beside the player.

## Features

- **Landing page**: Dark navy & royal blue aurora theme with a flowing sound-to-sign canvas wave hero, interactive browser-framed preview, supported languages strip, 4-step workflow, feature bento grid, and transparent accessibility limits.
- **Interactive workspace** (`MOCK_MODE` by default):
  - Drag-and-drop file upload (`MP4`, `MOV`, `WebM`, up to 2 min) with a rights-confirmation checkbox (no YouTube/Instagram scraping)
  - Source and target language pickers across 11 Indian languages
  - 6-step progress tracker: Extract audio, Transcribe, Translate, Generate voice, Merge, Prepare signs
  - Original vs. dubbed audio toggle, live synced captions, and `.srt` download
  - Editable transcript with inline re-dub
  - **ISL Avatar Companion (Beta)**: paused/play/seek synced, resize & swap left/right position, speed selector (`0.5x`–`1.25x`), sign coverage meter (signed / fingerspelled / skipped), and tap-any-word slow replay
  - **Tech-Term Lock**: keep words like `array`, `pointer`, `loop`, and `function` in English
  - **Ask the Video**: transcript-grounded Q&A with clickable timestamps

## Architecture

- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS v4, Framer Motion, Lucide icons
- **Backend**: Python 3.11, FastAPI, SQLite (temporary cache & job store), rate limiting, daily API cap, and auto-cleanup
- **Providers**: Swappable interfaces in `backend/app/providers/` (`SarvamSTTProvider`, `SarvamTranslateProvider`, `SarvamTTSProvider`) backed by current Sarvam AI REST endpoints:
  - `POST https://api.sarvam.ai/speech-to-text` (`saaras:v4`)
  - `POST https://api.sarvam.ai/translate` (`mayura:v1`)
  - `POST https://api.sarvam.ai/text-to-speech` (`bulbul:v4-flash`)

## ISL Avatar & Licensing Notice

- **Beta label**: Word-level signing, **not** a replacement for a certified human ISL interpreter. ISL grammar differs from English.
- **No invented signs**: Unknown words are fingerspelled and marked in the coverage meter. The built-in ~100 basic programming word slots render a clearly labelled placeholder rig until licensed SiGML assets are added.
- **CWASA / SiGML licensing**: UEA's standard open CWASA release is CC BY-SA for academic/unmodified hosted use. Standalone commercial deployment requires contacting `cmp_virtualsigning@uea.ac.uk`.

## Local Setup

### 1. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173

### 2. Backend (optional for local MOCK_MODE)
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
cp .env.example .env
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Environment Variables

See `.env.example` for the full list:

| Variable | Default | Description |
| --- | --- | --- |
| `MOCK_MODE` | `true` | Run end to end with sample data and no paid API calls |
| `PORT` | `10000` | Server port (Render sets this automatically) |
| `SARVAM_API_KEY` | _(empty)_ | Required only when `MOCK_MODE=false` |
| `MAX_UPLOAD_MB` | `60` | Maximum upload size in MB |
| `MAX_VIDEO_SECONDS` | `120` | Maximum video duration in seconds |
| `JOB_RETENTION_MINUTES` | `45` | Auto-delete temporary files after this age |
| `DAILY_API_CAP` | `25` | Daily cap for paid API calls on public deployments |

## Deploy on Render (Docker Free Plan)

1. Push this repository to GitHub (`main` branch).
2. In Render, click **New +** -> **Blueprint** and select `furydarkknight/bolsign-video-dubbing-isl`.
3. Render reads `render.yaml`, builds the multi-stage `Dockerfile` (React + FastAPI + FFmpeg), and checks `/health`.
4. `MOCK_MODE` defaults to `true`. If you later enable real dubbing, add `SARVAM_API_KEY` in the Render dashboard environment settings and switch `MOCK_MODE` to `false`.
5. Note: Free Render services sleep after 15 minutes of inactivity and lose local disk files on restart, so always download your SRT captions.

## Limitations

- Single-job processing to fit within Render's free tier memory limits.
- Temporary local storage (`uploads/`, `outputs/`, SQLite).
- Local `ffmpeg` is required for real audio extraction/merging; in Docker it is installed automatically.
- Placeholder word-level ISL avatar pending licensed SiGML gesture files.
