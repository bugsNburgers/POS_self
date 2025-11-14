# US-013: User and Role Management
import streamlit as st
from services import auth_service, db

# Require Manager role only
user = auth_service.require_role(['MANAGER'])

st.set_page_config(page_title="User Management", layout="wide")

st.header("👥 User and Role Management (US-013)")

tab1, tab2 = st.tabs(["👤 Manage Users", "➕ Create New User"])

# Tab 1: View and Manage Users
with tab1:
    st.subheader("All Users")
    
    users = auth_service.get_all_users()
    
    if users:
        for user in users:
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
                    st.write(f"**Last Login:** {user['last_login'] if user['last_login'] else 'Never'}")
                    
                    # Manager actions
                    if st.session_state.user['role_name'] == 'MANAGER':
                        if user['is_active']:
                            if st.button(f"🔒 Deactivate", key=f"deactivate_{user['user_id']}"):
                                try:
                                    auth_service.deactivate_user(user['user_id'])
                                    st.success(f"User {user['username']} deactivated")
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"Error: {str(e)}")
                        else:
                            if st.button(f"🔓 Activate", key=f"activate_{user['user_id']}"):
                                try:
                                    auth_service.activate_user(user['user_id'])
                                    st.success(f"User {user['username']} activated")
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"Error: {str(e)}")
    else:
        st.info("No users found.")
    
    # User statistics
    st.divider()
    st.subheader("📊 User Statistics")
    
    col1, col2, col3, col4 = st.columns(4)
    
    total_users = len(users)
    active_users = len([u for u in users if u['is_active']])
    admins = len([u for u in users if u['role_name'] == 'ADMIN'])
    managers = len([u for u in users if u['role_name'] == 'MANAGER'])
    
    with col1:
        st.metric("Total Users", total_users)
    with col2:
        st.metric("Active Users", active_users)
    with col3:
        st.metric("Admins", admins)
    with col4:
        st.metric("Managers", managers)

# Tab 2: Create New User
with tab2:
    st.subheader("➕ Create New User")
    
    # Only Managers can create new users
    with st.form("create_user_form"):
        col1, col2 = st.columns(2)
        
        with col1:
            new_username = st.text_input("Username*", placeholder="e.g., john.doe")
            new_full_name = st.text_input("Full Name*", placeholder="e.g., John Doe")
            new_role = st.selectbox("Role*", options=["CASHIER", "MANAGER", "AUDITOR"])
        
        with col2:
            new_password = st.text_input("Password*", type="password", 
                                        help="Min 8 characters, include uppercase, lowercase, number")
            confirm_password = st.text_input("Confirm Password*", type="password")
        
        st.divider()
        
        # Role permissions info
        st.info(f"""
        **Role Permissions:**
        - **MANAGER**: Manage inventory, approve voids, view reports, manage users
        - **CASHIER**: Process sales and payments
        - **AUDITOR**: View-only access to logs and reports
        """)
        
        submitted = st.form_submit_button("✅ Create User", type="primary")
        
        if submitted:
            # Validation
            errors = []
            
            if not new_username or not new_full_name or not new_password:
                errors.append("All fields marked with * are required")
            
            if new_password != confirm_password:
                errors.append("Passwords do not match")
            
            if len(new_password) < 8:
                errors.append("Password must be at least 8 characters long")
            
            if not any(c.isupper() for c in new_password):
                errors.append("Password must contain at least one uppercase letter")
            
            if not any(c.islower() for c in new_password):
                errors.append("Password must contain at least one lowercase letter")
            
            if not any(c.isdigit() for c in new_password):
                errors.append("Password must contain at least one number")
            
            if errors:
                for error in errors:
                    st.error(error)
            else:
                try:
                    user_id = auth_service.create_user(
                        username=new_username,
                        password=new_password,
                        full_name=new_full_name,
                        role_name=new_role,
                        created_by_user_id=st.session_state.user['user_id']
                    )
                    st.success(f"✅ User '{new_username}' created successfully! User ID: {user_id}")
                    st.balloons()
                    st.rerun()
                except ValueError as e:
                    st.error(f"❌ Error: {str(e)}")
                except Exception as e:
                    st.error(f"❌ Unexpected error: {str(e)}")

st.divider()

# Role descriptions
with st.expander("📖 Role Descriptions and Permissions"):
    st.markdown("""
    ### 🔐 Role-Based Access Control
    
    | Role | Permissions | Use Case |
    |------|------------|----------|
    | **MANAGER** | Full system access, user management, inventory, approve voids, reports | Store managers |
    | **CASHIER** | Process sales, handle payments, basic operations | Frontline staff |
    | **AUDITOR** | Read-only access to logs, reports, and transactions | Compliance and auditing |
    
    ### 🔒 Security Features
    - Passwords are hashed using bcrypt with salt
    - No plain text passwords stored
    - Minimum 8 characters required
    - Must include uppercase, lowercase, and numbers
    - All authentication events are logged
    """)
