import pytest
from decimal import Decimal
from services import payment_service

class DummyDB:
    def __init__(self):
        self.updated_status = None
        self.stock_updates = []
    def execute(self, query, args=None):
        if "UPDATE receipts SET status" in query:
            self.updated_status = args[0]
        if "UPDATE products SET stock" in query:
            self.stock_updates.append(args)
        return 1
    def fetch_all(self, q, args=None):
        return [{"product_id": 1, "qty": 1}]

def test_integration_cash_payment_updates_receipt(monkeypatch):
    db = DummyDB()
    monkeypatch.setattr(payment_service, "db", db)
    payment_service.process_cash(1, Decimal("50.00"), Decimal("100.00"))
    assert db.updated_status is not None
    assert db.stock_updates, "Stock should be decremented"
