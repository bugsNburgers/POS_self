from decimal import Decimal, ROUND_HALF_UP
from services import db

def _q2d(x):  # quantize to paise
    return Decimal(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def find_product_by_sku(sku: str):
    return db.fetch_one("SELECT * FROM products WHERE sku=%s AND is_active=1", (sku,))

def add_to_session_cart(session_cart: list, sku: str, qty: int = 1):
    if qty <= 0:
        raise ValueError("Quantity must be > 0")
    prod = find_product_by_sku(sku)
    if not prod:
        raise ValueError("SKU not found or inactive")

    unit_price = _q2d(prod["price"])
    line_total = _q2d(unit_price * qty)
    item = {
        "sku": prod["sku"],
        "product_id": prod["product_id"],
        "name": prod["name"],
        "qty": qty,
        "unit_price": unit_price,
        "discount": _q2d(0),
        "gst_amount": _q2d(0),
        "line_total": line_total
    }
    session_cart.append(item)
    return item, session_cart

def update_item_qty(session_cart: list, sku: str, qty: int):
    if qty <= 0:
        raise ValueError("Quantity must be > 0")
    for it in session_cart:
        if it["sku"] == sku:
            it["qty"] = qty
            it["line_total"] = _q2d(it["unit_price"] * qty - it["discount"] + it["gst_amount"])
            return it
    raise ValueError("Item not in cart")

def apply_line_discount(session_cart: list, sku: str, discount_amount: Decimal):
    if discount_amount < 0:
        raise ValueError("Discount cannot be negative")
    for it in session_cart:
        if it["sku"] == sku:
            it["discount"] = _q2d(discount_amount)
            it["line_total"] = _q2d(it["unit_price"] * it["qty"] - it["discount"] + it["gst_amount"])
            if it["line_total"] < 0:
                raise ValueError("Discount exceeds line amount")
            return it
    raise ValueError("Item not in cart")

def recalc_taxes_and_totals(session_cart: list):
    """
    Compute gst per line using product-level gst_rate from DB.
    Updates each line's gst_amount and line_total.
    Returns (subtotal, discount_total, tax_total, grand_total)
    """
    subtotal = Decimal("0.00")
    discount_total = Decimal("0.00")
    tax_total = Decimal("0.00")

    for it in session_cart:
        prod = db.fetch_one("SELECT gst_rate FROM products WHERE product_id=%s", (it["product_id"],))
        gst_rate = Decimal(str(prod["gst_rate"])) if prod else Decimal("18.00")
        base = _q2d(it["unit_price"] * it["qty"] - it["discount"])
        if base < 0:
            base = Decimal("0.00")
        gst_amount = _q2d(base * gst_rate / Decimal("100"))
        it["gst_amount"] = gst_amount
        it["line_total"] = _q2d(base + gst_amount)

        subtotal += _q2d(it["unit_price"] * it["qty"])
        discount_total += it["discount"]
        tax_total += gst_amount

    grand_total = _q2d(subtotal - discount_total + tax_total)
    return _q2d(subtotal), _q2d(discount_total), _q2d(tax_total), _q2d(grand_total)
