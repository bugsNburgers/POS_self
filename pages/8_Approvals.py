"""Manager dashboard for approving/rejecting discount and void requests (US-014)."""
import streamlit as st
from services import auth_service, approval_service

# Require Manager role only
user = auth_service.require_role(['MANAGER'])

st.title("✅ Approvals - Manager Dashboard (US-014)")
st.markdown("### Discount & Void Approval Management")

# Tabs
tab1, tab2 = st.tabs(["📋 Pending Approvals", "📜 Approval History"])

# TAB 1: PENDING APPROVALS
with tab1:
    st.header("Pending Approval Requests")

    pending = approval_service.get_pending_approvals()

    if not pending:
        st.info("✅ No pending approval requests")
    else:
        st.success(f"📊 **{len(pending)} pending request(s)**")

        for req in pending:
            request_id = req['request_id']
            request_type = req['request_type']
            receipt_id = req['receipt_id']

            EXPANDER_TITLE = (
                f"🔔 {request_type} Request #{request_id} - "
                f"Receipt #{receipt_id}"
            )
            with st.expander(EXPANDER_TITLE, expanded=True):
                col1, col2 = st.columns([2, 1])

                with col1:
                    st.markdown(f"**Request Type:** {request_type}")
                    st.markdown(f"**Receipt ID:** {receipt_id}")
                    REQUESTER_INFO = (
                        f"**Requested By:** {req['full_name']} "
                        f"(@{req['requested_by_name']})"
                    )
                    st.markdown(REQUESTER_INFO)
                    st.markdown(f"**Requested At:** {req['requested_at']}")
                    reason_text = req['reason'] or 'No reason provided'
                    st.markdown(f"**Reason:** {reason_text}")

                    if request_type == 'DISCOUNT':
                        discount_amt = float(req['discount_amount'] or 0)
                        subtotal = float(req['subtotal'] or 0)
                        discount_pct = (
                            (discount_amt / subtotal * 100)
                            if subtotal > 0 else 0
                        )

                        st.markdown(f"**Discount Amount:** ₹{discount_amt:.2f}")
                        st.markdown(
                            f"**Discount Percentage:** {discount_pct:.1f}%"
                        )

                        threshold = approval_service.DISCOUNT_THRESHOLD_PERCENT
                        if discount_pct > threshold:
                            st.warning(f"⚠️ Exceeds {threshold}% threshold")

                    # Receipt details
                    st.markdown("---")
                    st.markdown("**Receipt Details:**")
                    col_a, col_b, col_c, col_d = st.columns(4)
                    with col_a:
                        st.metric("Subtotal", f"₹{req['subtotal']:.2f}")
                    with col_b:
                        st.metric(
                            "Current Discount",
                            f"₹{req['discount_total']:.2f}"
                        )
                    with col_c:
                        st.metric("Tax", f"₹{req['tax_total']:.2f}")
                    with col_d:
                        st.metric("Total", f"₹{req['grand_total']:.2f}")

                with col2:
                    st.markdown("**Actions:**")

                    # Approve button
                    APPROVE_KEY = f"approve_{request_id}"
                    if st.button(
                        "✅ Approve",
                        key=APPROVE_KEY,
                        type="primary",
                        use_container_width=True
                    ):
                        result = approval_service.approve_request(
                            request_id,
                            user['user_id']
                        )
                        if result['success']:
                            st.success(f"✅ {result['message']}")
                            st.rerun()
                        else:
                            st.error(f"❌ {result['message']}")

                    # Reject button
                    REJECT_KEY = f"reject_{request_id}"
                    if st.button(
                        "❌ Reject",
                        key=REJECT_KEY,
                        type="secondary",
                        use_container_width=True
                    ):
                        st.session_state[f'rejecting_{request_id}'] = True

                    # Rejection reason input (appears after clicking reject)
                    if st.session_state.get(
                        f'rejecting_{request_id}',
                        False
                    ):
                        reject_reason = st.text_area(
                            "Rejection Reason (Optional)",
                            key=f"reject_reason_{request_id}",
                            placeholder="Why are you rejecting this request?"
                        )

                        col_confirm, col_cancel = st.columns(2)
                        with col_confirm:
                            CONFIRM_KEY = f"confirm_reject_{request_id}"
                            if st.button(
                                "Confirm Reject",
                                key=CONFIRM_KEY,
                                type="primary"
                            ):
                                result = approval_service.reject_request(
                                    request_id,
                                    user['user_id'],
                                    reject_reason
                                )
                                if result['success']:
                                    st.success(f"✅ {result['message']}")
                                    del st.session_state[
                                        f'rejecting_{request_id}'
                                    ]
                                    st.rerun()
                                else:
                                    st.error(f"❌ {result['message']}")

                        with col_cancel:
                            CANCEL_KEY = f"cancel_reject_{request_id}"
                            if st.button("Cancel", key=CANCEL_KEY):
                                del st.session_state[
                                    f'rejecting_{request_id}'
                                ]
                                st.rerun()

