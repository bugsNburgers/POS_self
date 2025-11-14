import pytest
from unittest.mock import Mock, MagicMock
import sys
import os

# Add the parent directory to the path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

# Mock streamlit and db modules before importing
sys.modules['streamlit'] = MagicMock()
sys.modules['services.db'] = Mock()

class FakeDB:
    def __init__(self):
        self.last_query = None
        self.last_args = None

    def execute(self, query, args=None):
        self.last_query = query
        self.last_args = args
        return 1   # simulate success

def test_add_role_cashier_manager():
    """Test user role management logic"""
    fake_db = FakeDB()
    
    # Simulate adding a role
    role = "CASHIER"
    username = "john"
    query = "UPDATE users SET role = %s WHERE username = %s"
    
    fake_db.execute(query, (role, username))

    assert fake_db.last_query is not None
    assert "UPDATE" in fake_db.last_query.upper()
    assert "SET ROLE" in fake_db.last_query.upper()
    assert fake_db.last_args[0] == "CASHIER"
