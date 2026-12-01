import concurrent.futures
from pathlib import Path
import tempfile
import unittest

from backend.payment import PAYMENT_SCHEMA, VerifiedPayment, apply_payment, create_order
from backend.store import account, initialize, open_store


class PaymentTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db_path = Path(directory.name) / "payment.db"
        initialize(self.db_path)
        with open_store(self.db_path) as db:
            db.executescript(PAYMENT_SCHEMA)
            create_order(db, "o1", "studio-a", "cs_a1", "starter")

    def test_pending_and_money_mismatch_cannot_credit(self):
        with open_store(self.db_path) as db:
            self.assertEqual("pending", apply_payment(db, VerifiedPayment("e1", "cs_a1", 1200, "USD", False)))
            self.assertEqual("payment_mismatch", apply_payment(db, VerifiedPayment("e2", "cs_a1", 1200, "CNY", True)))
            self.assertEqual("unknown_checkout", apply_payment(db, VerifiedPayment("e3", "cs_b1", 1200, "USD", True)))
            self.assertEqual(20, account(db, "studio-a"))

    def test_event_and_order_dedupe_are_distinct(self):
        def apply(number):
            with open_store(self.db_path) as db:
                event_id = "same-event" if number < 10 else "second-event"
                return apply_payment(db, VerifiedPayment(event_id, "cs_a1", 1200, "USD", True))
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
            results = list(executor.map(apply, range(20)))
        self.assertCountEqual(results, ["credited", "order_replay"] + ["event_replay"] * 18)
        with open_store(self.db_path) as db:
            self.assertEqual(60, account(db, "studio-a"))
            self.assertEqual(20, account(db, "studio-b"))
            self.assertEqual(1, db.execute("SELECT count(*) FROM payment_credits").fetchone()[0])
            self.assertEqual(60, db.execute("SELECT sum(delta) FROM ledger WHERE owner='studio-a'").fetchone()[0])


if __name__ == "__main__":
    unittest.main()
