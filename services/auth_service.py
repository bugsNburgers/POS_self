# US-013, US-014, US-017: Authentication and Authorization Service
import bcrypt
import json
import streamlit as st
from services import db

def hash_password(password):
    """Hash a password using bcrypt"""
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

def verify_password(password, password_hash):
    """Verify a password against a hash"""
    return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))

def require_login():
    """
    Require user to be logged in. Redirects to login if not authenticated.
    Returns the current user if logged in.
    """
    if 'user' not in st.session_state or st.session_state.user is None:
        st.error("🔒 Please login to access this page")
        st.info("👈 Use the sidebar to go back to the login page")
        st.stop()
    return st.session_state.user

def require_role(allowed_roles):
    """
    Require user to have one of the specified roles.
    
    Args:
        allowed_roles: List of allowed role names (e.g., ['MANAGER', 'CASHIER'])
    
    Returns:
        dict: Current user info if authorized
    
    Raises:
        Stops execution and shows error if unauthorized
    """
    user = require_login()
    
    if user['role_name'] not in allowed_roles:
        st.error(f"🚫 Access Denied")
        st.warning(f"This page requires one of the following roles: {', '.join(allowed_roles)}")
        st.info(f"Your role: **{user['role_name']}**")
        st.info("Please contact your manager if you need access to this feature.")
        st.stop()
    
    return user

def logout():
    """Logout the current user"""
    if 'user' in st.session_state and st.session_state.user:
        username = st.session_state.user.get('username', 'unknown')
        
        # Log audit
        try:
            db.execute(
                "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
                ('USER_LOGOUT', username, json.dumps({'timestamp': 'now'}))
            )
        except:
            pass  # Don't fail logout if audit fails
    
    # Clear all session state
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    
    st.success("✅ Logged out successfully!")
    st.rerun()

def authenticate_user(username, password):
    """Authenticate user and return user info"""
    user = db.fetch_one(
        """SELECT u.user_id, u.username, u.password_hash, u.full_name, u.is_active,
                  r.role_name
           FROM users u
           JOIN roles r ON u.role_id = r.role_id
           WHERE u.username = %s""",
        (username,)
    )
    
    if not user:
        return None
    
    if not user['is_active']:
        raise ValueError("User account is inactive")
    
    if not verify_password(password, user['password_hash']):
        return None
    
    # Update last login
    db.execute(
        "UPDATE users SET last_login = NOW() WHERE user_id = %s",
        (user['user_id'],)
    )
    
    # Log audit
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        ('USER_LOGIN', username, json.dumps({'user_id': user['user_id'], 'role': user['role_name']}))
    )
    
    return {
        'user_id': user['user_id'],
        'username': user['username'],
        'full_name': user['full_name'],
        'role_name': user['role_name']  # Fixed: was 'role', now 'role_name'
    }

def create_user(username, password, full_name, role_name, created_by_user_id=None):
    """Create a new user"""
    # Validate password strength
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long")
    
    # Get role_id
    role = db.fetch_one("SELECT role_id FROM roles WHERE role_name = %s", (role_name,))
    if not role:
        raise ValueError(f"Invalid role: {role_name}")
    
    # Check if username already exists
    existing = db.fetch_one("SELECT user_id FROM users WHERE username = %s", (username,))
    if existing:
        raise ValueError(f"Username '{username}' already exists")
    
    # Hash password
    password_hash = hash_password(password)
    
    # Insert user
    user_id = db.execute(
        """INSERT INTO users (username, password_hash, full_name, role_id)
           VALUES (%s, %s, %s, %s)""",
        (username, password_hash, full_name, role['role_id'])
    )
    
    # Log audit
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        ('USER_CREATED', 'system', json.dumps({
            'user_id': user_id,
            'username': username,
            'role': role_name,
            'created_by': created_by_user_id
        }))
    )
    
    return user_id

def check_permission(user_role, required_roles):
    """Check if user has required role"""
    if isinstance(required_roles, str):
        required_roles = [required_roles]
    
    return user_role in required_roles or user_role == 'ADMIN'

def request_discount_approval(receipt_id, discount_amount, requested_by_user_id, reason=""):
    """Create discount approval request"""
    request_id = db.execute(
        """INSERT INTO approval_requests 
           (request_type, receipt_id, requested_by, discount_amount, reason)
           VALUES (%s, %s, %s, %s, %s)""",
        ('DISCOUNT', receipt_id, requested_by_user_id, discount_amount, reason)
    )
    
    # Log audit
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        ('DISCOUNT_APPROVAL_REQUESTED', 'system', json.dumps({
            'request_id': request_id,
            'receipt_id': receipt_id,
            'amount': float(discount_amount)
        }))
    )
    
    return request_id

def request_void_approval(receipt_id, requested_by_user_id, reason=""):
    """Create void approval request"""
    request_id = db.execute(
        """INSERT INTO approval_requests 
           (request_type, receipt_id, requested_by, reason)
           VALUES (%s, %s, %s, %s)""",
        ('VOID', receipt_id, requested_by_user_id, reason)
    )
    
    # Log audit
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        ('VOID_APPROVAL_REQUESTED', 'system', json.dumps({
            'request_id': request_id,
            'receipt_id': receipt_id
        }))
    )
    
    return request_id

def approve_request(request_id, approved_by_user_id, approved=True):
    """Approve or reject an approval request"""
    # Get request details
    request = db.fetch_one(
        "SELECT request_type, receipt_id, discount_amount FROM approval_requests WHERE request_id = %s",
        (request_id,)
    )
    
    if not request:
        raise ValueError("Request not found")
    
    status = 'APPROVED' if approved else 'REJECTED'
    
    # Update request
    db.execute(
        """UPDATE approval_requests 
           SET status = %s, approved_by = %s, approved_at = NOW()
           WHERE request_id = %s""",
        (status, approved_by_user_id, request_id)
    )
    
    # Log audit
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        (f'{request["request_type"]}_{"APPROVED" if approved else "REJECTED"}', 
         'system', 
         json.dumps({
            'request_id': request_id,
            'receipt_id': request['receipt_id'],
            'approved_by': approved_by_user_id
        }))
    )
    
    return {
        'request_id': request_id,
        'status': status,
        'request_type': request['request_type'],
        'receipt_id': request['receipt_id']
    }

def get_pending_approvals():
    """Get all pending approval requests"""
    query = """
        SELECT a.request_id, a.request_type, a.receipt_id, a.discount_amount, 
               a.reason, a.requested_at,
               u.username as requested_by_username, u.full_name as requested_by_name
        FROM approval_requests a
        JOIN users u ON a.requested_by = u.user_id
        WHERE a.status = 'PENDING'
        ORDER BY a.requested_at ASC
    """
    return db.fetch_all(query)

def get_all_users():
    """Get all users with their roles"""
    query = """
        SELECT u.user_id, u.username, u.full_name, u.is_active, u.created_at, u.last_login,
               r.role_name
        FROM users u
        JOIN roles r ON u.role_id = r.role_id
        ORDER BY u.created_at DESC
    """
    return db.fetch_all(query)

def deactivate_user(user_id):
    """Deactivate a user"""
    db.execute("UPDATE users SET is_active = 0 WHERE user_id = %s", (user_id,))
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        ('USER_DEACTIVATED', 'system', json.dumps({'user_id': user_id}))
    )

def activate_user(user_id):
    """Activate a user"""
    db.execute("UPDATE users SET is_active = 1 WHERE user_id = %s", (user_id,))
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        ('USER_ACTIVATED', 'system', json.dumps({'user_id': user_id}))
    )
