"""Unit tests for return_service (TC-015 valid return, TC-016 invalid receipt).

Mocks `services.db` to simulate receipt items and inserts without a real database.
"""

from decimal import Decimal
from services import return_service


class FakeDB:
    def __init__(self, receipt_rows):
        self.receipt_rows = receipt_rows
        self.inserts = []
        self.updates = []
        self.audit = []
        self._next_return_id = 10

    def fetch_all(self, query, params):  # pragma: no cover - deterministic mock
        if "FROM receipt_items" in query:
            return self.receipt_rows
        return []

    def execute(self, query, params):  # pragma: no cover
        if "INSERT INTO returns" in query:
            rid = self._next_return_id
            self._next_return_id += 1
            return rid
        if "INSERT INTO return_items" in query:
            self.inserts.append((query, params))
            return 1
        if "UPDATE products SET stock" in query:
            self.updates.append((query, params))
            return 1
        if "INSERT INTO audit_logs" in query:
            self.audit.append((query, params))
            return 1
        return 1


def test_create_return_valid(monkeypatch):
    """TC-015: Successful return with one item should compute refund and stock update."""
    original_rows = [
        {"product_id": 1, "sku": "SKU1", "name": "P1", "qty": 2, "unit_price": "50.00"},
    ]
    fake_db = FakeDB(original_rows)
    monkeypatch.setattr(return_service, "db", fake_db)

    res = return_service.create_return(100, [{"sku": "SKU1", "qty": 1}], note="Damaged")
    assert res["return_id"] == 10
    # refund should be 50.00 for 1 qty
    assert Decimal(res["refund_total"]) == Decimal("50.00")
    assert len(fake_db.inserts) == 1
    assert len(fake_db.updates) == 1
    assert len(fake_db.audit) == 1


def test_create_return_invalid_receipt(monkeypatch):
    """TC-016: Invalid receipt ID (no items) raises ValueError."""
    fake_db = FakeDB([])
    monkeypatch.setattr(return_service, "db", fake_db)
    try:
        return_service.create_return(999, [{"sku": "X", "qty": 1}], note="Bad")
    except ValueError as e:
        assert "Original receipt" in str(e)
    else:  # pragma: no cover
        assert False, "Expected ValueError for missing receipt items"
