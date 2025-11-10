import pytest
from decimal import Decimal
from services import payment_service

class DummyDB:
    """Simple mock for db service used in payment_service."""
    def __init__(self):
        self.queries = []
    def execute(self, q, args=None): self.queries.append((q, args)); return 1
    def fetch_all(self, q, args=None): return [{"product_id": 1, "qty": 2}]
    def fetch_one(self, q, args=None): return None

def test_process_cash_success(monkeypatch):
    db = DummyDB()
    monkeypatch.setattr(payment_service, "db", db)
    res = payment_service.process_cash(1, Decimal("100.00"), Decimal("120.00"))
    assert res["status"] == "APPROVED"
    assert Decimal(res["change"]) == Decimal("20.00")

def test_process_cash_insufficient(monkeypatch):
    db = DummyDB()
    monkeypatch.setattr(payment_service, "db", db)
    with pytest.raises(ValueError, match="Insufficient cash"):
        payment_service.process_cash(1, Decimal("100.00"), Decimal("50.00"))
