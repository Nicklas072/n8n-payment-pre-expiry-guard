# Payment Pre-Expiry Reconciliation Guard (n8n)

Prevents automated expiry jobs from cancelling legitimate, paid orders when payment provider webhooks fail or arrive late. Actively verifies transaction status with the payment gateway, validates exact integer cents and currency, and never cancels orders on `429`, `5xx`, or network timeouts.

## Two Free Editions Included

| Edition | File | Best For | Architecture |
| --- | --- | --- | --- |
| **End-to-End Edition (Recommended)** | `workflow_creator_e2e.json` | Direct production use and n8n Creator Hub | Whole task on one canvas: 15-min `Schedule Trigger` + 1-click `Manual Demo`, native `n8n Data Tables` (`pending_orders`), visual `If` pre-checks, 1 `Code` node (5%), `Slack` & `Gmail` alerts (`continueRegularOutput`). |
| **Composable Sub-Workflow (Lite)** | `workflow_lite.json` | Calling from an existing expiry workflow via `Execute Workflow` | Stateless sub-workflow (`Execute Workflow Trigger`) returning a standardized JSON decision envelope (`RESCUE_PAID`, `SAFE_TO_EXPIRE`, `ALERT_MISMATCH`, `HOLD_UNCONFIRMED`, `SKIP_COOLDOWN_LOCK`, `ALREADY_PAID_SKIP`). |

## Problem

Automated e-commerce cleanup jobs routinely sweep pending orders and cancel them based strictly on elapsed time. When a payment webhook is dropped, delayed, or lost due to network partitions, these jobs cancel orders that customers already paid for—causing revenue loss, inventory mismatches, and customer support friction.

## End-to-End Architecture (`workflow_creator_e2e.json`)

```mermaid
flowchart LR
    S["Every 15 Min (Schedule Trigger)"] --> F["Fetch Expiring Orders (Data Table)"]
    M["Run Demo Check (Manual Trigger)"] --> T["Ensure pending_orders Table (Data Table)"]
    T --> D["Load Demo Order Fixture (Edit Fields)"]
    F --> C["Config & Defaults (Edit Fields)"]
    D --> C
    C --> P["Is Order Already Finalized? (If)"]
    P -->|True| SP["Skip Finalized Order (NoOp)"]
    P -->|False| CD["Is Cooldown Active? (If)"]
    CD -->|True| SC["Skip Cooldown Lock (NoOp)"]
    CD -->|False| Q["Query Payment Gateway (HTTP Request)"]
    Q -->|Response| E["Evaluate Payment Integrity (Code)"]
    Q -->|Error| N["Normalize Network Timeout (Edit Fields)"]
    N --> E
    E --> SW["Route Reconciliation Decision (Switch)"]
    SW -->|RESCUE_PAID| DT1["Mark Order PAID_RESCUED (Data Table)"] --> SL["Notify Rescued Payment (Slack)"]
    SW -->|SAFE_TO_EXPIRE| DT2["Mark Order EXPIRED (Data Table)"]
    SW -->|ALERT_MISMATCH| DT3["Flag Amount/Currency Mismatch (Data Table)"] --> GM["Send Mismatch Alert (Gmail)"]
    SW -->|HOLD_UNCONFIRMED| DT4["Save Hold & Cooldown Timestamp (Data Table)"]
```

## Quick Start

### 1. 1-Click Self-Contained Demo (Zero Setup)
1. Import `workflow_creator_e2e.json` into n8n (v2.20+ with native Data Tables) and save it.
2. Click **Test workflow** on `Run Demo Check (Manual Trigger)`.
3. The workflow automatically creates the `pending_orders` Data Table (`createIfNotExists: true`), queries the built-in public `postman-echo.com` demo URL, validates exact integer cents (`15000 == 15000`), upserts `ORD-DEMO-001` as `PAID_RESCUED`, and finishes cleanly even before you attach Slack or Gmail credentials (`continueRegularOutput`).
4. Zero `$env` variables are used. In production, attach native n8n credentials (Header Auth / Bearer Auth, Slack, Gmail) directly on the corresponding nodes and update `Config & Defaults`.

