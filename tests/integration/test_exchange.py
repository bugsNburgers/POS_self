"""Integration test for exchange workflow (TC-017 Exchange purchased item).

Focuses on invoking `exchange_items` with mocked db and cart helpers.
"""

from decimal import Decimal
from services import return_service


class FakeDB:
    def __init__(self):
        # Original receipt has one item: SKU1 qty 2 price 50
        self.original_items = [
            {"product_id": 1, "sku": "SKU1", "name": "P1", "qty": 2, "unit_price": "50.00"},
        ]
        self._next_ids = {"returns": 100, "receipts": 200}

    def fetch_all(self, query, params):  # pragma: no cover
        if "FROM receipt_items" in query:
            return self.original_items
        return []

    def execute(self, query, params):  # pragma: no cover
        if query.startswith("INSERT INTO returns"):
            rid = self._next_ids["returns"]
            self._next_ids["returns"] += 1
            return rid
        if query.startswith("INSERT INTO receipts"):
            nid = self._next_ids["receipts"]
            self._next_ids["receipts"] += 1
            return nid
        return 1


def _fake_find_product_by_sku(sku):  # pragma: no cover
    # Provide a simple product record
    return {"product_id": 2, "sku": sku, "name": sku, "price": "60.00"}


def _fake_recalc_taxes_and_totals(cart):  # pragma: no cover
    subtotal = sum(Decimal(str(it["unit_price"])) * it["qty"] for it in cart)
    discount_total = Decimal("0.00")
    tax_total = Decimal("0.00")
    grand = subtotal + tax_total - discount_total
    return subtotal, discount_total, tax_total, grand


def _fake_q2d(x):  # pragma: no cover
    return Decimal(str(x)).quantize(Decimal("0.01"))


def test_exchange_basic(monkeypatch):
    """TC-017: Exchange an item for a different SKU within same price band."""
    monkeypatch.setattr(return_service, "db", FakeDB())
    monkeypatch.setattr(return_service, "find_product_by_sku", _fake_find_product_by_sku)
    monkeypatch.setattr(return_service, "recalc_taxes_and_totals", _fake_recalc_taxes_and_totals)
    monkeypatch.setattr(return_service, "_q2d", _fake_q2d)

    result = return_service.exchange_items(
        original_receipt_id=50,
        return_items_req=[{"sku": "SKU1", "qty": 1}],
        new_items_req=[{"sku": "SKU2", "qty": 1}],
    )

    assert "return_id" in result
    assert "new_receipt_id" in result
    # Since prices are equal (60 vs refund 50), delta_due > 0
    assert Decimal(result["delta_due"]) > 0
