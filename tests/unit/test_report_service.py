"""Unit tests for `report_service` (TC-013 Daily Sales Report).

Only the `report_service` module is under test; external dependencies
(`services.db`) are mocked to avoid requiring a real database or other
service modules.
"""

from services import report_service


class FakeDB:
    """Minimal stub emulating just `fetch_all` for daily sales queries."""

    def __init__(self, rows):
        self._rows = rows
        self.fetch_all_called = False

    def fetch_all(self, _query, _params):  # pragma: no cover - simple mock
        self.fetch_all_called = True
        return self._rows


def test_daily_sales_basic(monkeypatch):
    """TC-013: Report for date returns correct aggregation when rows exist."""
    rows = [
        {"receipt_id": 5, "grand_total": "120.50", "tax_total": "12.05", "status": "PAID"},
        {"receipt_id": 4, "grand_total": "79.50", "tax_total": "7.95", "status": "PAID"},
    ]
    fake_db = FakeDB(rows)
    monkeypatch.setattr(report_service, "db", fake_db)

    result = report_service.daily_sales("2025-11-06")

    assert result["transactions"] == 2
    assert result["gross_sales"] == 200.0
    assert result["tax_collected"] == 20.0
    assert fake_db.fetch_all_called is True
    assert result["rows"] == rows


def test_daily_sales_empty(monkeypatch):
    """TC-013 edge: No receipts yields zeroed summary."""
    fake_db = FakeDB([])
    monkeypatch.setattr(report_service, "db", fake_db)
    result = report_service.daily_sales("2025-11-06")
    assert result["transactions"] == 0
    assert result["gross_sales"] == 0.0
    assert result["tax_collected"] == 0.0
    assert result["rows"] == []
