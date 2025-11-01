import random
from decimal import Decimal
from uuid import uuid4
from services import db
from services.cart_service import recalc_taxes_and_totals, _q2d

def open_receipt_if_needed(cart: list, active_receipt_id: int | None):
    if active_receipt_id:
        return active_receipt_id
    # create receipt shell
    rid = db.execute(
        "INSERT INTO receipts (receipt_uuid, status) VALUES (%s,'OPEN')",
        (str(uuid4()),)
    )
    # insert items
    if cart:
        for it in cart:
            db.execute("""
                INSERT INTO receipt_items (receipt_id, product_id, qty, unit_price, line_discount, gst_amount, line_total)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
            """, (rid, it["product_id"], it["qty"], str(it["unit_price"]), str(it["discount"]), str(it["gst_amount"]), str(it["line_total"])))
    return rid

def sync_totals_to_receipt(receipt_id: int, cart: list):
    sub, disc, tax, total = recalc_taxes_and_totals(cart)
    db.execute("""
       UPDATE receipts SET subtotal=%s, discount_total=%s, tax_total=%s, grand_total=%s
       WHERE receipt_id=%s
    """, (str(sub), str(disc), str(tax), str(total), receipt_id))
    return sub, disc, tax, total

def process_cash(receipt_id: int, amount_due: Decimal, tendered: Decimal):
    if tendered < amount_due:
        raise ValueError("Insufficient cash tendered")
    change = _q2d(tendered - amount_due)
    db.execute(
        "INSERT INTO payments (receipt_id, method, amount, details) VALUES (%s,'CASH',%s,JSON_OBJECT('tendered', %s, 'change', %s))",
        (receipt_id, str(amount_due), str(tendered), str(change))
    )
    db.execute("UPDATE receipts SET status='PAID' WHERE receipt_id=%s", (receipt_id,))
    # reduce stock
    _decrement_stock_for_receipt(receipt_id)
    db.execute("INSERT INTO audit_logs (action, user, meta) VALUES ('PAYMENT_CASH','cashier1', JSON_OBJECT('receipt_id', %s))", (receipt_id,))
    return {"status":"APPROVED","change":str(change)}

def process_card_or_upi(receipt_id: int, amount_due: Decimal, method: str):
    approved = random.choices([True, False], weights=[90,10])[0]
    db.execute(
        "INSERT INTO payments (receipt_id, method, amount, details) VALUES (%s,%s,%s,JSON_OBJECT('approved', %s))",
        (receipt_id, method, str(amount_due), 'true' if approved else 'false')
    )
    if approved:
        db.execute("UPDATE receipts SET status='PAID' WHERE receipt_id=%s", (receipt_id,))
        _decrement_stock_for_receipt(receipt_id)
    db.execute("INSERT INTO audit_logs (action, user, meta) VALUES ('PAYMENT_"+method+"','cashier1', JSON_OBJECT('receipt_id', %s, 'approved', %s))", (receipt_id, 'true' if approved else 'false'))
    return {"status": "APPROVED" if approved else "DECLINED"}

def _decrement_stock_for_receipt(receipt_id: int):
    items = db.fetch_all("SELECT product_id, qty FROM receipt_items WHERE receipt_id=%s", (receipt_id,))
    for it in items:
        db.execute("UPDATE products SET stock = stock - %s WHERE product_id=%s", (it["qty"], it["product_id"]))
