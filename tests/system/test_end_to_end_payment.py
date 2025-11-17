"""End-to-end system tests for payment functionality."""
from decimal import Decimal
from services import payment_service

class DummyDB:
    """Mock database for end-to-end testing."""
    def __init__(self):
        self.executed = []
        self.data = [{"product_id": 1, "qty": 1}]

    def execute(self, query, args=None):  # pylint: disable=unused-argument
        """Mock execute method."""
        self.executed.append(query)
        return 1

    def fetch_all(self, query, args=None):  # pylint: disable=unused-argument
        """Mock fetch_all method."""
        return self.data

def test_end_to_end_payment(monkeypatch):
    """Test complete end-to-end payment flow with UPI."""
    db = DummyDB()
    monkeypatch.setattr(payment_service, "db", db)
    result = payment_service.process_card_or_upi(1, Decimal("100.00"), "UPI")
    assert result["status"] in ["APPROVED", "DECLINED"]
