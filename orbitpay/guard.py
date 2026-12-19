"""Guardrails that run before any signature.

An agent that can move money must refuse first and explain why.
Every check returns a finding; severity BLOCK stops execution,
WARN requires the human to confirm, OK is informational.
"""
from __future__ import annotations

from dataclasses import dataclass

from stellar_sdk import StrKey

from .intent import PaymentIntent

# Agent policy defaults (overridable by the operator, never by the prompt)
MAX_SINGLE_XLM = 500.0
MAX_RECIPIENTS = 20
MIN_RESERVE_XLM = 2.0  # keep the source account alive after paying


@dataclass
class Finding:
    severity: str  # BLOCK | WARN | OK
    code: str
    message: str


def check_intent(intent: PaymentIntent, source_public: str,
                 source_balance_xlm: float | None = None,
                 recent_memos: set[str] | None = None) -> list[Finding]:
    findings: list[Finding] = []

    for dest in intent.destinations:
        if not StrKey.is_valid_ed25519_public_key(dest):
            findings.append(Finding("BLOCK", "bad_address",
                                    f"{dest[:8]}... is not a valid Stellar account"))
        if dest == source_public:
            findings.append(Finding("BLOCK", "self_pay",
                                    "destination is the agent's own account"))

    if len(intent.destinations) > MAX_RECIPIENTS:
        findings.append(Finding("BLOCK", "too_many",
                                f"{len(intent.destinations)} recipients exceeds policy max {MAX_RECIPIENTS}"))

    total = intent.amount if intent.kind == "split" else intent.amount * len(intent.destinations)
    if intent.asset_code == "XLM" and total > MAX_SINGLE_XLM:
        findings.append(Finding("BLOCK", "over_limit",
                                f"total {total:g} XLM exceeds agent policy limit {MAX_SINGLE_XLM:g} XLM"))

    if source_balance_xlm is not None and intent.asset_code == "XLM":
        if total + MIN_RESERVE_XLM > source_balance_xlm:
            findings.append(Finding("BLOCK", "insufficient",
                                    f"needs {total:g} XLM + {MIN_RESERVE_XLM:g} reserve, "
                                    f"balance is {source_balance_xlm:g} XLM"))
        elif total > source_balance_xlm * 0.5:
            findings.append(Finding("WARN", "large_share",
                                    "payment is more than half the agent balance"))

    if not intent.memo:
        findings.append(Finding("WARN", "no_memo",
                                "no memo — recipient may not know what this payment is for"))
    elif recent_memos and intent.memo in recent_memos:
        findings.append(Finding("WARN", "possible_duplicate",
                                f"memo '{intent.memo}' was used in a recent payment — possible duplicate"))

    if not findings:
        findings.append(Finding("OK", "clean", "all guardrail checks passed"))
    return findings


def verdict(findings: list[Finding]) -> str:
    if any(f.severity == "BLOCK" for f in findings):
        return "BLOCK"
    if any(f.severity == "WARN" for f in findings):
        return "CONFIRM"
    return "ALLOW"
