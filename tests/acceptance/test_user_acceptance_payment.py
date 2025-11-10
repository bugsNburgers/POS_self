import pytest
from decimal import Decimal
from services import payment_service

class DummyDB:
    def __init__(self):
        self.executed = []
        self.data = [{"product_id": 1, "qty": 1}]

    def execute(self, query, args=None):
        self.executed.append(query)
        return 1

    def fetch_all(self, query, args=None):
        return self.data

def test_user_acceptance_payment(monkeypatch):
    db = DummyDB()
    monkeypatch.setattr(payment_service, "db", db)
    result = payment_service.process_cash(1, Decimal("10.00"), Decimal("20.00"))
    assert result["status"] == "APPROVED"
    assert "change" in result
