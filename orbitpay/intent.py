"""Natural-language payment intent parsing (offline, deterministic).

Understands English and Indonesian phrasing, e.g.:
  "pay 25 XLM to GABC... for invoice 1042"
  "kirim 10,5 XLM ke GABC... buat gaji desember"
  "split 90 XLM to GAAA..., GBBB..., GCCC... for payroll"
No LLM or API key is required; an LLM can be layered on top later
because the output is a plain, validated dataclass.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Stellar public keys: G + 55 base32 chars
ACCOUNT_RE = re.compile(r"\bG[A-Z2-7]{55}\b")
AMOUNT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(XLM|USDC|EURC)?", re.IGNORECASE)
MEMO_RE = re.compile(r"\b(?:for|buat|untuk|memo)\s+(.+)$", re.IGNORECASE)
SPLIT_WORDS = ("split", "bagi", "payroll", "gaji bersama")


@dataclass
class PaymentIntent:
    kind: str  # "pay" | "split" | "claimable"
    amount: float
    asset_code: str
    destinations: list[str]
    memo: str = ""
    raw: str = field(default="", repr=False)

    def per_recipient(self) -> float:
        if self.kind == "split" and self.destinations:
            return round(self.amount / len(self.destinations), 7)
        return self.amount


def parse_intent(text: str) -> PaymentIntent:
    raw = text.strip()
    if not raw:
        raise ValueError("empty instruction")
    destinations = ACCOUNT_RE.findall(raw.upper())
    # De-duplicate, keep order
    destinations = list(dict.fromkeys(destinations))
    if not destinations:
        raise ValueError("no Stellar account (G...) found in instruction")

    # Amount: first number that is not part of an account key
    scrubbed = ACCOUNT_RE.sub(" ", raw.upper())
    m = AMOUNT_RE.search(scrubbed)
    if not m:
        raise ValueError("no amount found in instruction")
    amount = float(m.group(1).replace(",", "."))
    if amount <= 0:
        raise ValueError("amount must be positive")
    asset = (m.group(2) or "XLM").upper()

    memo = ""
    mm = MEMO_RE.search(raw)
    if mm:
        memo = ACCOUNT_RE.sub("", mm.group(1)).strip(" ,")[:28]  # Stellar memo_text limit

    low = raw.lower()
    if any(w in low for w in SPLIT_WORDS) or len(destinations) > 1:
        kind = "split"
    elif "claim" in low or "klaim" in low:
        kind = "claimable"
    else:
        kind = "pay"
    return PaymentIntent(kind=kind, amount=amount, asset_code=asset,
                         destinations=destinations, memo=memo, raw=raw)
