# Refund Policy (BolSign)

*Last updated: 2026-12-30*

- **Automatic credit refund on job failure**: If a live dubbing job fails due to a server, FFmpeg, or upstream API error, all credits charged for that job are automatically refunded to your BolSign credit ledger (idempotent `job_refund` entry).
- **Cache hits**: If the same file, language pair, and locked terms are already cached, no credits are charged.
- **Unused starter credits**: New accounts receive `3` free starter credits (`1 credit / minute` rounded up). Starter credits have no cash value.
- **Purchased credit packs**: For duplicate charges or payment capture issues, contact support with your Razorpay `order_id` and `payment_id`. Duplicate Razorpay webhooks never double-credit or double-charge.
