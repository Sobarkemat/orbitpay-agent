# OrbitPay Agent — guarded agent payments on Stellar

**Built for Stellar Hacks: Full Orbit (Dec 2026).**

AI agents got wallets in 2026. The missing piece is not signing — it is
*refusing*. OrbitPay is a payment agent for Indonesian freelancers, small
teams and families receiving money from abroad: you give it a plain
instruction in English or Indonesian, it parses the intent, runs
guardrails, estimates the fee, and only then signs on Stellar.

> `kirim 25 XLM ke G... buat gaji desember`
> `split 90 XLM to G..., G..., G... for payroll desember`
> `claim 15 XLM to G... for welcome bonus`

## What it does

| Feature | How |
|---|---|
| Natural-language intents (EN + ID) | Deterministic offline parser — no LLM key needed, output is a validated dataclass an LLM can also produce |
| Guardrails before signing | Policy limit (500 XLM), self-pay block, balance + reserve check, duplicate-memo warning, recipient cap, address validation. `BLOCK` never signs; `WARN` needs human confirmation |
| Atomic split payroll | Many payment operations in **one** Stellar transaction — everyone is paid or nobody is |
| Pay people without accounts | Claimable balances with a 30-day claim window and sender reclaim after expiry |
| Fee transparency | Live Horizon `fee_stats` estimate quoted before execution |
| Payment requests | SEP-0007 `web+stellar:pay?...` URIs any Stellar wallet can open |
| Safe retries | Network timeouts resubmit the *identical* envelope (same hash/sequence) — never a duplicate payment |

## Verified on Stellar testnet

Agent account: `GDAMR5LBCGFPPGLVJ47UUS6VOXV3OA4IK3FE3IBDVZWRKC26VXT3U5IP`

| Demo step | Transaction |
|---|---|
| Guarded payment, Indonesian instruction, memo `gaji desember` | [`8933ec67…582a`](https://stellar.expert/explorer/testnet/tx/8933ec679638c0b829c20c1563920b308e821dd12f0c8b95b24e91ff21ea582a) |
| Split payroll 90 XLM → 3 workers, 1 tx / 3 ops | [`20a52559…fbf2`](https://stellar.expert/explorer/testnet/tx/20a52559201305f150e39934d4b4ddebc84ceb1b5c771915948f93c8f0a78bf2) |
| Claimable balance to a non-existent account | [`712f79b9…0d08`](https://stellar.expert/explorer/testnet/tx/712f79b94fa4a8e99a784901759a81ae12966f2995da6ad8655dec6bfe6c0d08) |
| Newcomer claims it | [`57db8cf4…ea5`](https://stellar.expert/explorer/testnet/tx/57db8cf48ca030ba842b8456b4e9c4a82212309ae9a4ee7f6cbd1f2e14c45ea5) |

All four were re-verified against Horizon (`successful: true`).
Full console output: [`demo-output.txt`](demo-output.txt).

## How to run

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# 1) Full end-to-end testnet demo (creates + funds fresh accounts, real txs)
.venv/bin/python demo.py

# 2) Quote / pay from the CLI (key created by the demo, git-ignored)
.venv/bin/python -m orbitpay.cli quote "pay 25 XLM to G... for invoice 1042"
.venv/bin/python -m orbitpay.cli pay   "kirim 10 XLM ke G... buat kopi" --yes
.venv/bin/python -m orbitpay.cli balance
.venv/bin/python -m orbitpay.cli request G... 25 --memo "invoice 1042"

# 3) Web UI (quote-only; the browser never holds a secret)
.venv/bin/python web.py   # http://localhost:8765

# 4) Tests (13 unit tests, offline)
.venv/bin/python -m unittest discover -s tests -v
```

No environment variables or API keys are required. Secrets live only in
`.orbitpay-key` / `.demo-accounts.json` (mode 600, git-ignored) or the
`ORBITPAY_SECRET` environment variable, and are never printed.

## Who it is for

- **Freelancers & remote workers in Indonesia** paid from abroad who want
  an agent to handle routine payouts without handing it a blank cheque.
- **Small teams** running payroll: one atomic transaction, one memo,
  one explorer link for the books.
- **Families / newcomers**: receive money before they even have a funded
  Stellar account, via claimable balances.

## Honest scope

- Testnet only in this build; mainnet is a config change (Horizon URL +
  network passphrase) plus a real key-management story.
- The intent parser is rule-based (EN/ID). It is deliberately
  deterministic: money movement should not depend on a model's mood.
  An LLM front-end can emit the same `PaymentIntent` dataclass.
- Assets: XLM payments are executed; other asset codes parse and quote
  but execution currently settles in XLM.

## Layout

```
orbitpay/intent.py          EN/ID instruction -> PaymentIntent
orbitpay/guard.py           policy guardrails (BLOCK / WARN / OK)
orbitpay/stellar_client.py  Horizon client: pay, split, claimable, fees, SEP-7
orbitpay/agent.py           quote -> guard -> confirm -> execute loop
orbitpay/cli.py             command-line interface
demo.py                     one-command end-to-end testnet proof
web.py                      stdlib web UI (quote-only)
tests/                      13 offline unit tests
```

MIT licensed. Built during the Stellar Hacks: Full Orbit submission
window (14–29 Dec 2026) with AI assistance, disclosed here and in the
submission.
