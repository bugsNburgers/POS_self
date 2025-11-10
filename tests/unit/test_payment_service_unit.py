import pytest
from decimal import Decimal
from services import payment_service

class DummyDB:
    def __init__(self):
        self.executed = []
        self.data = [{"product_id": 1, "qty": 2}]

    def execute(self, query, args=None):
        self.executed.append((query, args))
        return 1

    def fetch_all(self, query, args=None):
        return self.data

def test_process_cash_success(monkeypatch):
    db = DummyDB()
    monkeypatch.setattr(payment_service, "db", db)
    result = payment_service.process_cash(1, Decimal("50.00"), Decimal("100.00"))
    assert result["status"] == "APPROVED"
    assert "change" in result

def test_process_cash_insufficient(monkeypatch):
    db = DummyDB()
    monkeypatch.setattr(payment_service, "db", db)
    with pytest.raises(ValueError):
        payment_service.process_cash(1, Decimal("100.00"), Decimal("50.00"))
