import os
import sys
from unittest.mock import MagicMock, patch

# Add the project root directory to Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, project_root)

# Mock the database module before any imports
mock_db = MagicMock()
mock_db.fetch_all = MagicMock(return_value=[])
mock_db.fetch_one = MagicMock(return_value=None)
mock_db.execute = MagicMock(return_value=None)
mock_db.executemany = MagicMock(return_value=0)
mock_db.get_conn = MagicMock()

# Prevent actual database connection
sys.modules['services.db'] = mock_db

# Mock auth_service to avoid authentication requirements
mock_auth = MagicMock()
mock_auth.require_role = MagicMock(return_value={'user_id': 1, 'username': 'test', 'role': 'MANAGER'})
sys.modules['services.auth_service'] = mock_auth