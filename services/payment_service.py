"""Payment service for processing transactions and managing receipts."""
from __future__ import annotations
import random
from uuid import uuid4
from decimal import Decimal
from services import db
from services.cart_service import recalc_taxes_and_totals, _q2d

# --- Receipt lifecycle helpers ------------------------------------------------

def open_receipt_if_needed(cart: list, active_receipt_id: int | None) -> int:
    """
    If no active receipt id, create one and (if cart present) persist items snapshot.
    Otherwise keep using the passed active id.
    """
    if active_receipt_id:
        return active_receipt_id

    rid = db.execute(
        "INSERT INTO receipts (receipt_uuid, status) VALUES (%s,'OPEN')",
        (str(uuid4()),)
    )
    if cart:
        # Persist current cart snapshot
        for it in cart:
            db.execute("""
                INSERT INTO receipt_items
                (receipt_id, product_id, qty, unit_price, line_discount, gst_amount, line_total)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
            """, (
                rid, it["product_id"], it["qty"],
                str(it["unit_price"]), str(it["discount"]),
                str(it["gst_amount"]), str(it["line_total"])
            ))
    return rid

def sync_totals_to_receipt(
    receipt_id: int, cart: list
) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """
    Recalculate from cart and update the receipt head.
    """
    sub, disc, tax, total = recalc_taxes_and_totals(cart)
    db.execute("""
        UPDATE receipts SET subtotal=%s, discount_total=%s,
        tax_total=%s, grand_total=%s
        WHERE receipt_id=%s
    """, (str(sub), str(disc), str(tax), str(total), receipt_id))
    return sub, disc, tax, total

def get_receipt_cart_preview(receipt_id: int) -> list[dict]:
    """
    A small preview for the Payment UI (SKU, name, qty, price, line totals).
    """
    return db.fetch_all("""
        SELECT p.sku, p.name, ri.qty, ri.unit_price, ri.line_discount, ri.gst_amount, ri.line_total
        FROM receipt_items ri
        JOIN products p ON p.product_id = ri.product_id
        WHERE ri.receipt_id=%s
        ORDER BY ri.item_id
    """, (receipt_id,))

# --- Payment flows ------------------------------------------------------------

def process_cash(receipt_id: int, amount_due: Decimal, tendered: Decimal) -> dict:
    """
    Record CASH with details JSON { tendered, change } and mark PAID.
    """
    if tendered < amount_due:
        raise ValueError("Insufficient cash tendered")

    change = _q2d(tendered - amount_due)

    # Store JSON details: tendered & change
    db.execute(
        "INSERT INTO payments (receipt_id, method, amount, details) "
        "VALUES (%s,'CASH',%s,JSON_OBJECT('tendered', %s, 'change', %s))",
        (receipt_id, str(amount_due), str(tendered), str(change))
    )

    db.execute("UPDATE receipts SET status='PAID' WHERE receipt_id=%s", (receipt_id,))
    _decrement_stock_for_receipt(receipt_id)
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) "
        "VALUES ('PAYMENT_CASH','cashier1', "
        "JSON_OBJECT('receipt_id', %s, 'amount', %s, 'tendered', %s, 'change', %s))",
        (receipt_id, str(amount_due), str(tendered), str(change))
    )
    return {"status": "APPROVED", "change": str(change)}

def process_card_or_upi(
    receipt_id: int, amount_due: Decimal, method: str
) -> dict:
    """
    Simulate approval (90% success).
    Store JSON details {approved: true/false}.
    On approval, mark PAID and reduce stock.
    """
    approved = random.choices([True, False], weights=[90, 10])[0]

    db.execute(
        "INSERT INTO payments (receipt_id, method, amount, details) "
        "VALUES (%s,%s,%s,JSON_OBJECT('approved', %s))",
        (receipt_id, method, str(amount_due), 'true' if approved else 'false')
    )

    if approved:
        db.execute("UPDATE receipts SET status='PAID' WHERE receipt_id=%s", (receipt_id,))
        _decrement_stock_for_receipt(receipt_id)

    db.execute(
        f"INSERT INTO audit_logs (action, user, meta) "
        f"VALUES ('PAYMENT_{method}','cashier1', "
        f"JSON_OBJECT('receipt_id', %s, 'approved', %s, 'amount', %s))",
        (receipt_id, 'true' if approved else 'false', str(amount_due))
    )
    return {"status": "APPROVED" if approved else "DECLINED"}

# --- Void ---------------------------------------------------------------------

def void_receipt(receipt_id: int) -> None:
    """
    Mark receipt VOID.
    (No stock changes because stock is only decremented on PAID.)
    """
    # If it was already PAID, we keep history and do not auto-restore stock here.
    db.execute("UPDATE receipts SET status='VOID' WHERE receipt_id=%s", (receipt_id,))
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) "
        "VALUES ('RECEIPT_VOID','cashier1', JSON_OBJECT('receipt_id', %s))",
        (receipt_id,)
    )

# --- Internals ----------------------------------------------------------------

def _decrement_stock_for_receipt(receipt_id: int) -> None:
    items = db.fetch_all(
        "SELECT product_id, qty FROM receipt_items WHERE receipt_id=%s",
        (receipt_id,)
    )
    for it in items:
        db.execute(
            "UPDATE products SET stock = stock - %s WHERE product_id=%s",
            (it["qty"], it["product_id"])
        )
