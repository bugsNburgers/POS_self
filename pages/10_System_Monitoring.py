"""System Monitoring UI (US-016, US-019).

This Streamlit page presents performance metrics, error logs, and basic
system health information. The file intentionally keeps presentation
logic here; business logic lives in `services`.
"""

# Module-level pylint disables: these are presentation-heavy pages and some
# import-resolution issues arise in CI when evaluating the 'services' package.
# We keep logic intact and silence stylistic checks that don't affect runtime.
# pylint: disable=import-error,C0301,C0303,C0103,W0718,C0411,W0611,W1309

import streamlit as st
from services import monitoring_service, auth_service  # pylint: disable=import-error

# Require Manager role only
user = auth_service.require_role(['MANAGER'])

st.set_page_config(page_title="System Monitoring", layout="wide")

st.header("📊 System Monitoring (US-016, US-019)")

tab1, tab2, tab3 = st.tabs([
    "⚡ Performance Metrics", 
    "❌ Error Logs",
    "📈 System Health"
])

# Tab 1: Performance Metrics (US-016)
with tab1:
    st.subheader("⚡ Transaction Performance (US-016)")
    st.write("Monitoring transaction completion times. Target: 90% of transactions within 5 seconds.")
    
    # Time period filter
    days_filter = st.selectbox("Show statistics for", [1, 7, 14, 30], index=1, format_func=lambda x: f"Last {x} day{'s' if x > 1 else ''}")
    
    try:
        # Get performance stats
        perf_stats = monitoring_service.get_performance_stats(days=days_filter)
        
        if perf_stats:
            # Overall metrics
            st.subheader("📊 Overall Performance")
            
            total_transactions = sum(stat['total_transactions'] for stat in perf_stats)
            avg_duration = sum(stat['avg_duration'] * stat['total_transactions'] for stat in perf_stats) / total_transactions if total_transactions > 0 else 0
            within_5s = sum(stat['within_5s_percent'] * stat['total_transactions'] for stat in perf_stats) / total_transactions if total_transactions > 0 else 0
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric("Total Transactions", f"{total_transactions:,}")
            
            with col2:
                st.metric(
                    "Avg Response Time", 
                    f"{avg_duration:.0f} ms",
                    delta=f"{avg_duration - 5000:.0f} ms from target" if avg_duration > 0 else None,
                    delta_color="inverse"
                )
            
            with col3:
                st.metric(
                    "Within 5s Target",
                    f"{within_5s:.1f}%",
                    delta=f"{within_5s - 90:.1f}%" if within_5s > 0 else None,
                    delta_color="normal" if within_5s >= 90 else "inverse"
                )
            
            # Performance alert
            if within_5s < 90:
                st.error(f"⚠️ **Performance Alert**: Only {within_5s:.1f}% of transactions complete within 5 seconds (Target: 90%)")
            else:
                st.success(f"✅ **Performance Good**: {within_5s:.1f}% of transactions complete within target")
            
            st.divider()
            
            # Per transaction type
            st.subheader("Performance by Transaction Type")
            
            for stat in perf_stats:
                with st.expander(f"{stat['transaction_type']} - {stat['total_transactions']} transactions"):
                    col1, col2, col3, col4 = st.columns(4)
                    
                    with col1:
                        st.metric("Avg Duration", f"{stat['avg_duration']:.0f} ms")
                    with col2:
                        st.metric("Min Duration", f"{stat['min_duration']:.0f} ms")
                    with col3:
                        st.metric("Max Duration", f"{stat['max_duration']:.0f} ms")
                    with col4:
                        st.metric("Within 5s", f"{stat['within_5s_percent']:.1f}%")
                    
                    # Progress bar
                    st.progress(min(stat['within_5s_percent'] / 100, 1.0))
        
        else:
            st.info("No performance data available for the selected period.")
        
        st.divider()
        
        # Slow transactions
        st.subheader("🐌 Slow Transactions (>5 seconds)")
        
        threshold = st.slider("Show transactions slower than (ms)", 1000, 10000, 5000, 500)
        
        slow_transactions = monitoring_service.get_slow_transactions(threshold_ms=threshold, limit=20)
        
        if slow_transactions:
            st.warning(f"Found {len(slow_transactions)} slow transactions")
            st.dataframe(
                slow_transactions,
                use_container_width=True,
                column_config={
                    "duration_ms": st.column_config.NumberColumn(
                        "Duration (ms)",
                        format="%d ms"
                    ),
                    "created_at": st.column_config.DatetimeColumn(
                        "Timestamp",
                        format="DD/MM/YYYY HH:mm:ss"
                    )
                }
            )
        else:
            st.success("No slow transactions found!")
    
    except Exception as e:
        st.error(f"Error loading performance data: {str(e)}")

