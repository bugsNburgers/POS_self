"""Integration tests for payment service."""
from decimal import Decimal
from services import payment_service

class DummyDB:
    """Mock database for integration testing."""
    def __init__(self):
        self.updated = False
        self.data = [{"product_id": 1, "qty": 1}]

    def execute(self, query, args=None):  # pylint: disable=unused-argument
        """Mock execute method."""
        if "UPDATE receipts" in query:
            self.updated = True
        return 1

    def fetch_all(self, query, args=None):  # pylint: disable=unused-argument
        """Mock fetch_all method."""
        return self.data

def test_integration_payment_flow(monkeypatch):
    """Test integration flow for payment processing."""
    db = DummyDB()
    monkeypatch.setattr(payment_service, "db", db)
    payment_service.process_cash(1, Decimal("20.00"), Decimal("50.00"))
    assert db.updated is True
