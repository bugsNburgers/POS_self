"""Test configuration and shared fixtures."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import mysql.connector.pooling
import pytest

# Ensure project root is importable when pytest runs from any subdirectory.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture
def monitoring_service_module(monkeypatch):
    """Load monitoring_service with a stubbed MySQL pool."""

    class DummyPool:
        def get_connection(self):  # pragma: no cover - should not be called
            raise RuntimeError("Database access is not available in tests")

    monkeypatch.setattr(
        mysql.connector.pooling,
        "MySQLConnectionPool",
        lambda *args, **kwargs: DummyPool(),
    )

    # Clear cached modules so we import with the patched pool.
    sys.modules.pop("services.db", None)
    sys.modules.pop("services.monitoring_service", None)

    module = importlib.import_module("services.monitoring_service")
    return module