# Tab 2: Error Logs (US-019)
with tab2:
    st.subheader("❌ Error and Exception Logs (US-019)")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        severity_filter = st.multiselect(
            "Filter by Severity",
            options=['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'],
            default=['HIGH', 'CRITICAL']
        )
    
    with col2:
        show_resolved = st.checkbox("Show Resolved Errors", value=False)
    
    limit = st.slider("Number of errors to show", 10, 100, 50, 10)
    
    try:
        # Get recent errors
        all_errors = monitoring_service.get_recent_errors(limit=limit)
        
        # Filter by severity and resolved status
        errors = [
            e for e in all_errors 
            if (not severity_filter or e['severity'] in severity_filter)
            and (show_resolved or not e['is_resolved'])
        ]
        
        if errors:
            st.error(f"**{len(errors)} errors found**")
            
            # Severity distribution
            col1, col2, col3, col4 = st.columns(4)
            
            critical_count = len([e for e in errors if e['severity'] == 'CRITICAL'])
            high_count = len([e for e in errors if e['severity'] == 'HIGH'])
            medium_count = len([e for e in errors if e['severity'] == 'MEDIUM'])
            low_count = len([e for e in errors if e['severity'] == 'LOW'])
            
            with col1:
                st.metric("🔴 Critical", critical_count)
            with col2:
                st.metric("🟠 High", high_count)
            with col3:
                st.metric("🟡 Medium", medium_count)
            with col4:
                st.metric("🟢 Low", low_count)
            
            st.divider()
            
            # Display errors
            for error in errors:
                severity_emoji = {
                    'CRITICAL': '🔴',
                    'HIGH': '🟠',
                    'MEDIUM': '🟡',
                    'LOW': '🟢'
                }
                
                status_emoji = '✅' if error['is_resolved'] else '❌'
                
                with st.expander(
                    f"{severity_emoji.get(error['severity'], '⚪')} {status_emoji} "
                    f"#{error['error_id']} - {error['error_type']} - {error['created_at']}"
                ):
                    st.write(f"**Error Type:** {error['error_type']}")
                    st.write(f"**Severity:** {error['severity']}")
                    st.write(f"**Status:** {'Resolved ✅' if error['is_resolved'] else 'Unresolved ❌'}")
                    st.write(f"**Timestamp:** {error['created_at']}")
                    
                    st.error(f"**Message:** {error['error_message']}")
                    
                    # Mark as resolved button
                    if not error['is_resolved']:
                        if st.button(f"Mark as Resolved", key=f"resolve_{error['error_id']}"):
                            try:
                                monitoring_service.resolve_error(error['error_id'])
                                st.success("Error marked as resolved!")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Failed to resolve: {str(e)}")
        else:
            st.success("✅ No errors found matching the criteria!")
        
        st.divider()
        
        # Error statistics
        st.subheader("📊 Error Statistics")
        
        error_stats = monitoring_service.get_error_stats(days=7)
        
        if error_stats:
            st.dataframe(
                error_stats,
                use_container_width=True,
                column_config={
                    "error_count": "Total Errors",
                    "resolved_count": "Resolved"
                }
            )
        else:
            st.info("No error statistics available.")
    
    except Exception as e:
        st.error(f"Error loading error logs: {str(e)}")

# Tab 3: System Health
with tab3:
    st.subheader("📈 System Health Dashboard")
    
    try:
        from services import db
        
        # Database health
        st.subheader("💾 Database Status")
        
        col1, col2, col3 = st.columns(3)
        
        # Count records
        total_products = db.fetch_one("SELECT COUNT(*) as count FROM products")['count']
        total_receipts = db.fetch_one("SELECT COUNT(*) as count FROM receipts")['count']
        total_users = db.fetch_one("SELECT COUNT(*) as count FROM users")['count']
        
        with col1:
            st.metric("Products", total_products)
        with col2:
            st.metric("Receipts", total_receipts)
        with col3:
            st.metric("Users", total_users)
        
        st.divider()
        
        # Recent activity
        st.subheader("🔄 Recent System Activity")
        
        recent_logs = db.fetch_all("""
            SELECT action, COUNT(*) as count
            FROM audit_logs
            WHERE at >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
            GROUP BY action
            ORDER BY count DESC
            LIMIT 5
        """)
        
        if recent_logs:
            st.write("**Top Activities (Last 24 Hours)**")
            for log in recent_logs:
                st.write(f"- {log['action']}: {log['count']} times")
        
        st.divider()
        
        # System uptime info
        st.subheader("⏱️ System Information")
        st.info("""
        **System Status:** 🟢 Operational
        
        **Features Monitored:**
        - ⚡ Transaction performance (US-016)
        - ❌ Error tracking (US-019)
        - 📊 Database health
        - 🔒 Security events
        - 📈 Activity trends
        """)
    
    except Exception as e:
        st.error(f"Error loading system health data: {str(e)}")

st.divider()

# Information
with st.expander("📖 About System Monitoring"):
    st.markdown("""
    ### ⚡ Performance Monitoring (US-016)
    
    **Target:** 90% of transactions complete within 5 seconds
    
    **Metrics Tracked:**
    - Average response time
    - Minimum/maximum durations
    - Percentage within target
    - Transaction type breakdown
    
    **Performance Logging:**
    - All transactions are automatically timed
    - Results stored in `performance_logs` table
    - Historical data available for analysis
    
    ---
    
    ### ❌ Error Logging (US-019)
    
    **What is Logged:**
    - Exception type and message
    - Stack trace for debugging
    - Associated user and receipt (if applicable)
    - Severity level (LOW, MEDIUM, HIGH, CRITICAL)
    - Timestamp
    
    **Error Severities:**
    - 🔴 **CRITICAL**: System failures, data corruption
    - 🟠 **HIGH**: Major features broken, transactions failed
    - 🟡 **MEDIUM**: Minor issues, degraded performance
    - 🟢 **LOW**: Warnings, non-critical issues
    
    **Resolution Tracking:**
    - Errors can be marked as resolved
    - Resolution timestamp recorded
    - Statistics track resolution rates
    """)
