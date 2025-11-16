"""System test for full exchange workflow (TC-018 Exchange for more expensive item).

Simulates creating a return and exchanging for a higher priced item to ensure
delta_due reflects additional amount owed by customer.
"""

from decimal import Decimal
from services import return_service


class WorkflowDB:
    """Composite mock capturing receipt, return, and exchange operations."""

    def __init__(self):
        self.receipt_items = [
            {"product_id": 10, "sku": "SKU-A", "name": "Alpha", "qty": 1, "unit_price": "100.00"},
        ]
        self.next_ids = {"returns": 500, "receipts": 800}
        self.exchanges = []

    def fetch_all(self, query, params):  # pragma: no cover
        if "FROM receipt_items" in query:
            return self.receipt_items
        return []

    def execute(self, query, params):  # pragma: no cover
        if query.startswith("INSERT INTO returns"):
            rid = self.next_ids["returns"]
            self.next_ids["returns"] += 1
            return rid
        if query.startswith("INSERT INTO receipts"):
            nid = self.next_ids["receipts"]
            self.next_ids["receipts"] += 1
            return nid
        if query.startswith("INSERT INTO exchanges"):
            self.exchanges.append(params)
            return 1
        return 1


def _find_product_by_sku(sku):  # pragma: no cover
    # New item is more expensive (₹150)
    return {"product_id": 20, "sku": sku, "name": sku, "price": "150.00"}


def _recalc(cart):  # pragma: no cover
    subtotal = sum(Decimal(str(it["unit_price"])) * it["qty"] for it in cart)
    return subtotal, Decimal("0.00"), Decimal("0.00"), subtotal


def _q2d(x):  # pragma: no cover
    return Decimal(str(x)).quantize(Decimal("0.01"))


def test_exchange_more_expensive(monkeypatch):
    """TC-018: Exchange where new item costs more increases delta_due accordingly."""
    wdb = WorkflowDB()
    monkeypatch.setattr(return_service, "db", wdb)
    monkeypatch.setattr(return_service, "find_product_by_sku", _find_product_by_sku)
    monkeypatch.setattr(return_service, "recalc_taxes_and_totals", _recalc)
    monkeypatch.setattr(return_service, "_q2d", _q2d)

    result = return_service.exchange_items(
        original_receipt_id=123,
        return_items_req=[{"sku": "SKU-A", "qty": 1}],
        new_items_req=[{"sku": "SKU-B", "qty": 1}],
    )

    # Original refund: 100, new item: 150 -> delta_due should be +50
    assert Decimal(result["delta_due"]) == Decimal("50.00")
    assert result["summary"]["refund_total"] == "100.00"
    assert result["summary"]["new_total"] == "150.00"
    assert wdb.exchanges, "Exchange record should be captured"
