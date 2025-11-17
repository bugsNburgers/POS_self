import os
import sys
import importlib
from pathlib import Path
from unittest.mock import MagicMock
import types
import pytest

# Set TESTING environment variable before any imports
os.environ['TESTING'] = '1'

# Add the project root directory to Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Mock streamlit before any service imports
sys.modules['streamlit'] = MagicMock()

# Mock bcrypt for tests that don't need real password hashing
# (but allow real imports for unit tests that test auth directly)
try:
    import bcrypt  # noqa: F401
except ImportError:
    # Only mock bcrypt if it's not installed
    mock_bcrypt = MagicMock()
    mock_bcrypt.gensalt = MagicMock(return_value=b'$2b$12$saltsaltsaltsaltsaltsaltsalt')
    mock_bcrypt.hashpw = MagicMock(return_value=b'$2b$12$hashedhashhashedhashhashedhash')
    mock_bcrypt.checkpw = MagicMock(return_value=True)
    sys.modules['bcrypt'] = mock_bcrypt

# Create a mock db module that works with both lazy loading and patches
mock_db_module = types.ModuleType('db')

# Counter for auto-incrementing IDs
_id_counter = [0]

def _mock_execute_with_counter(*args, **kwargs):
    _id_counter[0] += 1
    return _id_counter[0]

# Set default mock functions
mock_db_module.fetch_all = MagicMock(return_value=[])
mock_db_module.fetch_one = MagicMock(return_value=None)
mock_db_module.execute = MagicMock(side_effect=_mock_execute_with_counter)
mock_db_module.executemany = MagicMock(return_value=0)
mock_db_module.get_conn = MagicMock()

sys.modules['services.db'] = mock_db_module

# Note: auth_service is now importable because streamlit is mocked above
# Individual tests should import and use the real auth_service module


@pytest.fixture(autouse=True)
def reset_mock_db():
    """Reset mock db before each test"""
    _id_counter[0] = 0
    mock_db_module.fetch_all = MagicMock(return_value=[])
    mock_db_module.fetch_one = MagicMock(return_value=None)
    mock_db_module.execute = MagicMock(side_effect=_mock_execute_with_counter)
    mock_db_module.executemany = MagicMock(return_value=0)
    
    # Ensure auth_service is the real module (other tests might mock it)
    # test_receipt_page.py mocks auth_service at module level
    if 'services.auth_service' in sys.modules:
        auth_module = sys.modules['services.auth_service']
        if isinstance(auth_module, MagicMock):
            # Delete the mock first
            del sys.modules['services.auth_service']
            # Import the real module
            try:
                # Force reimport of auth_service
                if 'services' in sys.modules:
                    # Reload services package to get real auth_service
                    import importlib
                    import services.auth_service
                    importlib.reload(services.auth_service)
                    sys.modules['services.auth_service'] = services.auth_service
            except Exception as e:
                # If import fails, print error for debugging
                print(f"WARNING: Could not import real auth_service: {e}")
                pass
    
    yield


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
