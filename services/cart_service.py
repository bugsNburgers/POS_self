from decimal import Decimal, ROUND_HALF_UP
from services.db import fetch_all, fetch_one, execute, executemany  # ✅ fixed import
from typing import List, Dict


def _q2d(x):
    """Quantize to 2 decimal places."""
    return Decimal(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def find_product_by_sku(sku: str):
    """Fetch a product by SKU from DB."""
    return fetch_one("SELECT * FROM products WHERE sku=%s AND is_active=1", (sku,))


def add_item(cart: List[Dict], sku: str, qty: int = 1):
    """Add a product to cart list."""
    prod = find_product_by_sku(sku)
    if not prod:
        raise ValueError("SKU not found or inactive")
    if qty <= 0:
        raise ValueError("Quantity must be > 0")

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
    cart.append(item)
    return item


def update_item_qty(cart: List[Dict], sku: str, qty: int):
    """Update item quantity in the cart."""
    for it in cart:
        if it["sku"] == sku:
            it["qty"] = qty
            it["line_total"] = _q2d(it["unit_price"] * qty - it["discount"])
            return it
    raise ValueError("Item not found in cart")


def apply_line_discount(cart: List[Dict], sku: str, discount_amt: Decimal):
    """Apply discount on a single line item."""
    for it in cart:
        if it["sku"] == sku:
            it["discount"] = _q2d(discount_amt)
            it["line_total"] = _q2d(it["unit_price"] * it["qty"] - discount_amt)
            return it
    raise ValueError("Item not found in cart")


def recalc_taxes_and_totals(cart: List[Dict]):
    """Recalculate subtotal, discounts, GST, and total."""
    subtotal = sum([it["unit_price"] * it["qty"] for it in cart])
    discount_total = sum([it["discount"] for it in cart])
    gst_total = _q2d(subtotal * Decimal("0.18"))  # assume 18% GST
    grand_total = _q2d(subtotal - discount_total + gst_total)

    # Update each item's gst_amount
    for it in cart:
        it["gst_amount"] = _q2d(it["unit_price"] * it["qty"] * Decimal("0.18"))
        it["line_total"] = _q2d(it["unit_price"] * it["qty"] - it["discount"] + it["gst_amount"])

    return _q2d(subtotal), _q2d(discount_total), _q2d(gst_total), _q2d(grand_total)
