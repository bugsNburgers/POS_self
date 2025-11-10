import pytest
from decimal import Decimal
from services import payment_service

class DummyDB:
    def __init__(self):
        self.updated = False
        self.data = [{"product_id": 1, "qty": 1}]

    def execute(self, query, args=None):
        if "UPDATE receipts" in query:
            self.updated = True
        return 1

    def fetch_all(self, query, args=None):
        return self.data

def test_integration_payment_flow(monkeypatch):
    db = DummyDB()
    monkeypatch.setattr(payment_service, "db", db)
    payment_service.process_cash(1, Decimal("20.00"), Decimal("50.00"))
    assert db.updated is True
