"""The agent loop: instruction -> intent -> guardrails -> (confirm) -> Stellar."""
from __future__ import annotations

from dataclasses import dataclass

from stellar_sdk import Keypair

from .guard import check_intent, verdict
from .intent import PaymentIntent, parse_intent
from .stellar_client import OrbitPayClient, sep7_payment_uri


@dataclass
class AgentResult:
    status: str  # executed | blocked | needs_confirmation | quoted
    intent: PaymentIntent
    findings: list
    fee: dict
    tx: dict | None = None
    request_uri: str = ""


class OrbitPayAgent:
    def __init__(self, signer: Keypair, client: OrbitPayClient | None = None):
        self.signer = signer
        self.client = client or OrbitPayClient()

    @property
    def public_key(self) -> str:
        return self.signer.public_key

    def quote(self, instruction: str) -> AgentResult:
        intent = parse_intent(instruction)
        balance = None
        memos: set[str] = set()
        if self.client.account_exists(self.public_key):
            balance = self.client.xlm_balance(self.public_key)
            memos = self.client.recent_memos(self.public_key)
        findings = check_intent(intent, self.public_key, balance, memos)
        ops = len(intent.destinations) if intent.kind == "split" else 1
        fee = self.client.fee_estimate(ops)
        uri = sep7_payment_uri(intent.destinations[0], intent.per_recipient(),
                               intent.memo, intent.asset_code)
        status = {"BLOCK": "blocked", "CONFIRM": "needs_confirmation",
                  "ALLOW": "quoted"}[verdict(findings)]
        return AgentResult(status, intent, findings, fee, request_uri=uri)

    def execute(self, instruction: str, confirmed: bool = False) -> AgentResult:
        result = self.quote(instruction)
        if result.status == "blocked":
            return result
        if result.status == "needs_confirmation" and not confirmed:
            return result
        intent = result.intent
        if intent.kind == "split":
            tx = self.client.split_pay(self.signer, intent.destinations,
                                       intent.amount, intent.memo)
        elif intent.kind == "claimable":
            tx = self.client.claimable_pay(self.signer, intent.destinations[0],
                                           intent.amount, intent.memo)
        else:
            tx = self.client.pay(self.signer, intent.destinations[0],
                                 intent.amount, memo=intent.memo)
        result.tx = tx
        result.status = "executed"
        return result
