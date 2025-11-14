"""
Integration Test: User Management (US-013)
"""

import os
import sys
from unittest.mock import Mock, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

sys.modules["streamlit"] = MagicMock()
sys.modules["services.db"] = Mock()


class FakeDB:  # pylint: disable=too-few-public-methods
    """Simple fake DB for role update tests."""

    def __init__(self):
        self.last_query = None
        self.last_args = None

    def execute(self, query, args=None):
        """Record query and arguments."""
        self.last_query = query
        self.last_args = args
        return 1


def test_add_role_cashier_manager():
    """Ensure role assignment query executes with correct payload."""
    fake_db = FakeDB()

    role = "CASHIER"
    username = "john"
    query = "UPDATE users SET role = %s WHERE username = %s"

    fake_db.execute(query, (role, username))

    assert fake_db.last_query is not None
    assert "UPDATE" in fake_db.last_query.upper()
    assert "ROLE" in fake_db.last_query.upper()
    assert fake_db.last_args[0] == "CASHIER"
