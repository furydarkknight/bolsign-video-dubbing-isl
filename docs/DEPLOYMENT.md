# Deployment Guide (BolSign)

## 1. Local Development
```bash
# Backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
cp .env.example .env
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```
Default `MOCK_MODE=true` works without any API key or payment keys.

## 2. Docker (Production)
The `Dockerfile` builds the React frontend, installs `ffmpeg` & `ffprobe`, and serves both API and SPA from FastAPI:
```bash
docker build -t bolsign .
docker run -p 10000:10000 -e MOCK_MODE=true bolsign
```

## 3. Render Blueprint (`render.yaml`)
1. Push branch to GitHub.
2. In Render: **New + → Blueprint**, select the repository.
3. Verify `TRUSTED_PROXY_HOPS=1` (already set in `render.yaml`) so rate limiting uses the real client IP behind Render's proxy.
4. For **live mode**, set in Render Environment (never commit to git):
   - `MOCK_MODE=false`
   - `SARVAM_API_KEY=...`
   - `AUTH_REQUIRED=true`
   - `RAZORPAY_KEY_ID=rzp_test_...` (start in test mode!)
   - `RAZORPAY_KEY_SECRET=...`
   - `RAZORPAY_WEBHOOK_SECRET=...`
   - Mount a persistent disk and point `DATA_DIR=/var/data` so SQLite (`bolsign.db`) and active job files survive restarts.

## 4. Razorpay Webhook Setup (Test Mode First)
- Endpoint URL: `https://<your-domain>/api/payments/razorpay/webhook`
- Events: `order.paid`, `payment.captured`
- Secret: match `RAZORPAY_WEBHOOK_SECRET` exactly. The server verifies `X-Razorpay-Signature` against the **raw unparsed request body**.

## 5. Run Tests
```bash
pip install pytest
pytest -v
```
