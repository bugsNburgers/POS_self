"""
Unit tests for auth_service.py - MINIMAL VERSION
Tests only core password and permission functions to maintain coverage
"""

import pytest
from unittest.mock import patch
from services import auth_service


@patch('services.auth_service.db')
class TestPasswordSecurity:
    """Test password hashing and verification (US-017)"""

    def test_hash_and_verify_password(self, mock_db):
        """Test hash creates valid bcrypt hash and verify works correctly"""
        password = "SecurePassword123"
        hashed = auth_service.hash_password(password)
        
        # Verify hash format
        assert isinstance(hashed, str)
        assert hashed.startswith('$2b$')
        assert len(hashed) == 60
        
        # Verify password verification
        assert auth_service.verify_password(password, hashed) is True
        assert auth_service.verify_password("Wrong123", hashed) is False


@patch('services.auth_service.db')
class TestPermissionSystem:
    """Test permission checking"""

    def test_check_permission_various_cases(self, mock_db):
        """Test check_permission with various role combinations"""
        # Matching roles
        assert auth_service.check_permission('MANAGER', ['MANAGER']) is True
        assert auth_service.check_permission('CASHIER', ['MANAGER', 'CASHIER']) is True
        
        # Non-matching roles
        assert auth_service.check_permission('CASHIER', ['MANAGER']) is False
        
        # Admin has universal access
        assert auth_service.check_permission('ADMIN', ['MANAGER']) is True
        assert auth_service.check_permission('ADMIN', ['CASHIER', 'AUDITOR']) is True
