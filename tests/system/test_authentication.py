"""
System Tests for Authentication Flow
"""

import sys
from unittest.mock import Mock, MagicMock

# Mock streamlit before importing auth_service
if 'streamlit' not in sys.modules:
    sys.modules['streamlit'] = Mock()

# Import the real auth_service (db is already mocked in conftest.py)
from services import auth_service  # noqa: E402


def test_authentication_system_has_all_functions():
    """Verify all authentication functions are available."""
    assert hasattr(auth_service, 'hash_password')
    assert hasattr(auth_service, 'verify_password')
    assert hasattr(auth_service, 'authenticate_user')
    assert hasattr(auth_service, 'create_user')
    assert hasattr(auth_service, 'check_permission')
    assert callable(auth_service.hash_password)
    assert callable(auth_service.verify_password)
    assert callable(auth_service.check_permission)


def test_password_hashing_system_works():
    """Test password hashing system end-to-end."""
    pwd = "SystemTest123"
    hashed = auth_service.hash_password(pwd)
    # Check that hash_password returns a string (not a Mock)
    assert isinstance(hashed, str), f"Expected string but got {type(hashed)}"
    assert len(hashed) > 20
    # Verify password
    result = auth_service.verify_password(pwd, hashed)
    assert isinstance(result, bool), f"Expected bool but got {type(result)}"
    assert result is True
    assert auth_service.verify_password("wrong", hashed) is False


def test_permission_system_works():
    """Test permission system end-to-end."""
    result_admin = auth_service.check_permission('ADMIN', 'anything')
    assert isinstance(result_admin, bool), f"Expected bool but got {type(result_admin)}"
    assert result_admin is True
    
    result_manager = auth_service.check_permission('MANAGER', 'MANAGER')
    assert isinstance(result_manager, bool), f"Expected bool but got {type(result_manager)}"
    assert result_manager is True
    
    result_cashier = auth_service.check_permission('CASHIER', 'MANAGER')
    assert isinstance(result_cashier, bool), f"Expected bool but got {type(result_cashier)}"
    assert result_cashier is False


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

