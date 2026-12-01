"""Fulfilment boundary for verified payment evidence. No external calls in this module."""
from dataclasses import dataclass

from .store import atomic

# Order prices and units are captured at order creation, before opening checkout.
CATALOG = {"starter": (1200, "USD", 40), "team": (2800, "USD", 100)}

PAYMENT_SCHEMA = """
CREATE TABLE IF NOT EXISTS payment_orders (
    id TEXT PRIMARY KEY,
    owner TEXT NOT NULL REFERENCES accounts(owner),
    checkout_id TEXT NOT NULL UNIQUE,
    amount_minor INTEGER NOT NULL,
    currency TEXT NOT NULL,
    units INTEGER NOT NULL,
    paid INTEGER NOT NULL DEFAULT 0 CHECK(paid IN (0, 1))
);
CREATE TABLE IF NOT EXISTS payment_events (
    id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES payment_orders(id)
);
CREATE TABLE IF NOT EXISTS payment_credits (
    order_id TEXT PRIMARY KEY REFERENCES payment_orders(id),
    owner TEXT NOT NULL REFERENCES accounts(owner),
    units INTEGER NOT NULL
);
"""


@dataclass(frozen=True)
class VerifiedPayment:
    """Only construct after signature checks and trusted provider object retrieval."""
    event_id: str
    checkout_id: str
    amount_minor: int
    currency: str
    paid: bool


def create_order(db, order_id, owner, checkout_id, plan):
    amount, currency, units = CATALOG[plan]
    with atomic(db):
        db.execute("""INSERT INTO payment_orders (id, owner, checkout_id, amount_minor, currency, units)
                      VALUES (?, ?, ?, ?, ?, ?)""",
                   (order_id, owner, checkout_id, amount, currency, units))


def apply_payment(db, payment):
    if not payment.paid:
        return "pending"
    with atomic(db):
        order = db.execute("SELECT * FROM payment_orders WHERE checkout_id=?",
                           (payment.checkout_id,)).fetchone()
        if not order:
            return "unknown_checkout"
        if (order["amount_minor"], order["currency"]) != (payment.amount_minor, payment.currency):
            return "payment_mismatch"
        prior = db.execute("SELECT order_id FROM payment_events WHERE id=?",
                           (payment.event_id,)).fetchone()
        if prior is not None:
            return "event_replay" if prior["order_id"] == order["id"] else "event_conflict"
        db.execute("INSERT INTO payment_events VALUES(?, ?)", (payment.event_id, order["id"]))
        if order["paid"]:
            return "order_replay"
        db.execute("UPDATE payment_orders SET paid=1 WHERE id=?", (order["id"],))
        db.execute("INSERT INTO payment_credits VALUES(?, ?, ?)",
                   (order["id"], order["owner"], order["units"]))
        db.execute("UPDATE accounts SET available=available+? WHERE owner=?",
                   (order["units"], order["owner"]))
        db.execute("INSERT INTO ledger(owner, event, delta) VALUES(?, ?, ?)",
                   (order["owner"], "purchase:" + order["id"], order["units"]))
        return "credited"
