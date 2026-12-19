"""Tiny stdlib web UI: quote an instruction, see guardrails + fee + SEP-7 URI.

Run: python web.py  ->  http://localhost:8765
Quote-only by design: the browser never holds a secret key.
"""
from __future__ import annotations

import html
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

from stellar_sdk import Keypair

from orbitpay.agent import OrbitPayAgent

PAGE = """<!doctype html><meta charset=utf-8><title>OrbitPay Agent</title>
<style>body{{font-family:system-ui;max-width:720px;margin:40px auto;padding:0 16px}}
input{{width:100%;padding:10px;font-size:16px}}button{{padding:10px 18px;margin-top:10px}}
pre{{background:#111;color:#7f7;padding:14px;overflow:auto}}.warn{{color:#b60}}.block{{color:#c00}}</style>
<h1>OrbitPay Agent</h1>
<p>Guarded agent payments on Stellar testnet. Type an instruction in English
or Indonesian — the agent parses it, runs guardrails, estimates the fee and
builds a SEP-7 payment request. Nothing is signed in the browser.</p>
<form method=post><input name=q placeholder="kirim 25 XLM ke G... buat gaji desember"
value="{q}"><button>Quote</button></form>{out}"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, body: str) -> None:
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(PAGE.format(q="", out=""))

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        q = parse_qs(self.rfile.read(length).decode()).get("q", [""])[0]
        try:
            secret = open(".orbitpay-key").read().strip() if os.path.exists(".orbitpay-key") else None
            agent = OrbitPayAgent(Keypair.from_secret(secret) if secret else Keypair.random())
            r = agent.quote(q)
            rows = "".join(
                f'<li class="{f.severity.lower()}">[{f.severity}] {html.escape(f.message)}</li>'
                for f in r.findings)
            out = (f"<h2>{r.status}</h2><ul>{rows}</ul>"
                   f"<p>Fee ~{r.fee['total_fee_xlm']:.7f} XLM</p>"
                   f"<pre>{html.escape(r.request_uri)}</pre>")
        except Exception as exc:  # show parse errors, never crash the demo
            out = f'<p class="block">{html.escape(str(exc))}</p>'
        self._send(PAGE.format(q=html.escape(q, quote=True), out=out))

    def log_message(self, *args):  # quiet
        pass


if __name__ == "__main__":
    print("OrbitPay web UI on http://localhost:8765")
    HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
