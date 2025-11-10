import pytest
from decimal import Decimal
from services import payment_service

class DummyDB:
    def __init__(self):
        self.actions = []
    def execute(self, q, args=None):
        self.actions.append(q)
        return 1
    def fetch_all(self, q, args=None):
        return [{"product_id": 1, "qty": 1}]
    def fetch_one(self, q, args=None):
        return {"subtotal": "100.00", "discount_total": "0", "tax_total": "18.00", "grand_total": "118.00", "status": "OPEN"}

def test_system_end_to_end_flow(monkeypatch):
    db = DummyDB()
    monkeypatch.setattr(payment_service, "db", db)
    rid = payment_service.open_receipt_if_needed([{"product_id": 1, "qty": 1, "unit_price": "100.00", "discount": "0", "gst_amount": "18.00", "line_total": "118.00"}], None)
    payment_service.process_cash(rid, Decimal("118.00"), Decimal("200.00"))
    payment_service.void_receipt(rid)
    queries = " ".join(db.actions)
    assert "INSERT INTO receipts" in queries
    assert "UPDATE receipts SET status='PAID'" in queries
    assert "UPDATE receipts SET status='VOID'" in queries
