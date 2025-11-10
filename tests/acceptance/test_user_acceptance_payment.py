from decimal import Decimal
from services import payment_service

def test_user_acceptance_payment_flow(monkeypatch):
    class DummyDB:
        def __init__(self):
            self.commands = []
        def execute(self, q, args=None): self.commands.append(q); return 1
        def fetch_all(self, q, args=None): return [{"product_id": 1, "qty": 1}]
    db = DummyDB()
    monkeypatch.setattr(payment_service, "db", db)
    res = payment_service.process_card_or_upi(1, Decimal("100.00"), "UPI")
    assert res["status"] in ["APPROVED", "DECLINED"]
