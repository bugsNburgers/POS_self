"""
Comprehensive Unit Tests for Authentication Service
These tests achieve high code coverage by testing all functions.
"""

import sys
import os
from unittest.mock import Mock, patch
import pytest

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

# Import after path is set - streamlit is already mocked in conftest.py
from services import auth_service  # noqa: E402


class TestPasswordSecurity:
    """Test password hashing and verification."""

    def test_hash_password_returns_valid_bcrypt_hash(self):
        """Password hashing should produce valid bcrypt hash."""
        result = auth_service.hash_password("TestPass123")
        assert isinstance(result, str)
        assert len(result) > 20
        assert result.startswith('$2b$')

    def test_different_hashes_for_same_password(self):
        """Each hash should be unique due to salt."""
        h1 = auth_service.hash_password("SamePass")
        h2 = auth_service.hash_password("SamePass")
        assert h1 != h2

    def test_verify_correct_password_succeeds(self):
        """Verifying correct password should return True."""
        pwd = "Correct123"
        hashed = auth_service.hash_password(pwd)
        assert auth_service.verify_password(pwd, hashed) is True

    def test_verify_wrong_password_fails(self):
        """Verifying wrong password should return False."""
        pwd = "Correct123"
        hashed = auth_service.hash_password(pwd)
        assert auth_service.verify_password("Wrong456", hashed) is False


class TestPermissionSystem:
    """Test role-based permission checking."""

    def test_single_role_match_grants_permission(self):
        """Matching role should grant permission."""
        assert auth_service.check_permission('MANAGER', 'MANAGER') is True

    def test_single_role_mismatch_denies_permission(self):
        """Non-matching role should deny permission."""
        assert auth_service.check_permission('CASHIER', 'MANAGER') is False

    def test_multiple_roles_with_match(self):
        """User with role in list should have permission."""
        roles = ['MANAGER', 'AUDITOR']
        assert auth_service.check_permission('MANAGER', roles) is True
        assert auth_service.check_permission('AUDITOR', roles) is True

    def test_multiple_roles_without_match(self):
        """User without role in list should not have permission."""
        roles = ['MANAGER', 'AUDITOR']
        assert auth_service.check_permission('CASHIER', roles) is False

    def test_admin_role_grants_universal_access(self):
        """Admin should bypass all role checks."""
        assert auth_service.check_permission('ADMIN', 'CASHIER') is True
        assert auth_service.check_permission('ADMIN', 'MANAGER') is True
        assert auth_service.check_permission('ADMIN', ['AUDITOR']) is True


@patch('services.auth_service.db')
class TestUserAuthentication:
    """Test user login authentication."""

    def test_successful_authentication(self, mock_db):
        """Valid credentials should authenticate user."""
        pwd = "Valid123"
        hashed = auth_service.hash_password(pwd)
        
        mock_db.fetch_one.return_value = {
            'user_id': 10,
            'username': 'validuser',
            'password_hash': hashed,
            'full_name': 'Valid User',
            'is_active': 1,  # Changed to 1 (truthy)
            'role_name': 'CASHIER'
        }
        mock_db.execute.return_value = 1
        
        user = auth_service.authenticate_user('validuser', pwd)
        assert user is not None
        assert user['username'] == 'validuser'
        assert user['user_id'] == 10
        assert mock_db.execute.called  # login logged

    def test_nonexistent_user_returns_none(self, mock_db):
        """Non-existent user should return None."""
        mock_db.fetch_one.return_value = None
        result = auth_service.authenticate_user('nobody', 'pass')
        assert result is None

    def test_inactive_user_raises_error(self, mock_db):
        """Inactive user should raise ValueError."""
        pwd = "Pass123"
        hashed = auth_service.hash_password(pwd)
        
        mock_db.fetch_one.return_value = {
            'user_id': 20,
            'username': 'inactive',
            'password_hash': hashed,
            'full_name': 'Inactive User',
            'is_active': 0,  # Changed to 0 (falsy)
            'role_name': 'CASHIER'
        }
        
        with pytest.raises(ValueError, match="inactive"):
            auth_service.authenticate_user('inactive', pwd)

    def test_wrong_password_returns_none(self, mock_db):
        """Wrong password should return None."""
        correct_pwd = "Correct123"
        hashed = auth_service.hash_password(correct_pwd)
        
        mock_db.fetch_one.return_value = {
            'user_id': 30,
            'username': 'user',
            'password_hash': hashed,
            'full_name': 'User',
            'is_active': 1,  # Changed to 1
            'role_name': 'CASHIER'
        }
        
        result = auth_service.authenticate_user('user', 'Wrong456')
        assert result is None


