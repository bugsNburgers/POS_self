"""TC-026: Transaction performance must finish within the five second target."""
from collections import deque
import importlib

import mysql.connector.pooling
import pytest


@pytest.fixture
def monitoring_service(monkeypatch):
    """Load monitoring_service with a dummy DB pool so tests stay isolated."""

    class DummyPool:
        def get_connection(self):
            raise RuntimeError("Database access is not available in tests")

    monkeypatch.setattr(
        mysql.connector.pooling,
        "MySQLConnectionPool",
        lambda *args, **kwargs: DummyPool(),
    )

    import services.monitoring_service as module
    importlib.reload(module)
    return module


def test_log_performance_records_success_under_threshold(monkeypatch, monitoring_service):
    """Ensure fast transactions record SUCCESS with a sub-5s duration."""
    recorded = {}

    def fake_execute(query, params):
        recorded["query"] = query
        recorded["params"] = params
        return None

    # Simulate a 100 ms transaction window
    ticks = deque([100.0, 100.1])

    def fake_time():
        value = ticks[0]
        if len(ticks) > 1:
            ticks.popleft()
        return value

    monkeypatch.setattr(monitoring_service.db, "execute", fake_execute)
    monkeypatch.setattr(monitoring_service.time, "time", fake_time)

    @monitoring_service.log_performance("PAYMENT", receipt_id="RCPT-123")
    def fast_transaction():
        return "OK"

    result = fast_transaction()

    assert result == "OK"
    assert recorded["query"].strip().startswith("INSERT INTO performance_logs")
    transaction_type, receipt_id, duration_ms, status = recorded["params"]
    assert transaction_type == "PAYMENT"
    assert receipt_id == "RCPT-123"
    assert 0 <= duration_ms < 5000
    assert abs(duration_ms - 100) <= 5
    assert status == "SUCCESS"
