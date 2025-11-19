"""Unit tests for payment service functions."""
from decimal import Decimal
import pytest
from services import payment_service

class DummyDB:
    """Mock database for unit testing."""
    def __init__(self):
        self.executed = []
        self.data = [{"product_id": 1, "qty": 2}]

    def execute(self, query, args=None):
        """Mock execute method."""
        self.executed.append((query, args))
        return 1

    def fetch_all(self, query, args=None):  # pylint: disable=unused-argument
        """Mock fetch_all method."""
        return self.data

def test_process_cash_success(monkeypatch):
    """Test successful cash payment processing."""
    db = DummyDB()
    monkeypatch.setattr(payment_service, "db", db)
    result = payment_service.process_cash(1, Decimal("50.00"), Decimal("100.00"))
    assert result["status"] == "APPROVED"
    assert "change" in result

def test_process_cash_insufficient(monkeypatch):
    """Test cash payment with insufficient funds raises ValueError."""
    db = DummyDB()
    monkeypatch.setattr(payment_service, "db", db)
    with pytest.raises(ValueError):
        payment_service.process_cash(1, Decimal("100.00"), Decimal("50.00"))
