from __future__ import annotations

from pathlib import Path

from tests.ui.fake_streamlit import FakeStreamlit, load_page

PAGES_DIR = Path(__file__).resolve().parents[2] / "pages"


def test_activity_logs_page(monkeypatch):
    monkeypatch.setattr(
        "services.auth_service.require_role",
        lambda roles: {"role_name": roles[0], "user_id": 2},
    )

    base_log = {
        "audit_id": 1,
        "action": "PAYMENT_CASH",
        "user": "cashier1",
        "at": "2024-01-01 10:00",
        "meta": {"receipt": 10},
    }

    def fake_get_activity_logs(**kwargs):
        return [base_log]

    monkeypatch.setattr("services.logs_service.get_activity_logs", fake_get_activity_logs)
    monkeypatch.setattr(
        "services.logs_service.export_logs_csv", lambda logs: b"audit_id,action"
    )
    monkeypatch.setattr(
        "services.logs_service.get_security_events",
        lambda days: [
            {"action": "USER_LOGIN", "user": "cashier1", "at": "2024-01-01", "meta": {}},
            {"action": "USER_CREATED", "user": "system", "at": "2024-01-02", "meta": {}},
        ],
    )

    def fake_fetch_all(query):
        if "SELECT action, COUNT(*) as count" in query:
            return [
                {"action": "PAYMENT_CASH", "count": 5},
            ]
        if "SELECT user, COUNT(*) as activity_count" in query:
            return [
                {"user": "cashier1", "activity_count": 3},
            ]
        if "SELECT DATE(at) as date" in query:
            return [
                {"date": "2024-01-01", "activity_count": 2},
            ]
        return []

    monkeypatch.setattr("services.db.fetch_all", fake_fetch_all)

    st_sequences = {
        "text_input": ["PAYMENT", "cashier1"],
        "slider": [100, 30],
        "button": [True, True],
    }

    st_double = FakeStreamlit(sequences=st_sequences)
    load_page(str(PAGES_DIR / "9_Activity_Logs.py"), st_double, monkeypatch)

    assert any(call[0] == "download_button" for call in st_double.calls)
    assert any(call[0] == "bar_chart" for call in st_double.calls)
