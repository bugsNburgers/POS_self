"""Integration tests for reports page functionality (TC-014 Export placeholder).

Since actual export to CSV/PDF is not implemented in `report_service`, this test
simulates an export layer that would consume the daily report data.
"""

from services import report_service


class FakeDB:
    """Stub for `services.db` providing only `fetch_all`."""

    def __init__(self, rows):
        self.rows = rows

    def fetch_all(self, _query, _params):  # pragma: no cover
        return self.rows


def fake_export_csv(data):  # pragma: no cover - simple deterministic helper
    header = ["receipt_id", "grand_total", "tax_total"]
    lines = [",".join(header)]
    for r in data["rows"]:
        lines.append(f"{r['receipt_id']},{r['grand_total']},{r['tax_total']}")
    return "\n".join(lines)


def test_export_csv_integration(monkeypatch):
    """TC-014: Simulate CSV export of daily sales results."""
    rows = [
        {"receipt_id": 2, "grand_total": "40.00", "tax_total": "4.00", "status": "PAID"},
        {"receipt_id": 1, "grand_total": "60.00", "tax_total": "6.00", "status": "PAID"},
    ]
    monkeypatch.setattr(report_service, "db", FakeDB(rows))
    data = report_service.daily_sales("2025-11-06")
    csv = fake_export_csv(data)
    assert "receipt_id,grand_total,tax_total" in csv
    assert "2,40.00,4.00" in csv
    assert "1,60.00,6.00" in csv