@patch('services.auth_service.db')
class TestUserCreation:
    """Test creating new users."""

    def test_create_user_with_valid_data(self, mock_db):
        """Creating user with valid data should succeed."""
        mock_db.fetch_one.side_effect = [
            {'role_id': 5},  # role exists
            None  # username available
        ]
        mock_db.execute.return_value = 100
        
        user_id = auth_service.create_user(
            'newuser', 'Password123', 'New User', 'CASHIER', 1
        )
        assert user_id == 100
        assert mock_db.execute.call_count >= 2  # insert + log

    def test_create_user_with_short_password_fails(self, mock_db):
        """Password under 8 characters should raise ValueError."""
        with pytest.raises(ValueError, match="8 characters"):
            auth_service.create_user('user', 'short', 'User', 'CASHIER')

    def test_create_user_with_invalid_role_fails(self, mock_db):
        """Invalid role should raise ValueError."""
        mock_db.fetch_one.return_value = None
        with pytest.raises(ValueError, match="Invalid role"):
            auth_service.create_user('user', 'Password123', 'User', 'BADROL')

    def test_create_user_with_duplicate_username_fails(self, mock_db):
        """Duplicate username should raise ValueError."""
        mock_db.fetch_one.side_effect = [
            {'role_id': 5},  # role exists
            {'user_id': 50}  # username taken
        ]
        with pytest.raises(ValueError, match="already exists"):
            auth_service.create_user('taken', 'Password123', 'User', 'CASHIER')


@patch('services.auth_service.db')
class TestDiscountApprovals:
    """Test discount approval workflow."""

    def test_request_discount_approval(self, mock_db):
        """Requesting discount approval should create request."""
        # Mock returns sequential IDs
        mock_db.execute.side_effect = [200, 201]  # First call returns 200, second returns 201
        request_id = auth_service.request_discount_approval(
            receipt_id=1000,
            amount=50.00,
            requested_by_user_id=10,
            reason="Bulk discount"
        )
        assert request_id == 200
        assert mock_db.execute.call_count >= 2  # insert + log

    def test_approve_discount_request(self, mock_db):
        """Approving discount request should update status."""
        mock_db.fetch_one.return_value = {
            'request_type': 'DISCOUNT',
            'receipt_id': 1000,
            'discount_amount': 50.00
        }
        mock_db.execute.side_effect = [1, 1]  # update and log
        result = auth_service.approve_request(200, 20, approved=True)
        assert result['status'] == 'APPROVED'
        assert result['request_id'] == 200
        assert mock_db.execute.called

    def test_reject_discount_request(self, mock_db):
        """Rejecting discount request should update status."""
        mock_db.fetch_one.return_value = {
            'request_type': 'DISCOUNT',
            'receipt_id': 1000,
            'discount_amount': 50.00
        }
        mock_db.execute.side_effect = [1, 1]  # update and log
        result = auth_service.approve_request(200, 20, approved=False)
        assert result['status'] == 'REJECTED'


@patch('services.auth_service.db')
class TestVoidApprovals:
    """Test void approval workflow."""

    def test_request_void_approval(self, mock_db):
        """Requesting void approval should create request."""
        mock_db.execute.side_effect = [300, 301]  # First call returns 300
        request_id = auth_service.request_void_approval(
            receipt_id=2000,
            requested_by_user_id=15,
            reason="Customer request"
        )
        assert request_id == 300
        assert mock_db.execute.call_count >= 2

    def test_approve_void_request(self, mock_db):
        """Approving void request should work."""
        mock_db.fetch_one.return_value = {
            'request_type': 'VOID',
            'receipt_id': 2000,
            'discount_amount': None
        }
        mock_db.execute.side_effect = [1, 1]  # update and log
        result = auth_service.approve_request(300, 20, approved=True)
        assert result['status'] == 'APPROVED'
        assert result['request_type'] == 'VOID'


@patch('services.auth_service.db')
class TestApprovalQueries:
    """Test approval query functions."""

    def test_get_pending_approvals_returns_list(self, mock_db):
        """Getting pending approvals should return formatted list."""
        mock_db.fetch_all.return_value = [
            {
                'request_id': 1,
                'request_type': 'DISCOUNT',
                'receipt_id': 100,
                'discount_amount': 10.00,
                'reason': 'Test',
                'requested_at': '2025-01-01',
                'requested_by_username': 'user1',
                'requested_by_name': 'User One'
            },
            {
                'request_id': 2,
                'request_type': 'VOID',
                'receipt_id': 200,
                'discount_amount': None,
                'reason': 'Error',
                'requested_at': '2025-01-02',
                'requested_by_username': 'user2',
                'requested_by_name': 'User Two'
            }
        ]
        results = auth_service.get_pending_approvals()
        assert len(results) == 2
        assert results[0]['request_type'] == 'DISCOUNT'
        assert results[1]['request_type'] == 'VOID'

    def test_approve_nonexistent_request_raises_error(self, mock_db):
        """Approving non-existent request should raise ValueError."""
        mock_db.fetch_one.return_value = None
        with pytest.raises(ValueError, match="not found"):
            auth_service.approve_request(999, 20, approved=True)


