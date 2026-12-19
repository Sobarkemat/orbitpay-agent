# AGENTS.md — for judges and AI reviewers

Setup: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
Demo (real testnet transactions): `.venv/bin/python demo.py`
Tests: `.venv/bin/python -m unittest discover -s tests -v`
Web UI: `.venv/bin/python web.py` then http://localhost:8765

No secrets or API keys are needed. The demo creates fresh testnet
accounts, funds them via Friendbot, and prints transaction hashes.
Local key files (`.orbitpay-key`, `.demo-accounts.json`) are git-ignored
and must never be committed or printed.
