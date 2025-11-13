import streamlit as st
from services import auth_service, db

st.set_page_config(page_title="Elevate POS - Login", layout="wide")

# Initialize session state
if "cart" not in st.session_state:
    st.session_state.cart = []
if "active_receipt_id" not in st.session_state:
    st.session_state.active_receipt_id = None
if "user" not in st.session_state:
    st.session_state.user = None

# If already logged in, show dashboard
if st.session_state.user:
    user = st.session_state.user
    
    # Header with logout button
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title(f"🏪 Elevate POS")
        st.subheader(f"Welcome, {user['full_name']} ({user['role_name']})")
    with col2:
        st.write("")  # Spacing
        if st.button("🚪 Logout", type="primary", use_container_width=True):
            auth_service.logout()
    
    st.markdown("---")
    
    # Role-based dashboard
    if user['role_name'] == 'MANAGER':
        st.success("✅ **Manager Access** - You have full system access")
        st.info("👈 **Use the sidebar to navigate:**")
        st.markdown("""
        - **📱 Cart** - Scan items and build orders
        - **💳 Payment** - Process payments and apply discounts
        - **🧾 Receipt** - View and print receipts
        - **📊 Reports and Returns** - Sales reports and process returns
        - **📥 Import Products** - Import products from CSV/JSON
        - **📦 Stock Management** - Manage inventory and stock alerts
        - **👥 User Management** - Manage system users
        - **✅ Approvals** - Approve discount and void requests
        - **📜 Activity Logs** - View system audit logs
        - **📈 System Monitoring** - Performance and error monitoring
        """)
        
    elif user['role_name'] == 'CASHIER':
        st.success("✅ **Cashier Access** - Point of Sale Operations")
        st.info("👈 **Use the sidebar to navigate:**")
        st.markdown("""
        - **📱 Cart** - Scan items and build orders
        - **💳 Payment** - Process payments (discounts >10% need Manager approval)
        - **🧾 Receipt** - View and print receipts
        - **📊 Reports and Returns** - View sales and process returns
        """)
        st.warning("⚠️ **Note:** Some features require Manager approval")
        
    elif user['role_name'] == 'AUDITOR':
        st.success("✅ **Auditor Access** - Audit and Compliance")
        st.info("👈 **Use the sidebar to navigate:**")
        st.markdown("""
        - **📜 Activity Logs** - View all system audit logs
        """)
        st.info("ℹ️ You have read-only access to audit logs")
    
    # DB connection status
    try:
        row = db.fetch_one("SELECT NOW() as ts")
        st.caption(f"✅ Database connected | Server time: {row['ts']}")
    except Exception as e:
        st.error(f"❌ Database connection failed: {e}")
    
    st.stop()

# Login page
st.title("🔐 Elevate POS - Login")
st.markdown("### Welcome to the Point of Sale System")

# Login tabs for different roles
tab1, tab2, tab3 = st.tabs(["👔 Manager", "💼 Cashier", "📋 Auditor"])

def login_form(expected_role, role_display_name):
    """Generic login form for a specific role"""
    st.markdown(f"#### {role_display_name} Login")
    
    with st.form(f"{expected_role}_login_form"):
        username = st.text_input("Username", key=f"{expected_role}_username")
        password = st.text_input("Password", type="password", key=f"{expected_role}_password")
        submit = st.form_submit_button("Login", use_container_width=True, type="primary")
        
        if submit:
            if not username or not password:
                st.error("Please enter both username and password")
                return
            
            try:
                user = auth_service.authenticate_user(username, password)
                
                if user:
                    # Verify role matches the selected tab
                    if user['role_name'] != expected_role:
                        st.error(f"❌ Access Denied")
                        st.warning(f"This is the {role_display_name} login. Your account role is: **{user['role_name']}**")
                        st.info(f"Please use the correct login tab for your role.")
                        return
                    
                    # Successful login
                    st.session_state.user = user
                    st.success(f"✅ Welcome {user['full_name']}!")
                    st.rerun()
                else:
                    st.error("❌ Invalid username or password")
                    
            except ValueError as e:
                st.error(f"❌ {str(e)}")
            except Exception as e:
                st.error(f"❌ Login failed: {str(e)}")

# Manager tab
with tab1:
    st.info("""
    **Manager Privileges:**
    - Full system access
    - User management
    - Approve discounts and voids
    - Access all reports and monitoring
    """)
    st.caption("Default login: `manager` / `password123`")
    login_form("MANAGER", "Manager")

# Cashier tab
with tab2:
    st.info("""
    **Cashier Privileges:**
    - Process sales and payments
    - Apply discounts ≤10%
    - Request approvals for >10% discounts
    - Process returns
    """)
    st.caption("Default login: `cashier` / `password123`")
    login_form("CASHIER", "Cashier")

# Auditor tab
with tab3:
    st.info("""
    **Auditor Privileges:**
    - Read-only access
    - View audit logs
    - Compliance reporting
    """)
    st.caption("Default login: `auditor` / `password123`")
    login_form("AUDITOR", "Auditor")

# Footer
st.markdown("---")
st.caption("🔒 Secure authentication with bcrypt password hashing | Elevate POS v2.0")