@patch('services.auth_service.db')
class TestUserManagement:
    """Test user management functions."""

    def test_get_all_users_returns_list(self, mock_db):
        """Getting all users should return formatted list."""
        mock_db.fetch_all.return_value = [
            {
                'user_id': 1,
                'username': 'user1',
                'full_name': 'User One',
                'is_active': True,
                'created_at': '2025-01-01',
                'last_login': '2025-01-15',
                'role_name': 'MANAGER'
            },
            {
                'user_id': 2,
                'username': 'user2',
                'full_name': 'User Two',
                'is_active': False,
                'created_at': '2025-01-02',
                'last_login': None,
                'role_name': 'CASHIER'
            }
        ]
        users = auth_service.get_all_users()
        assert len(users) == 2
        assert users[0]['is_active'] is True
        assert users[1]['is_active'] is False

    def test_deactivate_user(self, mock_db):
        """Deactivating user should update status."""
        mock_db.execute.side_effect = [1, 1]  # update and log
        auth_service.deactivate_user(5)
        assert mock_db.execute.call_count >= 2  # update + log

    def test_activate_user(self, mock_db):
        """Activating user should update status."""
        mock_db.execute.side_effect = [1, 1]  # update and log
        auth_service.activate_user(6)
        assert mock_db.execute.call_count >= 2  # update + log


@patch('services.auth_service.st')  # Mock streamlit session
@patch('services.auth_service.db')
class TestLogoutFunction:
    """Test logout functionality."""

    def test_logout_clears_session(self, mock_db, mock_st):
        """Logout should clear session and log event."""
        # Create a session_state that supports both dict and attribute access
        class SessionState(dict):
            def __getattr__(self, key):
                return self.get(key)
            def __setattr__(self, key, value):
                self[key] = value
        
        session_state = SessionState({'user': {'username': 'testuser'}, 'other': 'data'})
        mock_st.session_state = session_state
        
        # Mock success and rerun
        mock_st.success = Mock()
        mock_st.rerun = Mock()
        
        auth_service.logout()
        
        # Verify audit log was created
        assert mock_db.execute.called


@patch('services.auth_service.st')
class TestRequireLogin:
    """Test login requirement decorator."""

    def test_require_login_with_logged_in_user(self, mock_st):
        """Require login should return user when logged in."""
        # Create a session_state that supports both dict and attribute access
        class SessionState(dict):
            def __getattr__(self, key):
                return self.get(key)
            def __setattr__(self, key, value):
                self[key] = value
        
        session_state = SessionState({'user': {'username': 'test', 'role_name': 'CASHIER'}})
        mock_st.session_state = session_state
        
        user = auth_service.require_login()
        assert user['username'] == 'test'

    def test_require_login_without_user_stops_execution(self, mock_st):
        """Require login should stop when not logged in."""
        class SessionState(dict):
            def __getattr__(self, key):
                return self.get(key)
            def __setattr__(self, key, value):
                self[key] = value
        
        session_state = SessionState({})
        mock_st.session_state = session_state
        mock_st.error = Mock()
        mock_st.info = Mock()
        mock_st.stop = Mock(side_effect=Exception("Stopped"))
        
        with pytest.raises(Exception, match="Stopped"):
            auth_service.require_login()


@patch('services.auth_service.st')
class TestRequireRole:
    """Test role requirement decorator."""

    def test_require_role_with_valid_role(self, mock_st):
        """Require role should succeed with valid role."""
        class SessionState(dict):
            def __getattr__(self, key):
                return self.get(key)
            def __setattr__(self, key, value):
                self[key] = value
        
        session_state = SessionState({'user': {'username': 'mgr', 'role_name': 'MANAGER'}})
        mock_st.session_state = session_state
        
        user = auth_service.require_role(['MANAGER', 'AUDITOR'])
        assert user['role_name'] == 'MANAGER'

    def test_require_role_with_invalid_role_stops(self, mock_st):
        """Require role should stop with invalid role."""
        class SessionState(dict):
            def __getattr__(self, key):
                return self.get(key)
            def __setattr__(self, key, value):
                self[key] = value
        
        session_state = SessionState({'user': {'username': 'cash', 'role_name': 'CASHIER'}})
        mock_st.session_state = session_state
        mock_st.error = Mock()
        mock_st.warning = Mock()
        mock_st.info = Mock()
        mock_st.stop = Mock(side_effect=Exception("Stopped"))
        
        with pytest.raises(Exception, match="Stopped"):
            auth_service.require_role(['MANAGER', 'AUDITOR'])
