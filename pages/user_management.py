"""
User and Role Management Page (US-013)
"""

import streamlit as st
from services import auth_service


def _show_user_details(user):
    """Render one user's details with management actions."""
    with st.expander(
        f"{'🟢' if user['is_active'] else '🔴'} "
        f"{user['username']} - {user['full_name']} ({user['role_name']})"
    ):
        col1, col2, col3 = st.columns(3)

        with col1:
            st.write(f"**User ID:** {user['user_id']}")
            st.write(f"**Username:** {user['username']}")
            st.write(f"**Full Name:** {user['full_name']}")

        with col2:
            st.write(f"**Role:** {user['role_name']}")
            st.write(f"**Status:** {'✅ Active' if user['is_active'] else '❌ Inactive'}")
            st.write(f"**Created:** {user['created_at']}")

        with col3:
            last_login = user['last_login'] or "Never"
            st.write(f"**Last Login:** {last_login}")

            if st.session_state.user['role_name'] == "MANAGER":
                if user["is_active"]:
                    if st.button(
                        "🔒 Deactivate",
                        key=f"deactivate_{user['user_id']}"
                    ):
                        _toggle_user(user, activate=False)
                else:
                    if st.button(
                        "🔓 Activate",
                        key=f"activate_{user['user_id']}"
                    ):
                        _toggle_user(user, activate=True)


def _toggle_user(user, activate=True):
    """Activate or deactivate a user."""
    try:
        if activate:
            auth_service.activate_user(user["user_id"])
            st.success(f"User {user['username']} activated")
        else:
            auth_service.deactivate_user(user["user_id"])
            st.success(f"User {user['username']} deactivated")
        st.rerun()
    except (ValueError, RuntimeError) as exc:
        st.error(f"Error: {exc}")


def _validate_password(pwd, confirm_pwd):
    """Validate password rules and return a list of errors."""
    errors = []

    if pwd != confirm_pwd:
        errors.append("Passwords do not match")

    if len(pwd) < 8:
        errors.append("Password must be at least 8 characters long")

    if not any(c.isupper() for c in pwd):
        errors.append("Password must contain at least one uppercase letter")

    if not any(c.islower() for c in pwd):
        errors.append("Password must contain at least one lowercase letter")

    if not any(c.isdigit() for c in pwd):
        errors.append("Password must contain at least one number")

    return errors


def _create_user_form():
    """Render and handle new-user creation form."""
    st.subheader("➕ Create New User")

    with st.form("create_user_form"):
        col1, col2 = st.columns(2)

        with col1:
            new_username = st.text_input("Username*", placeholder="e.g., john.doe")
            new_full_name = st.text_input("Full Name*", placeholder="e.g., John Doe")
            new_role = st.selectbox(
                "Role*",
                options=["CASHIER", "MANAGER", "AUDITOR"]
            )

        with col2:
            new_password = st.text_input(
                "Password*",
                type="password",
                help="Min 8 chars, include uppercase, lowercase, number."
            )
            confirm_password = st.text_input(
                "Confirm Password*",
                type="password",
            )

        st.divider()
        st.info(
            "**MANAGER** = full control\n"
            "**CASHIER** = POS operations\n"
            "**AUDITOR** = read-only reports/logs"
        )

        if st.form_submit_button("✅ Create User", type="primary"):
            if not new_username or not new_full_name or not new_password:
                st.error("All required fields must be filled")
                return

            errors = _validate_password(new_password, confirm_password)
            if errors:
                for err in errors:
                    st.error(err)
                return

            try:
                user_id = auth_service.create_user(
                    username=new_username,
                    password=new_password,
                    full_name=new_full_name,
                    role_name=new_role,
                    created_by_user_id=st.session_state.user["user_id"]
                )
                st.success(f"User '{new_username}' created! ID: {user_id}")
                st.balloons()
                st.rerun()
            except (ValueError, RuntimeError) as exc:
                st.error(f"❌ Error: {exc}")


def main():
    """Main User Management UI."""
    st.set_page_config(page_title="User Management", layout="wide")
    auth_service.require_role(["MANAGER"])

    st.header("👥 User & Role Management (US-013)")
    tab1, tab2 = st.tabs(["👤 Manage Users", "➕ Create New User"])

    with tab1:
        users = auth_service.get_all_users()
        if not users:
            st.info("No users found.")
        else:
            for u in users:
                _show_user_details(u)

        st.divider()
        st.subheader("📊 User Statistics")

        col1, col2, col3, col4 = st.columns(4)
        total_users = len(users)
        active = len([u for u in users if u["is_active"]])
        admins = len([u for u in users if u["role_name"] == "ADMIN"])
        managers = len([u for u in users if u["role_name"] == "MANAGER"])

        col1.metric("Total Users", total_users)
        col2.metric("Active", active)
        col3.metric("Admins", admins)
        col4.metric("Managers", managers)

    with tab2:
        _create_user_form()

    st.divider()


if __name__ == "__main__":
    main()
