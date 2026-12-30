# Privacy Policy (BolSign)

*Last updated: 2026-12-30*

## What We Collect
- **Account info**: Email address and a salted `scrypt` password hash (never plaintext passwords).
- **Uploaded videos & generated outputs**: Stored temporarily to process your dubbing request.
- **Usage & credit ledger**: Credit charges, refunds, and Razorpay order/payment IDs (card/UPI details are handled directly by Razorpay, never stored by BolSign).

## How Long We Keep Data
- Uploaded videos, generated audio/video outputs, cached transcripts, and job records are automatically deleted after `JOB_RETENTION_MINUTES` (default: 45 minutes).
- Account records and credit ledger entries remain until you delete your account.

## Third-Party Processors
- **Sarvam AI**: Processes audio chunks and text for speech-to-text, translation, and text-to-speech when live mode is enabled.
- **Razorpay**: Processes payments when you purchase credits.

## Delete My Data
- Signed-in users can permanently delete their account, sessions, jobs, credit ledger, payment orders, and generated output files via `DELETE /api/auth/me`.
