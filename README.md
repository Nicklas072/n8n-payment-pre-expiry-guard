# Payment Pre-Expiry Reconciliation Guard (Lite)

Payment Pre-Expiry Reconciliation Guard (Lite) prevents automated expiry jobs from cancelling legitimate, paid orders when payment provider webhooks fail to arrive. It actively verifies transaction states with the payment gateway before issuing cancellation or expiration actions.

## Problem

Automated e-commerce cleanup scripts frequently sweep through pending orders and cancel them based strictly on time elapsed. When a payment provider webhook is dropped, delayed, or lost due to network partitions, these cleanup jobs mistakenly cancel orders that customers have already paid for, directly causing revenue loss, inventory mismatch, and customer friction.

## Architecture

```mermaid
flowchart LR
    A["Receive Order Expiry Check"]
    B["Config (Edit Fields)"]
    C["Run Pre-Checks & Build Key"]
    D["Should Query Gateway?"]
    E["Format Pre-Check Output"]
    F["Query Payment Gateway"]
    G["Normalize Network Error"]
    H["Evaluate Reconciliation"]
    I["Route Decision"]
    J["Format Final Decision"]

    A --> B
    B --> C
    C --> D
    D -->|True| F
    D -->|False| E
    F -->|Response| H
    F -->|Error| G
    G --> H
    H --> I
    I --> J
```

## Quick Start

### 1-Click Self-Contained Testing in n8n
Import `workflow_lite.json` into your n8n instance, save it, and click **Test workflow**. Out of the box, `Config (Edit Fields)` points to a public `postman-echo.com` URL and requires zero `$env` variables or local scripts—returning `RESCUE_PAID` (`statusCode: 200`, `provider_amount_cents: 15000`, `safe_to_expire: false`, `should_credit: true`) on the first click. In production, attach a native n8n credential (Header Auth or Bearer Auth) directly on `Query Payment Gateway` or pass `auth_header` from your parent workflow.

### Local Harness Instructions (8 Scenarios)
Start the zero-dependency local mock payment gateway server to test all 8 deterministic scenarios:
```bash
python mock_payment_gateway.py
```
The server binds to `127.0.0.1:8788`. Import `test_caller.json` (already pre-configured for `http://127.0.0.1:8788`), open `Call Pre-Expiry Guard` to select `Payment Pre-Expiry Reconciliation Guard (Lite)`, and click **Test workflow** to run all 8 cases.

> For advanced HTTP retries with exponential backoff and `Retry-After` handling, you can optionally chain [n8n-smart-http-wrapper](https://github.com/Nicklas072/n8n-smart-http-wrapper) in front of your gateway calls.

## Verified Tests

| Scenario | Endpoint | Expected Decision | Gateway Hit | Verified Outcome |
| --- | --- | --- | --- | --- |
| 1_rescue_paid | GET /status/paid-exact | RESCUE_PAID | True | 200 OK, exact order_id/invoice_id/amount_cents/currency match -> safe_to_expire=false, should_credit=true |
| 2_safe_to_expire | GET /status/unpaid | SAFE_TO_EXPIRE | True | 200 OK, status=expired with matching order reference -> safe_to_expire=true, should_credit=false |
| 3_mismatch_amount | GET /status/mismatch-amount | ALERT_MISMATCH | True | 200 OK, paid amount 15000 cents != expected 20000 cents -> safe_to_expire=false, should_credit=false, requires_manual_review=true |
| 4_mismatch_currency | GET /status/mismatch-currency | ALERT_MISMATCH | True | 200 OK, paid currency EUR != expected USD -> safe_to_expire=false, should_credit=false, requires_manual_review=true |
| 5_gateway_503 | GET /status/gateway-503 | HOLD_UNCONFIRMED | True | 503 Service Unavailable with Retry-After: 45 -> retry_after_seconds=45, safe_to_expire=false (never cancels) |
| 6_network_timeout | GET /status/timeout | HOLD_UNCONFIRMED | True | 1500ms client timeout captured via continueErrorOutput -> statusCode=0, safe_to_expire=false (never cancels) |
| 7_cooldown_active | None (pre-check blocked) | SKIP_COOLDOWN_LOCK | False | 0 HTTP hits; last_checked_at 10 min ago inside 30 min cooldown -> safe_to_expire=false |
| 8_idempotent_already_paid | None (pre-check blocked) | ALREADY_PAID_SKIP | False | 0 HTTP hits; already_marked_paid=true -> safe_to_expire=false, should_credit=false |

## Lite (Free) vs. Pro Production Kit

| Feature | Lite (Free) | Pro Production Kit |
| --- | --- | --- |
| Pre-expiry gateway reconciliation logic | Included | Included |
| Amount (integer cents) & currency validation | Included | Included |
| Network error and timeout safe hold (`HOLD_UNCONFIRMED`) | Included | Included |
| Cooldown lock & deterministic `reconciliation_key` | Included | Included |
| Automated Postgres / Supabase order state persistence | Not included | Pro (in development) |
| Slack / Telegram operational alerting webhooks | Not included | Pro (in development) |
| Chained retry wrapper & dead-letter audit queue | Not included | Pro (in development) |

*Pro Production Kit: in development (watch this repo for release updates).*

## License

MIT License (`./LICENSE`).
