"""Activity logs viewer for auditing system events and user actions (US-015)."""
from datetime import datetime, timedelta
import pandas as pd
import streamlit as st
from services import logs_service, auth_service, db

# Require Manager or Auditor role
user = auth_service.require_role(['MANAGER', 'AUDITOR'])

st.set_page_config(page_title="Activity Logs", layout="wide")

st.header("📋 Activity Logs (US-015)")
st.write("View all system activities, transactions, and security events.")

# Tabs
tab1, tab2, tab3 = st.tabs(["📜 All Activity", "🔒 Security Events", "📊 Statistics"])

# Tab 1: All Activity Logs
with tab1:
    st.subheader("Activity Log Viewer")

    # Filters
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        start_date = st.date_input(
            "Start Date",
            value=datetime.now() - timedelta(days=7),
            max_value=datetime.now()
        )

    with col2:
        end_date = st.date_input(
            "End Date",
            value=datetime.now(),
            max_value=datetime.now()
        )

    with col3:
        action_filter = st.text_input(
            "Filter by Action",
            placeholder="e.g., PAYMENT"
        )

    with col4:
        user_filter = st.text_input(
            "Filter by User",
            placeholder="e.g., cashier1"
        )

    col1, col2 = st.columns([3, 1])

    with col1:
        limit = st.slider(
            "Number of Records",
            min_value=10,
            max_value=500,
            value=100,
            step=10
        )

    with col2:
        if st.button("🔍 Search", type="primary"):
            st.session_state.search_triggered = True

    # Get logs
    if st.button("📥 Export to CSV"):
        logs = logs_service.get_activity_logs(
            start_date=datetime.combine(start_date, datetime.min.time()),
            end_date=datetime.combine(end_date, datetime.max.time()),
            action_filter=action_filter if action_filter else None,
            user_filter=user_filter if user_filter else None,
            limit=limit
        )

        csv_data = logs_service.export_logs_csv(logs)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        st.download_button(
            label="Download CSV",
            data=csv_data,
            file_name=f"activity_logs_{timestamp}.csv",
            mime="text/csv"
        )

    st.divider()

    # Display logs
    logs = logs_service.get_activity_logs(
        start_date=datetime.combine(start_date, datetime.min.time()),
        end_date=datetime.combine(end_date, datetime.max.time()),
        action_filter=action_filter if action_filter else None,
        user_filter=user_filter if user_filter else None,
        limit=limit
    )

    if logs:
        st.write(f"**Showing {len(logs)} records**")

        for log in logs:
            EXPANDER_LABEL_LOG = (
                f"{log['at']} - {log['action']} by {log['user']}"
            )
            with st.expander(EXPANDER_LABEL_LOG):
                col1, col2 = st.columns([1, 2])

                with col1:
                    st.write(f"**Audit ID:** {log['audit_id']}")
                    st.write(f"**Action:** {log['action']}")
                    st.write(f"**User:** {log['user']}")
                    st.write(f"**Timestamp:** {log['at']}")

                with col2:
                    if log['meta']:
                        st.write("**Metadata:**")
                        st.json(log['meta'])
    else:
        st.info("No activity logs found for the selected criteria.")

# Tab 2: Security Events
with tab2:
    st.subheader("🔒 Security Events")

    days_filter = st.slider(
        "Show events from last N days",
        min_value=1,
        max_value=90,
        value=30
    )

    security_events = logs_service.get_security_events(days=days_filter)

    if security_events:
        st.write(f"**{len(security_events)} security events found**")

        # Group by event type
        login_events = [
            e for e in security_events if 'LOGIN' in e['action']
        ]
        user_mgmt_events = [
            e for e in security_events
            if 'USER_' in e['action'] and 'LOGIN' not in e['action']
        ]
        approval_events = [
            e for e in security_events if 'APPROVAL' in e['action']
        ]

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Login Events", len(login_events))
        with col2:
            st.metric("User Management", len(user_mgmt_events))
        with col3:
            st.metric("Approval Requests", len(approval_events))

        st.divider()

        # Display events
        for event in security_events:
            event_type_login = "LOGIN" in event['action']
            event_type_user = "USER_" in event['action']
            EVENT_TYPE = (
                "🔐" if event_type_login
                else "👤" if event_type_user
                else "✅"
            )

            EXPANDER_LABEL = (
                f"{EVENT_TYPE} {event['action']} - {event['at']}"
            )
            with st.expander(EXPANDER_LABEL):
                st.write(f"**User:** {event['user']}")
                st.write(f"**Action:** {event['action']}")
                st.write(f"**Timestamp:** {event['at']}")

                if event['meta']:
                    st.write("**Details:**")
                    st.json(event['meta'])
    else:
        st.success("No security events in the selected period.")

# Tab 3: Statistics
with tab3:
    st.subheader("📊 Activity Statistics")

    # Activity by action type
    action_stats = db.fetch_all("""
        SELECT action, COUNT(*) as count
        FROM audit_logs
        WHERE at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        GROUP BY action
        ORDER BY count DESC
        LIMIT 10
    """)

    if action_stats:
        st.subheader("Top 10 Activities (Last 7 Days)")

        df = pd.DataFrame(action_stats)
        st.bar_chart(df.set_index('action'))

    st.divider()

    # Activity by user
    user_stats = db.fetch_all("""
        SELECT user, COUNT(*) as activity_count
        FROM audit_logs
        WHERE at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        GROUP BY user
        ORDER BY activity_count DESC
        LIMIT 10
    """)

    if user_stats:
        st.subheader("Most Active Users (Last 7 Days)")
        st.dataframe(user_stats, use_container_width=True)

    st.divider()

    # Daily activity
    daily_stats = db.fetch_all("""
        SELECT DATE(at) as date, COUNT(*) as activity_count
        FROM audit_logs
        WHERE at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
        GROUP BY DATE(at)
        ORDER BY date DESC
    """)

    if daily_stats:
        st.subheader("Daily Activity (Last 30 Days)")

        df = pd.DataFrame(daily_stats)
        df['date'] = pd.to_datetime(df['date'])
        st.line_chart(df.set_index('date'))

st.divider()

# Info section
with st.expander("📖 About Activity Logs"):
    st.markdown("""
    ### 📋 Activity Log Features

    **What is Logged:**
    - User authentication (login/logout)
    - Transaction activities (sales, payments, returns)
    - Inventory changes (stock updates, imports)
    - Administrative actions (user creation, approvals)
    - Security events (failed logins, permission changes)

    **Log Details:**
    - **Audit ID**: Unique identifier for each log entry
    - **Action**: Type of activity performed
    - **User**: Who performed the action
    - **Timestamp**: When it occurred
    - **Metadata**: Additional context (JSON format)

    **Access Control:**
    - ✅ **Auditors**: Read-only access to all logs
    - ✅ **Managers/Admins**: Full access with export capabilities
    - ❌ **Cashiers**: No access to audit logs

    **Data Retention:**
    - Logs are retained indefinitely
    - Can be filtered and exported for compliance
    - All logs are immutable (cannot be edited or deleted)

    **Export Options:**
    - CSV format for external analysis
    - Filtered by date, user, or action type
    - Suitable for compliance reporting
    """)
