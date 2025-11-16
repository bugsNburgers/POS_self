import os
import sys
import importlib
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# Add the project root directory to Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# ---------------------------------------------------------------------------
# Developer-global test shims (kept as-is so other feature tests work).
# These provide a mocked `services.db` and `services.auth_service` for tests
# that rely on them being present at import time. We don't change their
# behaviour — this mirrors the developer branch setup.
# ---------------------------------------------------------------------------
# Counter for generating sequential IDs for db.execute() calls
_mock_id_counter = [0]

def _mock_execute(*args, **kwargs):
    """Mock execute that returns incrementing IDs"""
    _mock_id_counter[0] += 1
    return _mock_id_counter[0]

mock_db = MagicMock()
mock_db.fetch_all = MagicMock(return_value=[])
mock_db.fetch_one = MagicMock(return_value=None)
mock_db.execute = MagicMock(side_effect=_mock_execute)
mock_db.executemany = MagicMock(return_value=0)
mock_db.get_conn = MagicMock()

sys.modules['services.db'] = mock_db

mock_auth = MagicMock()
mock_auth.require_role = MagicMock(return_value={'user_id': 1, 'username': 'test', 'role': 'MANAGER'})
sys.modules['services.auth_service'] = mock_auth


@pytest.fixture(autouse=True)
def reset_db_counter():
    """Reset the mock DB counter and mocks before each test"""
    _mock_id_counter[0] = 0
    # Reset the mock call history and return values
    mock_db.fetch_all.reset_mock()
    mock_db.fetch_all.return_value = []
    mock_db.fetch_one.reset_mock()
    mock_db.fetch_one.return_value = None
    mock_db.execute.reset_mock()
    mock_db.execute.side_effect = _mock_execute
    yield
    # Clean up after test
    mock_db.fetch_all.reset_mock()
    mock_db.fetch_one.reset_mock()
    mock_db.execute.reset_mock()


@pytest.fixture
def monitoring_service_module(monkeypatch):
    """Load `services.monitoring_service` with a stubbed MySQL pool.

    We perform a lazy import of the MySQL pooling API: if the CI/runtime
    environment does not have the `mysql` package installed we fall back to
    a `DummyPool` and inject a minimal fake module into `sys.modules` so the
    monitoring module can be imported cleanly without requiring the real
    driver. This avoids forcing CI to install the database driver while
    keeping tests isolated.
    """

    class DummyPool:
        def get_connection(self):
            # Prevent real DB connections during tests
            raise RuntimeError("Database access is not available in tests")

    # Try to patch the real mysql.connector.pooling if available, else create
    # minimal fake entries so imports succeed.
    try:
        import mysql.connector.pooling as mysql_pooling  # type: ignore

        monkeypatch.setattr(
            mysql_pooling,
            "MySQLConnectionPool",
            lambda *args, **kwargs: DummyPool(),
        )
    except Exception:
        # Insert fake modules so `import mysql.connector.pooling` resolves.
        fake_pool_module = DummyPool
        sys.modules.setdefault('mysql', MagicMock())
        sys.modules.setdefault('mysql.connector', MagicMock())
        sys.modules.setdefault('mysql.connector.pooling', fake_pool_module)

    # Ensure we import a fresh copy of the monitoring module
    sys.modules.pop('services.monitoring_service', None)
    module = importlib.import_module('services.monitoring_service')
    return module
