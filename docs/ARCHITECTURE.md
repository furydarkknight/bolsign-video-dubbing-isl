# Architecture & API Reference

System overview, data model, and HTTP API for BolSign. All routes live in [backend/app/main.py](../backend/app/main.py); schemas are in [backend/app/models.py](../backend/app/models.py).

## 1. High-Level Architecture

```mermaid
flowchart LR
    UI["React + Vite SPA (frontend/)"] -->|"/api/*, /health (Bearer token)"| API["FastAPI (backend/app/main.py)"]
    API --> DB[("SQLite (DATA_DIR/bolsign.db)")]
    API --> FS[("Local Disk (uploads, outputs, cache)")]
    API -->|"BackgroundTasks + asyncio.to_thread"| FF["FFmpeg / ffprobe"]
    API -->|"Live mode only"| SAR["Sarvam AI (STT / Translate / TTS)"]
    API -->|"Test mode"| RZP["Razorpay Orders & Webhooks"]
```

In production (`Dockerfile`), FastAPI serves both `/api/*` and the compiled SPA from `frontend/dist`. During local dev, Vite proxies `/api` and `/health` from `:5173` to `:8000`.

## 2. Dubbing Job Lifecycle

```mermaid
flowchart TD
    U["POST /api/jobs (202)"] --> V["Validate rights, ext, size, ffprobe duration, caps, credits"]
    V --> BG["Background task: _process_job_background"]
    BG -->|"Cache hit"| CH["Restore transcript segments only (no media URLs)"]
    BG -->|"MOCK_MODE or no Sarvam key"| MK["Mark steps skipped; attach no sample transcript"]
    BG -->|"Live mode"| EX["FFmpeg extract WAV + silence-aware chunking"]
    EX --> STT["Sarvam saaras:v4 STT (word timestamps -> segments)"]
    STT --> TR["Sarvam mayura:v1 translate (locked terms preserved)"]
    TR -->|"review_before_voice=true"| REV["status: awaiting_review"]
    REV -->|"POST /api/jobs/{id}/voice"| VO["Selective retranslate -> TTS -> atempo fit -> merge WAV -> mux MP4"]
    TR -->|"review_before_voice=false"| VO
    VO --> RDY["status: ready (?v= cache-busted media URLs)"]
    RDY -->|"POST /api/jobs/{id}/redub"| RD["Selective retranslate/TTS -> rebuild WAV & MP4 -> bump mediaVersion"]
```

- Original uploads remain on disk until `JOB_RETENTION_MINUTES` expiration so `/voice` retries and `/redub` can rebuild the MP4.
- `cleanup_expired()` runs lazily on server startup and during `POST /api/jobs`.

## 3. SQLite Schema

Initialized in [backend/app/db.py](../backend/app/db.py) (`init_db()`):

| Table | Purpose | Key Columns |
| --- | --- | --- |
| `jobs` | Job state & JSON payload | `id` (PK), `user_id`, `file_hash`, `payload`, `created_at` |
| `cache` | Transcript-only cache by file hash + langs + locked terms | `cache_key` (PK), `payload`, `created_at` |
| `daily_usage` | Paid Sarvam API call counter per UTC day | `day` (PK), `count` |
| `daily_spend` | Global credit spend counter per UTC day | `day` (PK), `credits` |
| `users` | Registered accounts | `id` (PK), `email` (UNIQUE), `password_hash`, `password_salt`, `created_at` |
| `sessions` | SHA-256 hashed bearer tokens (7-day TTL) | `token_hash` (PK), `user_id`, `expires_at`, `created_at` |
| `credit_ledger` | Immutable credit debits/credits (`UNIQUE (reason, ref_id)`) | `id` (PK), `user_id`, `delta`, `reason`, `ref_id`, `created_at` |
| `payment_orders` | Razorpay order tracking | `order_id` (PK), `user_id`, `credits`, `amount_paise`, `currency`, `status`, `payment_id` |

## 4. External Providers & Unused Config