### 2. Local 8-Scenario Test Harness (End-to-End & Lite)
Start the zero-dependency local mock payment gateway server (Python stdlib, `127.0.0.1:8788`):
```bash
python mock_payment_gateway.py
```
- **To test `workflow_creator_e2e.json`:** Import and run `seed_test_orders.json` once to upsert `ORD-101`..`ORD-108` into `pending_orders`, then execute the `Fetch Expiring Orders` branch in `workflow_creator_e2e.json`.
- **To test `workflow_lite.json`:** Import `workflow_lite.json` and `test_caller.json`, select `Payment Pre-Expiry Reconciliation Guard (Lite)` in `Call Pre-Expiry Guard`, and run all 8 scenarios.

> For advanced HTTP retries with exponential backoff and `Retry-After` handling, you can optionally chain [n8n-smart-http-wrapper](https://github.com/Nicklas072/n8n-smart-http-wrapper) in front of your gateway calls.

## Verified Tests (8/8 Passed Locally in n8n)

| Scenario | Order ID | Endpoint | Gateway Hit | Verified Outcome |
| --- | --- | --- | --- | --- |
| 1_rescue_paid | `ORD-101` | `GET /status/paid-exact` | Yes | 200 OK, exact order/invoice/cents/currency match -> `PAID_RESCUED` + Slack path |
| 2_safe_to_expire | `ORD-102` | `GET /status/unpaid` | Yes | 200 OK, `status=expired` with matching reference -> `EXPIRED` |
| 3_mismatch_amount | `ORD-103` | `GET /status/mismatch-amount` | Yes | 200 OK, `15000 != 20000` cents -> `ALERT_MISMATCH` + Gmail path |
| 4_mismatch_currency | `ORD-104` | `GET /status/mismatch-currency` | Yes | 200 OK, `EUR != USD` -> `ALERT_MISMATCH` + Gmail path |
| 5_gateway_503 | `ORD-105` | `GET /status/gateway-503` | Yes | 503 with `Retry-After: 45` -> `HOLD_UNCONFIRMED` (`retry_after_seconds=45`, never cancels) |
| 6_network_timeout | `ORD-106` | `GET /status/timeout` | Yes | Timeout captured via `continueErrorOutput` -> `HOLD_UNCONFIRMED` (`statusCode=0`, never cancels) |
| 7_cooldown_active | `ORD-107` | None (pre-check) | No (0 hits) | Checked 5 min ago inside 30 min cooldown -> `Skip Cooldown Lock` |
| 8_idempotent_already_paid | `ORD-108` | None (pre-check) | No (0 hits) | Already marked `PAID` locally (`PAID`/`PAID_RESCUED`/`EXPIRED`/`ALERT_MISMATCH`) -> `Skip Finalized Order` |

## Upgrade to the Production Resilience & Revenue Protection Kit Pro (v1.0)

Running reconciliation across concurrent workers or multiple payment gateways? The full production kit replaces Data Tables with transactional PostgreSQL persistence and adds end-to-end operational monitoring:

**[Get the Kit Pro v1.0 on Gumroad](https://nicolette56.gumroad.com/l/n8n-resilience-revenue-kit-pro)** - **$29 USD launch price** (first 20 copies; regular $39 USD). Includes a Commercial & Agency License and free v1.1 updates.

| Feature | Lite (Free / Open-Source) | Kit Pro v1.0 |
| --- | --- | --- |
| End-to-End reconciliation guard with n8n Data Tables | Included | Included |
| Composable sub-workflow (`workflow_lite.json`) | Included | Included |
| Strict integer-cent & currency validation | Included | Included |
| Network timeout / 429 / 5xx safe hold (`HOLD_UNCONFIRMED`) | Included | Included |
| Cooldown lock & deterministic `reconciliation_key` | Included | Included |
| PostgreSQL 14+ / Supabase with `FOR UPDATE SKIP LOCKED` and RLS | Not included | Included |
| Multi-gateway reconciliation (Stripe / MercadoPago / Generic) with in-transit status & partial capture protection | Not included | Included |
| Smart HTTP Wrapper with Postgres DLQ & terminal `[REDACTED]` sanitization | Not included | Included |
| Centralized deduplicated Error Handler (Slack / Discord / Telegram) | Not included | Included |
| Automated Monday Executive Digest (7-day KPIs + watchdog status) | Not included | Included |
| External Dead-Man's Switch (24/7 Cloudflare Worker + Python Watchdog) | Not included | Included |
| License | MIT | Commercial & Agency (includes free v1.1 updates) |

## License

MIT License (`./LICENSE`).
