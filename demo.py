"""End-to-end testnet demo — one command, real transactions.

Creates fresh testnet accounts, funds them with Friendbot, then runs:
  1. a guarded single payment (natural-language instruction, Indonesian)
  2. an atomic split payroll (3 recipients, 1 transaction)
  3. a claimable-balance payment to a brand-new account + the claim
  4. a blocked over-limit payment (guardrails refuse to sign)
Prints every transaction hash with its explorer link.
"""
from __future__ import annotations

import json
import os
import time

from stellar_sdk import Keypair

from orbitpay.agent import OrbitPayAgent
from orbitpay.stellar_client import OrbitPayClient


def wait_account(client: OrbitPayClient, public_key: str) -> None:
    for _ in range(30):
        if client.account_exists(public_key):
            return
        time.sleep(2)
    raise RuntimeError(f"account {public_key} never appeared")


def main() -> None:
    client = OrbitPayClient()
    # Reuse local testnet accounts across runs (git-ignored); create on first run.
    if os.path.exists(".demo-accounts.json"):
        saved = json.load(open(".demo-accounts.json"))
        agent_kp = Keypair.from_secret(saved["agent"])
        workers = [Keypair.from_secret(s) for s in saved["workers"]]
        newcomer = Keypair.from_secret(saved["newcomer"])
    else:
        agent_kp = Keypair.random()
        workers = [Keypair.random() for _ in range(3)]
        newcomer = Keypair.random()  # never funded: receives via claimable balance
        with open(".demo-accounts.json", "w") as fh:
            json.dump({"agent": agent_kp.secret,
                       "workers": [w.secret for w in workers],
                       "newcomer": newcomer.secret}, fh)
        os.chmod(".demo-accounts.json", 0o600)

    print("Funding accounts via Friendbot if needed (testnet)...")
    for kp in [agent_kp, *workers]:
        if not client.account_exists(kp.public_key):
            client.fund_with_friendbot(kp.public_key)
            wait_account(client, kp.public_key)
    print(f"Agent account : {agent_kp.public_key}")
    print(f"Balance       : {client.xlm_balance(agent_kp.public_key):g} XLM\n")

    with open(".orbitpay-key", "w") as fh:
        fh.write(agent_kp.secret)
    os.chmod(".orbitpay-key", 0o600)

    agent = OrbitPayAgent(agent_kp, client)

    print("1) Guarded payment from an Indonesian instruction")
    r = agent.execute(f"kirim 25 XLM ke {workers[0].public_key} buat gaji desember",
                      confirmed=True)
    print(f"   status={r.status} tx={r.tx['hash']}\n   {r.tx['explorer']}\n")

    print("2) Atomic split payroll: 90 XLM to 3 workers, one transaction")
    dests = ", ".join(w.public_key for w in workers)
    r = agent.execute(f"split 90 XLM to {dests} for payroll desember", confirmed=True)
    print(f"   status={r.status} each={r.tx['each_xlm']:g} XLM tx={r.tx['hash']}")
    print(f"   {r.tx['explorer']}\n")

    print("3) Claimable payment to an account that does not exist yet")
    r = agent.execute(f"claim 15 XLM to {newcomer.public_key} for welcome bonus",
                      confirmed=True)
    print(f"   status={r.status} tx={r.tx['hash']}\n   {r.tx['explorer']}")
    client.fund_with_friendbot(newcomer.public_key)
    wait_account(client, newcomer.public_key)
    balances = client.claimable_balances_for(newcomer.public_key)
    if balances:
        claim = client.claim(newcomer, balances[0]["id"])
        print(f"   newcomer claimed it: tx={claim['hash']}\n   {claim['explorer']}\n")

    print("4) Guardrails refuse an over-limit instruction (no signature)")
    r = agent.execute(f"pay 99999 XLM to {workers[0].public_key} for everything")
    print(f"   status={r.status}")
    for f in r.findings:
        print(f"   [{f.severity}] {f.message}")

    print(f"\nFinal agent balance: {client.xlm_balance(agent_kp.public_key):g} XLM")
    print("Demo complete — all transactions are on Stellar testnet.")


if __name__ == "__main__":
    main()