- **Sarvam AI** ([backend/app/providers/sarvam.py](../backend/app/providers/sarvam.py)):
  - STT: `POST /speech-to-text` (`saaras:v4`, `timestamp_granularity=word`, chunks `<= STT_CHUNK_SECONDS`, default `28.0s`).
  - Translate: `POST /translate` (`mayura:v1`, `mode=modern-colloquial`, 1,000-char max, `__LOCK_<n>__` placeholders).
  - TTS: `POST /text-to-speech` (`bulbul:v4-flash`, 22050 Hz, 2,500-char max).
- **Razorpay** ([backend/app/services/payments.py](../backend/app/services/payments.py)):
  - Test-mode integration implemented, **not verified live**. Returns mock orders when `MOCK_MODE=true` and keys are absent.
- **`STT_PROVIDER`, `TRANSLATE_PROVIDER`, `TTS_PROVIDER`**: read in [backend/app/config.py](../backend/app/config.py), currently **unused** by the pipeline.

## 5. API Reference

Base URL: same origin (or `http://localhost:8000` in local dev). Protected routes expect `Authorization: Bearer <token>`.

### Health & Metadata
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | No | Mode flags (`mockMode`, `ffmpegAvailable`, `sarvamConfigured`, `razorpayConfigured`), caps, quotas, limits. |
| `GET` | `/api/pricing` | No | Credit pricing, free starter credits, pack price, Razorpay test key ID if configured. |
| `GET` | `/api/lexicon` | No | Single backend source of truth for placeholder ISL `vocab` and `stopWords`. |
| `POST` | `/api/tokenize` | No | Tokenize `{ text, start, end, lockedTerms }` and return `words` + `coverage`. |

### Auth & Account
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/auth/register` | No | Create account (`email`, `password` >= 8 chars), grant `NEW_USER_FREE_CREDITS`, return session token. |
| `POST` | `/api/auth/login` | No | Verify `scrypt` password, return bearer token, user, and credit balance. |
| `POST` | `/api/auth/logout` | Optional | Delete current session token. |
| `GET` | `/api/auth/me` | Yes | Current user, credit balance, and ledger entries. |
| `DELETE` | `/api/auth/me` | Yes | Delete account, DB records, and generated outputs. |

### Credits & Razorpay (Test Mode Only)
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/credits` | Yes | Credit balance, rate per minute, and ledger entries. |
| `POST` | `/api/payments/razorpay/order` | Yes | Create Razorpay order (or mock order in `MOCK_MODE` without keys). |
| `POST` | `/api/payments/razorpay/verify` | Yes | Verify Checkout HMAC-SHA256 signature and idempotently credit order. |
| `POST` | `/api/payments/razorpay/webhook` | HMAC header | Verify `X-Razorpay-Signature` against raw body; handles `order.paid` and `payment.captured`. |

### Jobs, Media & Q&A
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/jobs` | Yes | List up to 20 recent jobs owned by the signed-in user. |
| `POST` | `/api/jobs` | Live/flag | `multipart/form-data`: `file`, `source_lang`, `target_lang`, `locked_terms` (JSON array), `rights_confirmed`, `review_before_voice`. Returns `202` `DubJob`. |
| `GET` | `/api/jobs/{job_id}` | If owned | Fetch job status, steps, segments, coverage, and media URLs. |
| `POST` | `/api/jobs/{job_id}/voice` | If owned | Voice an `awaiting_review` job (`{ segments, targetLang, lockedTerms }`). Live mode only. On failure, refunds credits and keeps edits for retry. |
| `POST` | `/api/jobs/{job_id}/redub` | If owned | Selective re-dub (`{ segments, targetLang, lockedTerms }`). Enforces `MAX_REDUBS_PER_JOB` and segment validation. |
| `GET` | `/api/jobs/{job_id}/dubbed-audio` | If owned | Download merged dubbed WAV (`audio/wav`). |
| `GET` | `/api/jobs/{job_id}/dubbed-video` | If owned | Download muxed dubbed MP4 (`video/mp4`). |
| `POST` | `/api/jobs/{job_id}/ask` | If owned | Keyword-overlap Q&A (`{ question }`) returning `AskAnswer` with timestamp citations. |

Error codes commonly returned: `400` validation/unsupported language, `401` sign-in required, `402` insufficient credits, `403` wrong job owner, `404` missing/expired job or media, `409` duplicate email, `413` upload too large, `429` rate limit / daily cap / re-dub limit, `503` missing `ffprobe` in live mode.
