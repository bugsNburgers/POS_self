"""Returns and exchanges service.

Contains helpers to create a return and perform an exchange against an
original receipt. Pure logic changes are avoided here; only lint-safe
refactors (docstrings, import order, wrapping) are applied.
"""

from uuid import uuid4
from decimal import Decimal
from services import db
from services.cart_service import _q2d, recalc_taxes_and_totals, find_product_by_sku

def create_return(receipt_id: int, items: list[dict], note: str = ""):
    """Create a return for a subset of items from an original receipt.

    Example items: [{"sku": "SKU1003", "qty": 1}]
    Validates against original receipt, increments stock, and writes return rows.
    """
    # load original receipt items
    ori_items = db.fetch_all("""
        SELECT p.product_id, p.sku, p.name, ri.qty, ri.unit_price
        FROM receipt_items ri
        JOIN products p ON p.product_id = ri.product_id
        WHERE ri.receipt_id=%s
    """, (receipt_id,))
    if not ori_items:
        raise ValueError("Original receipt has no items or does not exist")

    sku_map = {o["sku"]: o for o in ori_items}

    # validate and compute refund
    refund_total = Decimal("0.00")
    return_rows = []
    for req in items:
        sku = req["sku"]
        qty = int(req["qty"])
        if sku not in sku_map:
            raise ValueError(f"SKU {sku} not in original receipt")
        if qty <= 0 or qty > sku_map[sku]["qty"]:
            raise ValueError(f"Invalid qty for {sku}")
        unit_price = Decimal(str(sku_map[sku]["unit_price"]))
        refund = unit_price * qty
        refund_total += refund
        return_rows.append((sku_map[sku]["product_id"], qty, unit_price, refund))

    rid = db.execute(
        "INSERT INTO returns (original_receipt_id, refund_total, note) VALUES (%s,%s,%s)",
        (receipt_id, str(refund_total), note),
    )

    # insert items
    for (pid, qty, unit_price, refund) in return_rows:
        db.execute(
            """
            INSERT INTO return_items (return_id, product_id, qty, unit_price, refund_amount)
            VALUES (%s,%s,%s,%s,%s)
            """,
            (rid, pid, qty, str(unit_price), str(refund)),
        )
        # increment stock
        db.execute(
            "UPDATE products SET stock = stock + %s WHERE product_id=%s",
            (qty, pid),
        )

    db.execute(
        """
        INSERT INTO audit_logs (action, user, meta)
        VALUES (
            'RETURN_CREATED',
            'cashier1',
            JSON_OBJECT('return_id', %s, 'original_receipt_id', %s)
        )
        """,
        (rid, receipt_id),
    )
    return {"return_id": rid, "refund_total": str(refund_total)}

def exchange_items(
    original_receipt_id: int,
    return_items_req: list[dict],
    new_items_req: list[dict],
):  # pylint: disable=too-many-locals
    """Perform an exchange by creating a return and a new receipt.

    Args:
        original_receipt_id: ID of the original receipt.
        return_items_req: list of dicts like {sku, qty} to return.
        new_items_req: list of dicts like {sku, qty} to buy anew.

    Returns:
        dict with keys: return_id, new_receipt_id, delta_due, summary.
    """
    # 1) create return
    ret = create_return(original_receipt_id, return_items_req, note="Exchange return")
    return_id = ret["return_id"]
    refund_total = Decimal(ret["refund_total"])

    # 2) create new receipt with new items
    new_receipt_id = db.execute(
        "INSERT INTO receipts (receipt_uuid, status) VALUES (%s,'OPEN')",
        (str(uuid4()),),
    )
    # build a temporary cart for pricing
    temp_cart = []
    for req in new_items_req:
        prod = find_product_by_sku(req["sku"])
        if not prod:
            raise ValueError(f"SKU {req['sku']} not found")
        qty = int(req["qty"])
        unit = _q2d(prod["price"])
        base = _q2d(unit * qty)
        temp_cart.append(
            {
                "sku": prod["sku"],
                "product_id": prod["product_id"],
                "name": prod["name"],
                "qty": qty,
                "unit_price": unit,
                "discount": _q2d(0),
                "gst_amount": _q2d(0),
                "line_total": base,
            }
        )

    sub, disc, tax, total = recalc_taxes_and_totals(temp_cart)
    # persist new receipt items
    for it in temp_cart:
        db.execute(
            """
            INSERT INTO receipt_items (
                receipt_id, product_id, qty, unit_price, line_discount, gst_amount, line_total
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            """,
            (
                new_receipt_id,
                it["product_id"],
                it["qty"],
                str(it["unit_price"]),
                str(it["discount"]),
                str(it["gst_amount"]),
                str(it["line_total"]),
            ),
        )
    db.execute(
        """
        UPDATE receipts
        SET subtotal=%s, discount_total=%s, tax_total=%s, grand_total=%s
        WHERE receipt_id=%s
        """,
        (str(sub), str(disc), str(tax), str(total), new_receipt_id),
    )

    delta = _q2d(total - refund_total)  # + means customer pays more
    db.execute(
        """INSERT INTO exchanges (return_id, new_receipt_id, delta_due) VALUES (%s,%s,%s)""",
        (return_id, new_receipt_id, str(delta)),
    )

    db.execute(
        """
        INSERT INTO audit_logs (action, user, meta)
        VALUES (
            'EXCHANGE_CREATED',
            'cashier1',
            JSON_OBJECT('return_id', %s, 'new_receipt_id', %s, 'delta_due', %s)
        )
        """,
        (return_id, new_receipt_id, str(delta)),
    )

    return {
        "return_id": return_id,
        "new_receipt_id": new_receipt_id,
        "delta_due": str(delta),
        "summary": {
            "refund_total": str(refund_total),
            "new_total": str(total),
        },
    }
