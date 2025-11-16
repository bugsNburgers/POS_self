"""
System Tests for Authentication Flow
"""

import sys
from unittest.mock import Mock

sys.modules['streamlit'] = Mock()
sys.modules['services.db'] = Mock()

from services import auth_service  # noqa: E402


def test_authentication_system_has_all_functions():
    """Verify all authentication functions are available."""
    assert hasattr(auth_service, 'hash_password')
    assert hasattr(auth_service, 'verify_password')
    assert hasattr(auth_service, 'authenticate_user')
    assert hasattr(auth_service, 'create_user')
    assert hasattr(auth_service, 'check_permission')


def test_password_hashing_system_works():
    """Test password hashing system end-to-end."""
    pwd = "SystemTest123"
    hashed = auth_service.hash_password(pwd)
    assert auth_service.verify_password(pwd, hashed) is True
    assert auth_service.verify_password("wrong", hashed) is False


def test_permission_system_works():
    """Test permission system end-to-end."""
    assert auth_service.check_permission('ADMIN', 'anything') is True
    assert auth_service.check_permission('MANAGER', 'MANAGER') is True
    assert auth_service.check_permission('CASHIER', 'MANAGER') is False


def test_approval_system_has_all_functions():
    """Verify approval system functions exist."""
    assert hasattr(auth_service, 'request_discount_approval')
    assert hasattr(auth_service, 'request_void_approval')
    assert hasattr(auth_service, 'approve_request')
    assert hasattr(auth_service, 'get_pending_approvals')


def test_user_management_system_has_all_functions():
    """Verify user management functions exist."""
    assert hasattr(auth_service, 'get_all_users')
    assert hasattr(auth_service, 'activate_user')
    assert hasattr(auth_service, 'deactivate_user')
