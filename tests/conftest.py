import os
import sys
import importlib
from pathlib import Path

import mysql.connector.pooling
import pytest

# --- Your friend's original setup (untouched) ---
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# --- Your fixture (added without modifying their behavior) ---
@pytest.fixture
def monitoring_service_module(monkeypatch):
    """Load monitoring_service with a stubbed MySQL pool."""

    class DummyPool:
        def get_connection(self):
            # Prevent real DB connections during tests
            raise RuntimeError("Database access is not available in tests")

    # Patch the MySQL pool factory to return the dummy pool
    monkeypatch.setattr(
        mysql.connector.pooling,
        "MySQLConnectionPool",
        lambda *args, **kwargs: DummyPool(),
    )

    # Clear any cached versions so imports reload cleanly
    sys.modules.pop("services.db", None)
    sys.modules.pop("services.monitoring_service", None)

    module = importlib.import_module("services.monitoring_service")
    return module
