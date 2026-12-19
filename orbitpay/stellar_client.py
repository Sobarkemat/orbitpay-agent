"""Stellar testnet client: balances, fees, payments, splits, claimables.

Everything here talks to the public Horizon testnet. Secrets are only
ever read from the environment / a local git-ignored file and are never
printed.
"""
from __future__ import annotations

import time
import urllib.parse
import urllib.request
import json

from stellar_sdk import (Asset, Claimant, ClaimPredicate, Keypair, Network,
                         Server, TransactionBuilder)
from stellar_sdk.client.requests_client import RequestsClient
from stellar_sdk.exceptions import ConnectionError as StellarConnectionError
from stellar_sdk.exceptions import NotFoundError

HORIZON_TESTNET = "https://horizon-testnet.stellar.org"
FRIENDBOT = "https://friendbot.stellar.org"
EXPLORER = "https://stellar.expert/explorer/testnet/tx/"


class OrbitPayClient:
    def __init__(self, horizon_url: str = HORIZON_TESTNET):
        self.server = Server(horizon_url, client=RequestsClient(
            request_timeout=30, post_timeout=90, num_retries=2))
        self.passphrase = Network.TESTNET_NETWORK_PASSPHRASE

    # -- accounts ---------------------------------------------------------
    def fund_with_friendbot(self, public_key: str) -> bool:
        url = f"{FRIENDBOT}/?addr={urllib.parse.quote(public_key)}"
        for _ in range(3):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "OrbitPayAgent/1.0"})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    if resp.status == 200:
                        return True
            except Exception:
                if self.account_exists(public_key):
                    return True
                time.sleep(3)
        return self.account_exists(public_key)

    def account_exists(self, public_key: str) -> bool:
        try:
            self.server.accounts().account_id(public_key).call()
            return True
        except NotFoundError:
            return False

    def balances(self, public_key: str) -> list[dict]:
        acct = self.server.accounts().account_id(public_key).call()
        return acct["balances"]

    def xlm_balance(self, public_key: str) -> float:
        for b in self.balances(public_key):
            if b["asset_type"] == "native":
                return float(b["balance"])
        return 0.0

    def recent_memos(self, public_key: str, limit: int = 20) -> set[str]:
        txs = (self.server.transactions().for_account(public_key)
               .order(desc=True).limit(limit).call())
        return {t["memo"] for t in txs["_embedded"]["records"] if t.get("memo")}

    # -- fees -------------------------------------------------------------
    def fee_estimate(self, operations: int = 1) -> dict:
        stats = self.server.fee_stats().call()
        base = int(stats["fee_charged"]["mode"])
        return {"base_fee_stroops": base, "operations": operations,
                "total_fee_xlm": base * operations / 10_000_000}

    # -- payments ---------------------------------------------------------
    def _submit(self, builder: TransactionBuilder, signer: Keypair) -> dict:
        tx = builder.set_timeout(300).build()
        tx.sign(signer)
        # Resubmitting the identical envelope is safe (same hash/sequence),
        # so retry on network timeouts instead of building a new payment.
        resp = None
        for attempt in range(4):
            try:
                resp = self.server.submit_transaction(tx)
                break
            except StellarConnectionError:
                try:
                    resp = self.server.transactions().transaction(tx.hash_hex()).call()
                    break
                except Exception:
                    if attempt == 3:
                        raise
                    time.sleep(5)
        return {"hash": resp["hash"], "ledger": resp["ledger"],
                "explorer": EXPLORER + resp["hash"]}

    def pay(self, signer: Keypair, destination: str, amount: float,
            asset: Asset = Asset.native(), memo: str = "") -> dict:
        src = self.server.load_account(signer.public_key)
        builder = TransactionBuilder(src, self.passphrase, base_fee=100)
        if memo:
            builder.add_text_memo(memo[:28])
        builder.append_payment_op(destination, asset, f"{amount:.7f}")
        return self._submit(builder, signer)

    def split_pay(self, signer: Keypair, destinations: list[str],
                  total_amount: float, memo: str = "") -> dict:
        """One transaction, many payment operations — atomic payroll."""
        each = round(total_amount / len(destinations), 7)
        src = self.server.load_account(signer.public_key)
        builder = TransactionBuilder(src, self.passphrase, base_fee=100)
        if memo:
            builder.add_text_memo(memo[:28])
        for dest in destinations:
            builder.append_payment_op(dest, Asset.native(), f"{each:.7f}")
        result = self._submit(builder, signer)
        result.update({"recipients": len(destinations), "each_xlm": each})
        return result

    def claimable_pay(self, signer: Keypair, destination: str, amount: float,
                      memo: str = "", claimable_days: int = 30) -> dict:
        """Pay someone whose account may not exist yet.

        The funds sit in a claimable balance only the destination can
        claim; after the window the sender can reclaim them.
        """
        deadline = int(time.time()) + claimable_days * 86400
        claimant = Claimant(destination, ClaimPredicate.predicate_before_absolute_time(deadline))
        reclaim = Claimant(signer.public_key,
                           ClaimPredicate.predicate_not(
                               ClaimPredicate.predicate_before_absolute_time(deadline)))
        src = self.server.load_account(signer.public_key)
        builder = TransactionBuilder(src, self.passphrase, base_fee=100)
        if memo:
            builder.add_text_memo(memo[:28])
        builder.append_create_claimable_balance_op(
            Asset.native(), f"{amount:.7f}", [claimant, reclaim])
        return self._submit(builder, signer)

    def claim(self, signer: Keypair, balance_id: str) -> dict:
        src = self.server.load_account(signer.public_key)
        builder = TransactionBuilder(src, self.passphrase, base_fee=100)
        builder.append_claim_claimable_balance_op(balance_id)
        return self._submit(builder, signer)

    def claimable_balances_for(self, public_key: str) -> list[dict]:
        resp = self.server.claimable_balances().for_claimant(public_key).call()
        return resp["_embedded"]["records"]


def sep7_payment_uri(destination: str, amount: float, memo: str = "",
                     asset_code: str = "XLM") -> str:
    """SEP-0007 payment request URI any Stellar wallet can open."""
    params = {"destination": destination, "amount": f"{amount:.7f}"}
    if asset_code != "XLM":
        params["asset_code"] = asset_code
    if memo:
        params["memo"] = memo[:28]
        params["memo_type"] = "MEMO_TEXT"
    return "web+stellar:pay?" + urllib.parse.urlencode(params)
