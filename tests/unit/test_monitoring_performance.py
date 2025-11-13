"""TC-026: Transaction performance must finish within the five second target."""
from collections import deque
import importlib
import sys
from types import ModuleType
import pytest


@pytest.fixture
def monitoring_service(monkeypatch):
    """Load monitoring_service with a dummy DB pool so tests stay isolated."""

    class DummyPool:
        def get_connection(self):
            raise RuntimeError("Database access is not available in tests")

    # Patch mysql.connector.pooling if present, else inject a minimal fake
    try:
        import mysql.connector.pooling as mysql_pooling  # type: ignore

        monkeypatch.setattr(
            mysql_pooling,
            "MySQLConnectionPool",
            lambda *args, **kwargs: DummyPool(),
        )
    except Exception:
        # Create minimal fake module chain: mysql -> mysql.connector -> mysql.connector.pooling
        mysql_mod = ModuleType("mysql")
        connector_mod = ModuleType("mysql.connector")
        pooling_mod = ModuleType("mysql.connector.pooling")
        setattr(pooling_mod, "MySQLConnectionPool", lambda *args, **kwargs: DummyPool())
        sys.modules.setdefault("mysql", mysql_mod)
        sys.modules.setdefault("mysql.connector", connector_mod)
        sys.modules.setdefault("mysql.connector.pooling", pooling_mod)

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