# TAB 2: APPROVAL HISTORY
with tab2:
    st.header("Approval History")

    # Filters
    col_f1, col_f2, col_f3 = st.columns(3)

    with col_f1:
        filter_type = st.selectbox(
            "Request Type",
            options=["All", "DISCOUNT", "VOID"],
            key="filter_type"
        )

    with col_f2:
        filter_status = st.selectbox(
            "Status",
            options=["All", "APPROVED", "REJECTED"],
            key="filter_status"
        )

    with col_f3:
        limit = st.number_input(
            "Show Records",
            min_value=10,
            max_value=200,
            value=50,
            step=10
        )

    # Get history
    req_type_filter = None if filter_type == "All" else filter_type
    status_filter = None if filter_status == "All" else filter_status

    history = approval_service.get_approval_history(
        limit=limit,
        request_type=req_type_filter,
        status=status_filter
    )

    if not history:
        st.info("📭 No approval history found")
    else:
        st.success(f"📊 **{len(history)} record(s) found**")

        # Statistics
        col_s1, col_s2, col_s3, col_s4 = st.columns(4)
        total_requests = len(history)
        approved_count = sum(1 for h in history if h['status'] == 'APPROVED')
        rejected_count = sum(1 for h in history if h['status'] == 'REJECTED')
        discount_count = sum(
            1 for h in history if h['request_type'] == 'DISCOUNT'
        )

        with col_s1:
            st.metric("Total Requests", total_requests)
        with col_s2:
            approval_pct = f"{approved_count/total_requests*100:.0f}%"
            st.metric("Approved", approved_count, approval_pct)
        with col_s3:
            rejection_pct = f"{rejected_count/total_requests*100:.0f}%"
            st.metric("Rejected", rejected_count, rejection_pct)
        with col_s4:
            st.metric("Discounts", discount_count)

        st.markdown("---")

        # Display history records
        for record in history:
            STATUS_EMOJI = (
                "✅" if record['status'] == 'APPROVED' else "❌"
            )
            TYPE_EMOJI = (
                "💰" if record['request_type'] == 'DISCOUNT' else "🚫"
            )

            EXPANDER_LABEL = (
                f"{STATUS_EMOJI} {TYPE_EMOJI} {record['request_type']} "
                f"#{record['request_id']} - {record['status']}"
            )
            with st.expander(EXPANDER_LABEL, expanded=False):
                col1, col2 = st.columns(2)

                with col1:
                    st.markdown(f"**Receipt ID:** {record['receipt_id']}")
                    REQUESTER_DISPLAY = (
                        f"**Requested By:** {record['requester_name']} "
                        f"(@{record['requested_by_name']})"
                    )
                    st.markdown(REQUESTER_DISPLAY)
                    st.markdown(
                        f"**Requested At:** {record['requested_at']}"
                    )

                    if (record['request_type'] == 'DISCOUNT' and
                            record['discount_amount']):
                        discount_display = (
                            f"**Discount Amount:** "
                            f"₹{record['discount_amount']:.2f}"
                        )
                        st.markdown(discount_display)

                    reason_display = (
                        record['reason'] or 'No reason provided'
                    )
                    st.markdown(f"**Reason:** {reason_display}")

                with col2:
                    st.markdown(f"**Status:** {record['status']}")
                    if record['approved_by_name']:
                        APPROVER_DISPLAY = (
                            f"**Approved/Rejected By:** "
                            f"{record['approver_name']} "
                            f"(@{record['approved_by_name']})"
                        )
                        st.markdown(APPROVER_DISPLAY)
                    else:
                        st.markdown("**Approved/Rejected By:** N/A")
                    st.markdown(
                        f"**Processed At:** {record['approved_at']}"
                    )

st.markdown("---")
THRESHOLD_INFO = "≤10%"
st.caption(
    f"ℹ️ Only Managers can access this page | "
    f"Threshold for auto-approval: {THRESHOLD_INFO}"
)
