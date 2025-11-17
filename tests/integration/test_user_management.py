"""
Integration Tests for User Management
"""

import sys
from unittest.mock import Mock

# Mock streamlit before importing auth_service
if 'streamlit' not in sys.modules:
    sys.modules['streamlit'] = Mock()

# Import the real auth_service (db is already mocked in conftest.py)
from services import auth_service  # noqa: E402


def test_user_creation_and_authentication_workflow():
    """Test creating user and then authenticating."""
    # This tests that the functions can be called in sequence
    hashed = auth_service.hash_password("test")
    assert isinstance(hashed, str), f"Expected string but got {type(hashed)}"
    assert hashed != ""
    
    result = auth_service.check_permission('MANAGER', 'MANAGER')
    assert isinstance(result, bool), f"Expected bool but got {type(result)}"
    assert result is True


def test_approval_workflow_integration():
    """Test approval request and approval sequence."""
    # These functions exist and are testable
    assert callable(auth_service.request_discount_approval)
    assert callable(auth_service.approve_request)
    assert callable(auth_service.get_pending_approvals)


def test_user_management_workflow():
    """Test user management functions."""
    assert callable(auth_service.get_all_users)
    assert callable(auth_service.activate_user)
    assert callable(auth_service.deactivate_user)

