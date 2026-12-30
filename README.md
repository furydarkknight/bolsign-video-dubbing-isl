# BolSign

> **Any lecture, in your language, whether you listen to it or watch it signed.**

BolSign is a web app that dubs short educational videos (up to 2 minutes, configurable via `MAX_VIDEO_SECONDS`) into 11 Indian languages with review-before-voice editing, downloadable MP4 + SRT, accounts/credits (Razorpay test mode), and an optional beta ISL companion.

## What Works Today

### Phase 1: Security & Frontend–Backend Connection
- **Path traversal protection** in `serve_spa` (repeated URL decoding, null-byte/backslash/leading-slash checks, `.resolve()` + `relative_to()` inside `FRONTEND_DIST`).
- **Streaming upload limit** (`MAX_UPLOAD_MB`) with immediate `413` and partial-file cleanup.
- **Server-side duration check** with `ffprobe` against `MAX_VIDEO_SECONDS` (single config value).
- **Proxy-safe rate limiting** (`TRUSTED_PROXY_HOPS`: `1` on Render, `0` locally so spoofable headers are ignored).
- **Automatic cleanup** of expired files, segment directories, SQLite `jobs`, `cache`, and expired `sessions`.
- **Real backend connection**: Upload, polling, review, voicing, re-dub, and job loading call `frontend/src/lib/api.ts`. No fake pipeline timers. Sample data is used only for the clearly labelled sample lecture and is **never** attached to a user's upload.
- **ISL avatar is optional and off by default** with a **Show ISL Avatar (Beta) / Hide ISL Avatar** toggle.

### Phase 2: Real Dubbing Pipeline
- Background job queue (`POST /api/jobs` → `202 Accepted`, polled via `GET /api/jobs/{id}`) with real step statuses (`pending`, `running`, `done`, `skipped`, `error`).
- FFmpeg audio extraction (mono 16 kHz WAV), chunking (`STT_CHUNK_SECONDS`, default `28.0s` for Sarvam's 30s REST limit), Sarvam `saaras:v4` STT with real segment timestamps, `mayura:v1` translation with locked terms & 1,000-char chunking, `bulbul:v4-flash` TTS, timing fit (`atempo` + `apad`), WAV merge, and MP4 mux (`-c:v copy -c:a aac`).
- **All 11 supported languages validated & tested**: `en-IN`, `hi-IN`, `bn-IN`, `ta-IN`, `te-IN`, `mr-IN`, `gu-IN`, `kn-IN`, `ml-IN`, `pa-IN`, `od-IN`.
- **Review before voicing**: Jobs can pause at `awaiting_review` so users edit transcript/translation before calling `POST /api/jobs/{id}/voice` (generating audio and downloadable MP4).
- **Downloadable outputs**: `GET /api/jobs/{id}/dubbed-audio`, `GET /api/jobs/{id}/dubbed-video`, and client-side `.srt` export.
- **Selective re-dub**: Regenerates translation/audio only for changed segments; edits are never silently discarded on language change.

### Phase 3: Accounts, Credits & Razorpay (Test Mode)
- Salted `scrypt` password hashing and DB-backed bearer sessions (`/api/auth/register`, `/api/auth/login`, `/api/auth/logout`, `/api/auth/me`, `DELETE /api/auth/me`).
- Private per-user job isolation (`401` unauthenticated, `403` non-owner).
- **Pricing**: `1 credit / minute` rounded up (`CREDITS_PER_MINUTE=1`), **`3` free credits** for new accounts (`NEW_USER_FREE_CREDITS=3`).
- Immutable credit ledger with atomic debit, **automatic idempotent refund when a job fails**, and global daily spend cap (`DAILY_SPEND_CAP_CREDITS`).
- **Razorpay** (`POST /api/payments/razorpay/order`, `/verify`, `/webhook`): HMAC-SHA256 verification of Checkout signatures (`order_id|payment_id`) and raw unparsed Webhook payloads (`X-Razorpay-Signature`), safe against duplicate webhooks. Works in `MOCK_MODE` without keys.

### Phase 4: ISL Avatar & Licensing
- See [docs/ISL_SIGN_LICENSES.md](docs/ISL_SIGN_LICENSES.md) for the candidate CWASA / SiGML / dataset licence matrix.
- **No invented signs** and **no unlicensed sign files bundled**. Placeholder rig covers ~110 English/Latin programming vocabulary slots and is labelled **Beta: word-level signing, not a replacement for an interpreter** (`in vocab`, not `signed`).
- Single backend tokenizer (`GET /api/lexicon`, `POST /api/tokenize`) marks non-Latin source text `unsupported` with an explicit notice instead of skipping it.

### Phase 5: Launch Docs & Logging
- [Privacy Policy](docs/PRIVACY_POLICY.md)
- [Terms of Service](docs/TERMS_OF_SERVICE.md)
- [Refund Policy](docs/REFUND_POLICY.md)
- [Deployment Guide](docs/DEPLOYMENT.md)
- Structured server logging via Python `logging` (`bolsign` logger) and `DELETE /api/auth/me` delete-my-data endpoint.

## Quick Start & Tests

```bash
# Backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt pytest
pytest -v
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload

# Frontend
cd frontend
npm install
npm run dev
```

## Key Environment Variables

See `.env.example` for all variables: `MOCK_MODE`, `SARVAM_API_KEY`, `MAX_UPLOAD_MB`, `MAX_VIDEO_SECONDS`, `STT_CHUNK_SECONDS`, `JOB_RETENTION_MINUTES`, `DAILY_API_CAP`, `DAILY_SPEND_CAP_CREDITS`, `CREDITS_PER_MINUTE`, `NEW_USER_FREE_CREDITS`, `AUTH_REQUIRED`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, `TRUSTED_PROXY_HOPS`.

## Limitations
- `ffmpeg`/`ffprobe` are required for live media probing, extraction, merging, and MP4 muxing (installed automatically in `Dockerfile`).
- Node.js (`npm`) is required to run `tsc`/`vite build`.
- No commercially approved `.sigml` sign files are bundled yet; the optional ISL avatar stays off by default with a placeholder rig until approved assets are added.
