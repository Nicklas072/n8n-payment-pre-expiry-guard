"""Zero-dependency local payment gateway mock server for Payment Pre-Expiry Reconciliation Guard (Lite).

Binds to 127.0.0.1:8788 (IPv4 for reliable Windows + n8n local testing).

Endpoints:
  GET /status/paid-exact        -> 200 OK  {status: "paid", order_id: "ORD-101", invoice_id: "INV-101", amount: 150.0, currency: "USD"}
  GET /status/unpaid            -> 200 OK  {status: "expired", order_id: "ORD-102", invoice_id: "INV-102", amount: 89.5, currency: "USD"}
  GET /status/mismatch-amount   -> 200 OK  {status: "paid", order_id: "ORD-103", invoice_id: "INV-103", amount: 150.0, currency: "USD"}
  GET /status/mismatch-currency -> 200 OK  {status: "paid", order_id: "ORD-104", invoice_id: "INV-104", amount: 150.0, currency: "EUR"}
  GET /status/gateway-503       -> 503 Service Unavailable + header Retry-After: 45
  GET /status/timeout           -> sleeps 10s to force client timeout (request_timeout_ms: 1500)
"""

from __future__ import annotations

import json
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

HOST = "127.0.0.1"
PORT = 8788


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


class MockPaymentGatewayHandler(BaseHTTPRequestHandler):
    """Deterministic payment gateway mock with clear timestamped logs."""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(
        self,
        status_code: int,
        payload: dict[str, Any],
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            if extra_headers:
                for key, value in extra_headers.items():
                    self.send_header(key, value)
            self.end_headers()
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Expected when the client aborts early on /status/timeout.
            pass

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/") or "/"
        recon_key = self.headers.get("X-Reconciliation-Key", "-")

        if path == "/status/paid-exact":
            payload = {
                "status": "paid",
                "order_id": "ORD-101",
                "invoice_id": "INV-101",
                "amount": 150.0,
                "currency": "USD",
            }
            print(f"[{_now_str()}] GET {path:<26} -> 200 OK (paid, recon={recon_key})", flush=True)
            self._send_json(200, payload)
            return

        if path == "/status/unpaid":
            payload = {
                "status": "expired",
                "order_id": "ORD-102",
                "invoice_id": "INV-102",
                "amount": 89.5,
                "currency": "USD",
            }
            print(f"[{_now_str()}] GET {path:<26} -> 200 OK (expired, recon={recon_key})", flush=True)
            self._send_json(200, payload)
            return

        if path == "/status/mismatch-amount":
            payload = {
                "status": "paid",
                "order_id": "ORD-103",
                "invoice_id": "INV-103",
                "amount": 150.0,
                "currency": "USD",
            }
            print(
                f"[{_now_str()}] GET {path:<26} -> 200 OK (paid amount=150.0, recon={recon_key})",
                flush=True,
            )
            self._send_json(200, payload)
            return

        if path == "/status/mismatch-currency":
            payload = {
                "status": "paid",
                "order_id": "ORD-104",
                "invoice_id": "INV-104",
                "amount": 150.0,
                "currency": "EUR",
            }
            print(
                f"[{_now_str()}] GET {path:<26} -> 200 OK (paid currency=EUR, recon={recon_key})",
                flush=True,
            )
            self._send_json(200, payload)
            return

        if path == "/status/gateway-503":
            payload = {
                "error": "Service Unavailable",
                "message": "Payment gateway temporarily unavailable",
            }
            print(
                f"[{_now_str()}] GET {path:<26} -> 503 Service Unavailable (Retry-After: 45, recon={recon_key})",
                flush=True,
            )
            self._send_json(503, payload, extra_headers={"Retry-After": "45"})
            return

        if path == "/status/timeout":
            print(
                f"[{_now_str()}] GET {path:<26} -> sleeping 10s to force client timeout (recon={recon_key})",
                flush=True,
            )
            time.sleep(10)
            self._send_json(200, {"status": "late_response"})
            return

        print(f"[{_now_str()}] GET {path:<26} -> 404 Not Found (recon={recon_key})", flush=True)
        self._send_json(
            404,
            {
                "status": "not_found",
                "error": "Unknown mock endpoint",
                "available_endpoints": [
                    "/status/paid-exact",
                    "/status/unpaid",
                    "/status/mismatch-amount",
                    "/status/mismatch-currency",
                    "/status/gateway-503",
                    "/status/timeout",
                ],
            },
        )


def run_server(host: str = HOST, port: int = PORT) -> None:
    server = ThreadingHTTPServer((host, port), MockPaymentGatewayHandler)
    print(f"[{_now_str()}] Mock Payment Gateway listening on http://{host}:{port}", flush=True)
    print("Endpoints:", flush=True)
    print(f"  GET http://{host}:{port}/status/paid-exact", flush=True)
    print(f"  GET http://{host}:{port}/status/unpaid", flush=True)
    print(f"  GET http://{host}:{port}/status/mismatch-amount", flush=True)
    print(f"  GET http://{host}:{port}/status/mismatch-currency", flush=True)
    print(f"  GET http://{host}:{port}/status/gateway-503  (Retry-After: 45)", flush=True)
    print(f"  GET http://{host}:{port}/status/timeout      (sleeps 10s)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print(f"\n[{_now_str()}] Shutting down Mock Payment Gateway...", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
