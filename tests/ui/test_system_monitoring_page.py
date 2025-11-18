from __future__ import annotations

from pathlib import Path

from tests.ui.fake_streamlit import FakeStreamlit, load_page

PAGES_DIR = Path(__file__).resolve().parents[2] / "pages"


def test_system_monitoring_page(monkeypatch):
    monkeypatch.setattr(
        "services.auth_service.require_role",
        lambda roles: {"role_name": roles[0], "user_id": 5},
    )

    monkeypatch.setattr(
        "services.monitoring_service.get_performance_stats",
        lambda days: [
            {
                "transaction_type": "PAYMENT",
                "total_transactions": 10,
                "avg_duration": 4000,
                "min_duration": 1000,
                "max_duration": 7000,
                "within_5s_percent": 85,
            }
        ],
    )
    monkeypatch.setattr(
        "services.monitoring_service.get_slow_transactions",
        lambda **kwargs: [
            {"transaction_type": "PAYMENT", "duration_ms": 7000, "created_at": "2024-01-01"}
        ],
    )

    errors = [
        {
            "error_id": 1,
            "error_type": "Timeout",
            "severity": "HIGH",
            "is_resolved": False,
            "error_message": "Slow query",
            "created_at": "2024-01-01",
        }
    ]

    monkeypatch.setattr(
        "services.monitoring_service.get_recent_errors", lambda **kwargs: errors
    )

    error_stats = [
        {"error_count": 3, "resolved_count": 2, "day": "2024-01-01"}
    ]
    monkeypatch.setattr("services.monitoring_service.get_error_stats", lambda days: error_stats)

    resolve_calls = []

    def fake_resolve(error_id):
        resolve_calls.append(error_id)

    monkeypatch.setattr("services.monitoring_service.resolve_error", fake_resolve)

    def fake_db_fetch_one(query):
        if "FROM products" in query:
            return {"count": 10}
        if "FROM receipts" in query:
            return {"count": 5}
        if "FROM users" in query:
            return {"count": 3}
        return {"count": 0}

    def fake_db_fetch_all(query):
        if "SELECT action, COUNT(*)" in query:
            return [{"action": "PAYMENT_CASH", "count": 4}]
        if "SELECT action, COUNT(*) as count FROM audit_logs" in query:
            return [{"action": "PAYMENT_CASH", "count": 4}]
        if "LIMIT 5" in query:
            return [{"action": "PAYMENT_CASH", "count": 4}]
        return []

    monkeypatch.setattr("services.db.fetch_one", fake_db_fetch_one)
    monkeypatch.setattr("services.db.fetch_all", fake_db_fetch_all)

    st_sequences = {
        "selectbox": [7],
        "slider": [5000, 50],
        "multiselect": [["HIGH"]],
        "checkbox": [False],
        "button": [True],
    }

    st_double = FakeStreamlit(sequences=st_sequences)
    load_page(str(PAGES_DIR / "10_System_Monitoring.py"), st_double, monkeypatch)

    assert resolve_calls
    assert any(call[0] == "progress" for call in st_double.calls)
