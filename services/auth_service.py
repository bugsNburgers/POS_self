"""
Authentication and Authorization Service (US-013, US-014, US-017)
"""

import json
import bcrypt
import streamlit as st  # noqa: E402
from services import db


def hash_password(password):
    """Hash a password using bcrypt."""
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(password, password_hash):
    """Verify a password against a hash."""
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def require_login():
    """Require the user to be logged in or stop and redirect."""
    if "user" not in st.session_state or st.session_state.user is None:
        st.error("🔒 Please login to access this page")
        st.info("Use the sidebar to go back to login")
        st.stop()
    return st.session_state.user


def require_role(allowed_roles):
    """
    Allow access only if user has one of the required roles.

    Args:
        allowed_roles (list[str]): valid roles.

    Returns:
        dict: current user info
    """
    user = require_login()
    role = user["role_name"]

    if role not in allowed_roles:
        st.error("🚫 Access Denied")
        st.warning(f"Requires one of: {', '.join(allowed_roles)}")
        st.info(f"Your role: {role}")
        st.stop()

    return user


def logout():
    """Log out the current user and clear state."""
    if "user" in st.session_state and st.session_state.user:
        username = st.session_state.user.get("username", "unknown")

        try:
            db.execute(
                "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
                ("USER_LOGOUT", username, json.dumps({"timestamp": "now"})),
            )
        except (ValueError, RuntimeError):
            pass

    for key in list(st.session_state.keys()):
        del st.session_state[key]

    st.success("Logged out successfully!")
    st.rerun()


def authenticate_user(username, password):
    """Validate user credentials and return user info if valid."""
    user = db.fetch_one(
        """
        SELECT u.user_id, u.username, u.password_hash, u.full_name, u.is_active,
               r.role_name
        FROM users u
        JOIN roles r ON u.role_id = r.role_id
        WHERE u.username = %s
        """,
        (username,),
    )

    if not user:
        return None

    if not user["is_active"]:
        raise ValueError("User account is inactive")

    if not verify_password(password, user["password_hash"]):
        return None

    db.execute("UPDATE users SET last_login = NOW() WHERE user_id = %s", (user["user_id"],))

    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        (
            "USER_LOGIN",
            username,
            json.dumps({"user_id": user["user_id"], "role": user["role_name"]}),
        ),
    )

    return {
        "user_id": user["user_id"],
        "username": user["username"],
        "full_name": user["full_name"],
        "role_name": user["role_name"],
    }


def create_user(username, password, full_name, role_name, created_by_user_id=None):
    """Create a new user entry."""
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters")

    role = db.fetch_one("SELECT role_id FROM roles WHERE role_name = %s", (role_name,))
    if not role:
        raise ValueError(f"Invalid role: {role_name}")

    existing = db.fetch_one("SELECT user_id FROM users WHERE username = %s", (username,))
    if existing:
        raise ValueError(f"Username '{username}' already exists")

    password_hash = hash_password(password)

    user_id = db.execute(
        """
        INSERT INTO users (username, password_hash, full_name, role_id)
        VALUES (%s, %s, %s, %s)
        """,
        (username, password_hash, full_name, role["role_id"]),
    )

    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        (
            "USER_CREATED",
            "system",
            json.dumps(
                {
                    "user_id": user_id,
                    "username": username,
                    "role": role_name,
                    "created_by": created_by_user_id,
                }
            ),
        ),
    )

    return user_id


def check_permission(user_role, required_roles):
    """Return whether user has permission based on required roles."""
    if isinstance(required_roles, str):
        required_roles = [required_roles]
    return user_role in required_roles or user_role == "ADMIN"


def request_discount_approval(receipt_id, amount, requested_by_user_id, reason=""):
    """Create a discount approval request."""
    request_id = db.execute(
        """
        INSERT INTO approval_requests
        (request_type, receipt_id, requested_by, discount_amount, reason)
        VALUES (%s, %s, %s, %s, %s)
        """,
        ("DISCOUNT", receipt_id, requested_by_user_id, amount, reason),
    )

    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        (
            "DISCOUNT_APPROVAL_REQUESTED",
            "system",
            json.dumps({
                "request_id": request_id,
                "receipt_id": receipt_id,
                "amount": float(amount)
            }),
        ),
    )

    return request_id


def request_void_approval(receipt_id, requested_by_user_id, reason=""):
    """Create a void approval request."""
    request_id = db.execute(
        """
        INSERT INTO approval_requests
        (request_type, receipt_id, requested_by, reason)
        VALUES (%s, %s, %s, %s)
        """,
        ("VOID", receipt_id, requested_by_user_id, reason),
    )

    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        (
            "VOID_APPROVAL_REQUESTED",
            "system",
            json.dumps({"request_id": request_id, "receipt_id": receipt_id}),
        ),
    )

    return request_id


def approve_request(request_id, approved_by_user_id, approved=True):
    """Approve or reject a request."""
    request = db.fetch_one(
        (
            "SELECT request_type, receipt_id, discount_amount "
            "FROM approval_requests WHERE request_id = %s"
        ),
        (request_id,),
    )
    if not request:
        raise ValueError("Request not found")

    status = "APPROVED" if approved else "REJECTED"

    db.execute(
        """
        UPDATE approval_requests
        SET status = %s, approved_by = %s, approved_at = NOW()
        WHERE request_id = %s
        """,
        (status, approved_by_user_id, request_id),
    )

    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        (
            f"{request['request_type']}_{status}",
            "system",
            json.dumps(
                {
                    "request_id": request_id,
                    "receipt_id": request["receipt_id"],
                    "approved_by": approved_by_user_id,
                }
            ),
        ),
    )

    return {
        "request_id": request_id,
        "status": status,
        "request_type": request["request_type"],
        "receipt_id": request["receipt_id"],
    }


def get_pending_approvals():
    """Retrieve all pending requests."""
    query = """
        SELECT a.request_id, a.request_type, a.receipt_id, a.discount_amount,
               a.reason, a.requested_at,
               u.username AS requested_by_username, u.full_name AS requested_by_name
        FROM approval_requests a
        JOIN users u ON a.requested_by = u.user_id
        WHERE a.status = 'PENDING'
        ORDER BY a.requested_at ASC
    """
    return db.fetch_all(query)


def get_all_users():
    """Return all users."""
    query = """
        SELECT u.user_id, u.username, u.full_name, u.is_active, u.created_at, u.last_login,
               r.role_name
        FROM users u
        JOIN roles r ON u.role_id = r.role_id
        ORDER BY u.created_at DESC
    """
    return db.fetch_all(query)


def deactivate_user(user_id):
    """Deactivate a user."""
    db.execute("UPDATE users SET is_active = 0 WHERE user_id = %s", (user_id,))
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        ("USER_DEACTIVATED", "system", json.dumps({"user_id": user_id})),
    )


def activate_user(user_id):
    """Activate a user."""
    db.execute("UPDATE users SET is_active = 1 WHERE user_id = %s", (user_id,))
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        ("USER_ACTIVATED", "system", json.dumps({"user_id": user_id})),
    )
