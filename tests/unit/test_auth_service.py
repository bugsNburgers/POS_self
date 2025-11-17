"""
Unit tests for auth_service.py - Optimized for coverage
Tests core functions with proper mocking to achieve >75% coverage
"""

import pytest
from unittest.mock import patch, MagicMock
from services import auth_service


@patch('services.auth_service.db')
class TestAuthServiceCore:
    """Comprehensive tests for auth_service to maximize coverage"""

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

    def test_authenticate_user_success(self, mock_db):
        """Test successful authentication"""
        pwd = "ValidPass123"
        hashed = auth_service.hash_password(pwd)
        
        mock_db.fetch_one.return_value = {
            'user_id': 1, 'username': 'user1', 'password_hash': hashed,
            'full_name': 'User One', 'is_active': 1, 'role_name': 'CASHIER'
        }
        mock_db.execute.return_value = 1
        
        user = auth_service.authenticate_user('user1', pwd)
        assert user is not None
        assert user['username'] == 'user1'

    def test_authenticate_user_failures(self, mock_db):
        """Test authentication failure cases"""
        # Non-existent user
        mock_db.fetch_one.return_value = None
        assert auth_service.authenticate_user('nobody', 'pass') is None
        
        # Wrong password
        pwd = "CorrectPass123"
        hashed = auth_service.hash_password(pwd)
        mock_db.fetch_one.return_value = {
            'user_id': 2, 'username': 'user2', 'password_hash': hashed,
            'full_name': 'User Two', 'is_active': 1, 'role_name': 'CASHIER'
        }
        assert auth_service.authenticate_user('user2', 'WrongPass456') is None
        
        # Inactive user
        mock_db.fetch_one.return_value = {
            'user_id': 3, 'username': 'inactive', 'password_hash': hashed,
            'full_name': 'Inactive', 'is_active': 0, 'role_name': 'CASHIER'
        }
        with pytest.raises(ValueError, match="inactive"):
            auth_service.authenticate_user('inactive', pwd)

    def test_create_user(self, mock_db):
        """Test user creation with validation"""
        # Short password fails
        with pytest.raises(ValueError, match="8 characters"):
            auth_service.create_user('user', 'short', 'Name', 'CASHIER')
        
        # Invalid role fails
        mock_db.fetch_one.return_value = None
        with pytest.raises(ValueError, match="Invalid role"):
            auth_service.create_user('user', 'Password123', 'Name', 'BADROLE')
        
        # Duplicate username fails
        mock_db.fetch_one.side_effect = [{'role_id': 1}, {'user_id': 99}]
        with pytest.raises(ValueError, match="already exists"):
            auth_service.create_user('taken', 'Password123', 'Name', 'CASHIER')
        
        # Valid creation succeeds
        mock_db.fetch_one.side_effect = [{'role_id': 1}, None]
        mock_db.execute.return_value = 100
        user_id = auth_service.create_user('newuser', 'Password123', 'New User', 'CASHIER', 1)
        assert user_id == 100

    def test_user_management(self, mock_db):
        """Test get_all_users, activate, deactivate"""
        mock_db.fetch_all.return_value = [
            {'user_id': 1, 'username': 'u1', 'full_name': 'User 1', 'is_active': 1, 'role_name': 'CASHIER'}
        ]
        users = auth_service.get_all_users()
        assert len(users) == 1
        
        mock_db.execute.side_effect = [1, 1]
        auth_service.deactivate_user(1)
        assert mock_db.execute.called
        
        mock_db.execute.side_effect = [1, 1]
        auth_service.activate_user(1)
        assert mock_db.execute.called

    def test_approval_workflows(self, mock_db):
        """Test request and approve discount/void"""
        # Request discount
        mock_db.execute.side_effect = [100, 101]
        req_id = auth_service.request_discount_approval(1000, 50.0, 10, "reason")
        assert req_id == 100
        
        # Request void
        mock_db.execute.side_effect = [200, 201]
        void_id = auth_service.request_void_approval(2000, 20, "reason")
        assert void_id == 200
        
        # Approve discount
        mock_db.fetch_one.return_value = {
            'request_type': 'DISCOUNT', 'receipt_id': 1000, 'discount_amount': 50.0
        }
        mock_db.execute.side_effect = [1, 1]
        result = auth_service.approve_request(100, 30, True)
        assert result['status'] == 'APPROVED'
        
        # Approve void
        mock_db.fetch_one.return_value = {
            'request_type': 'VOID', 'receipt_id': 2000, 'discount_amount': None
        }
        mock_db.fetch_all.return_value = [{'product_id': 1, 'qty': 5}]
        mock_db.execute.side_effect = [1, 1, 1]
        result = auth_service.approve_request(200, 30, True)
        assert result['status'] == 'APPROVED'

    def test_approval_queries(self, mock_db):
        """Test get_pending_approvals and check_pending_approval"""
        mock_db.fetch_all.return_value = [
            {'request_id': 1, 'request_type': 'DISCOUNT', 'status': 'PENDING'}
        ]
        approvals = auth_service.get_pending_approvals()
        assert len(approvals) == 1
        
        mock_db.fetch_one.return_value = {'request_id': 1, 'status': 'PENDING'}
        pending = auth_service.check_pending_approval(1000)
        assert pending is not None

    def test_manager_overrides(self, mock_db):
        """Test manager override functions"""
        mock_db.execute.return_value = 1
        result = auth_service.manager_override_discount(1000, 100.0, 50, "Manager discount")
        assert result is True
        
        mock_db.fetch_all.return_value = [{'product_id': 1, 'qty': 5}]
        mock_db.execute.side_effect = [1, 1, 1]
        result = auth_service.manager_override_void(2000, 50, "Manager void")
        assert result is True
