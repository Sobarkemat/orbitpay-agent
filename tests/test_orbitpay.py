import unittest

from stellar_sdk import Keypair

from orbitpay.guard import check_intent, verdict
from orbitpay.intent import parse_intent
from orbitpay.stellar_client import sep7_payment_uri

A = Keypair.random().public_key
B = Keypair.random().public_key
C = Keypair.random().public_key
SRC = Keypair.random().public_key


class TestIntent(unittest.TestCase):
    def test_english_pay(self):
        i = parse_intent(f"pay 25 XLM to {A} for invoice 1042")
        self.assertEqual((i.kind, i.amount, i.memo), ("pay", 25.0, "invoice 1042"))

    def test_indonesian_pay_comma_decimal(self):
        i = parse_intent(f"kirim 10,5 XLM ke {A} buat gaji desember")
        self.assertEqual(i.amount, 10.5)
        self.assertEqual(i.memo, "gaji desember")

    def test_split(self):
        i = parse_intent(f"split 90 XLM to {A}, {B}, {C} for payroll")
        self.assertEqual(i.kind, "split")
        self.assertEqual(i.per_recipient(), 30.0)

    def test_claimable(self):
        i = parse_intent(f"claim 15 XLM to {A} for welcome bonus")
        self.assertEqual(i.kind, "claimable")

    def test_no_account_rejected(self):
        with self.assertRaises(ValueError):
            parse_intent("pay 25 XLM to Budi")

    def test_memo_truncated_to_28(self):
        i = parse_intent(f"pay 1 XLM to {A} for {'x' * 60}")
        self.assertLessEqual(len(i.memo), 28)


class TestGuard(unittest.TestCase):
    def test_over_limit_blocks(self):
        i = parse_intent(f"pay 99999 XLM to {A} for everything")
        self.assertEqual(verdict(check_intent(i, SRC, 100000.0)), "BLOCK")

    def test_self_pay_blocks(self):
        i = parse_intent(f"pay 1 XLM to {SRC} for loop")
        self.assertEqual(verdict(check_intent(i, SRC, 100.0)), "BLOCK")

    def test_insufficient_blocks(self):
        i = parse_intent(f"pay 50 XLM to {A} for rent")
        self.assertEqual(verdict(check_intent(i, SRC, 10.0)), "BLOCK")

    def test_no_memo_warns(self):
        i = parse_intent(f"pay 5 XLM to {A}")
        self.assertEqual(verdict(check_intent(i, SRC, 100.0)), "CONFIRM")

    def test_duplicate_memo_warns(self):
        i = parse_intent(f"pay 5 XLM to {A} for gaji desember")
        f = check_intent(i, SRC, 100.0, recent_memos={"gaji desember"})
        self.assertEqual(verdict(f), "CONFIRM")

    def test_clean_allows(self):
        i = parse_intent(f"pay 5 XLM to {A} for kopi")
        self.assertEqual(verdict(check_intent(i, SRC, 1000.0)), "ALLOW")


class TestSep7(unittest.TestCase):
    def test_uri(self):
        uri = sep7_payment_uri(A, 25, "invoice 1042")
        self.assertTrue(uri.startswith("web+stellar:pay?"))
        self.assertIn("destination=" + A, uri)
        self.assertIn("memo_type=MEMO_TEXT", uri)


if __name__ == "__main__":
    unittest.main()
