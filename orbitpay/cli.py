"""CLI: python -m orbitpay.cli quote|pay|balance|request ..."""
from __future__ import annotations

import argparse
import json
import os
import sys

from stellar_sdk import Keypair

from .agent import OrbitPayAgent
from .stellar_client import OrbitPayClient, sep7_payment_uri


def load_signer() -> Keypair:
    secret = os.environ.get("ORBITPAY_SECRET", "")
    if not secret and os.path.exists(".orbitpay-key"):
        secret = open(".orbitpay-key").read().strip()
    if not secret:
        sys.exit("Set ORBITPAY_SECRET or run demo.py first (creates .orbitpay-key, git-ignored).")
    return Keypair.from_secret(secret)


def show(result) -> None:
    i = result.intent
    print(f"Intent : {i.kind} {i.amount:g} {i.asset_code} -> "
          f"{len(i.destinations)} recipient(s), memo={i.memo!r}")
    for f in result.findings:
        print(f"  [{f.severity}] {f.message}")
    print(f"Fee    : ~{result.fee['total_fee_xlm']:.7f} XLM "
          f"({result.fee['operations']} operation(s))")
    print(f"Status : {result.status}")
    if result.tx:
        print(f"Tx     : {result.tx['hash']}\nExplorer: {result.tx['explorer']}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="orbitpay", description="Guarded agent payments on Stellar testnet")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("quote", "pay"):
        s = sub.add_parser(name)
        s.add_argument("instruction", help='e.g. "pay 25 XLM to G... for invoice 1042"')
        if name == "pay":
            s.add_argument("--yes", action="store_true", help="confirm WARN findings")
    sub.add_parser("balance")
    r = sub.add_parser("request")
    r.add_argument("destination"); r.add_argument("amount", type=float)
    r.add_argument("--memo", default="")
    args = p.parse_args(argv)

    if args.cmd == "request":
        print(sep7_payment_uri(args.destination, args.amount, args.memo))
        return 0
    signer = load_signer()
    if args.cmd == "balance":
        client = OrbitPayClient()
        print(json.dumps(client.balances(signer.public_key), indent=2))
        return 0
    agent = OrbitPayAgent(signer)
    result = (agent.quote(args.instruction) if args.cmd == "quote"
              else agent.execute(args.instruction, confirmed=args.yes))
    show(result)
    return 0 if result.status != "blocked" else 2


if __name__ == "__main__":
    raise SystemExit(main())
