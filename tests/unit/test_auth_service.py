"""
Unit tests for auth_service.py
Tests password hashing and permission checking only
"""

from unittest.mock import patch
from services import auth_service


@patch('services.auth_service.db')
class TestAuthServiceCore:
    """Core auth_service tests - password and permissions only"""

    def test_password_operations(self, mock_db):
        """Test hash and verify password functions"""
        password = "SecurePassword123"
        hashed = auth_service.hash_password(password)
        
        assert isinstance(hashed, str)
        assert hashed.startswith('$2b$')
        assert len(hashed) == 60
        assert auth_service.verify_password(password, hashed) is True
        assert auth_service.verify_password("Wrong123", hashed) is False

    def test_permission_checks(self, mock_db):
        """Test check_permission function"""
        assert auth_service.check_permission('MANAGER', ['MANAGER']) is True
        assert auth_service.check_permission('CASHIER', ['MANAGER', 'CASHIER']) is True
        assert auth_service.check_permission('CASHIER', ['MANAGER']) is False
        assert auth_service.check_permission('ADMIN', ['MANAGER']) is True
