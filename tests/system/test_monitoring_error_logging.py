"""TC-030: Validate error handling when persistence fails."""
import importlib
import sys
from types import ModuleType
import pytest


@pytest.fixture
def monitoring_service(monkeypatch):
    """Load monitoring_service while blocking real database calls."""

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


def test_log_error_falls_back_to_file(monkeypatch, tmp_path, monitoring_service):
    """Ensure error logging survives DB outages by writing to fallback storage."""

    def failing_execute(*args, **kwargs):
        raise RuntimeError("database offline")

    monkeypatch.setattr(monitoring_service.db, "execute", failing_execute)
    monkeypatch.chdir(tmp_path)

    try:
        raise ValueError("Simulated payment failure")
    except ValueError as err:
        monitoring_service.log_error(
            "PAYMENT_FAILURE",
            str(err),
            user_id=99,
            receipt_id=55,
            severity="HIGH",
        )

    fallback_path = tmp_path / "error_log_fallback.txt"
    assert fallback_path.exists()
    content = fallback_path.read_text()
    assert "PAYMENT_FAILURE" in content
    assert "Simulated payment failure" in content
    assert "ValueError" in content
