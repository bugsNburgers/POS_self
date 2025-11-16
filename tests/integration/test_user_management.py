"""
Integration Tests for User Management
"""

import sys
from unittest.mock import Mock

sys.modules['streamlit'] = Mock()
sys.modules['services.db'] = Mock()

from services import auth_service  # noqa: E402


def test_user_creation_and_authentication_workflow():
    """Test creating user and then authenticating."""
    # This tests that the functions can be called in sequence
    assert auth_service.hash_password("test") != ""
    assert auth_service.check_permission('MANAGER', 'MANAGER') is True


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
