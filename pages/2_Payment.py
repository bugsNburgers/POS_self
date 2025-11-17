"""Payment page for processing transactions and void approvals (US-004, US-014)."""
from decimal import Decimal
import streamlit as st
from services import db, auth_service, approval_service
from services import payment_service
from services.cart_service import recalc_taxes_and_totals

# Require login and role check
user = auth_service.require_role(['CASHIER', 'MANAGER'])

st.header("💳 Payment (US-004) and Void Approval (US-014)")
st.info(
    "💡 **Note:** To apply discounts, please use the **Cart** "
    "page before making payment."
)

# --- Active receipt state -----------------------------------------------------
rid = st.session_state.get("active_receipt_id")
cart = st.session_state.get("cart", [])

colA, colB = st.columns(2)
with colA:
    if st.button("📝 Prepare Receipt from Cart", type="primary"):
        # Create receipt if missing and push snapshot; then sync totals
        rid = payment_service.open_receipt_if_needed(
            cart, st.session_state.get("active_receipt_id")
        )
        # Ensure cart lines have gst_amount and line_total
        recalc_taxes_and_totals(cart)
        payment_service.sync_totals_to_receipt(rid, cart)
        st.session_state["active_receipt_id"] = rid
        st.success(f"✅ Active Receipt: {rid}")

with colB:
    if st.session_state.get("active_receipt_id"):
        st.info(f"📋 Active Receipt: {st.session_state['active_receipt_id']}")
    else:
        st.warning("⚠️ No active receipt yet.")

# --- Cart preview for the active receipt -------------------------------------
if rid:
    rows = payment_service.get_receipt_cart_preview(rid)
    if rows:
        st.subheader("🛒 Cart Preview (snapshot on receipt)")
        st.dataframe(rows, use_container_width=True)

# --- Amount due from receipts head -------------------------------------------
amount_due = Decimal("0.00")
subtotal = Decimal("0.00")
current_discount = Decimal("0.00")

if rid:
    head = db.fetch_one(
        "SELECT subtotal, discount_total, tax_total, grand_total, status "
        "FROM receipts WHERE receipt_id=%s",
        (rid,)
    )
    if head:
        subtotal = Decimal(str(head["subtotal"]))
        current_discount = Decimal(str(head["discount_total"]))
        amount_due = Decimal(str(head["grand_total"]))
        st.caption(
            f"Status: {head['status']} | Subtotal: ₹{subtotal} | "
            f"Discount: ₹{current_discount} | Tax: ₹{head['tax_total']} | "
            f"**Total: ₹{amount_due}**"
        )

# --- PAYMENT SECTION ----------------------------------------------------------
st.markdown("---")
st.subheader("💳 Make Payment")

method = st.selectbox("Payment Method", options=["CASH", "CARD", "UPI"], index=0)

amt_readonly = st.text_input("Amount Due (auto)", value=str(amount_due), disabled=True)

cash_tendered = None
if method == "CASH":
    cash_tendered = st.number_input(
        "Cash Tendered (for CASH only)",
        min_value=0.0,
        step=1.0,
        value=float(amount_due) if amount_due else 0.0
    )

if st.button("💰 Pay Now", type="primary"):
    try:
        if not rid:
            st.error("No active receipt. Click 'Prepare Receipt from Cart' first.")
        else:
            if method == "CASH":
                if cash_tendered is None:
                    st.error("Enter Cash Tendered.")
                else:
                    res = payment_service.process_cash(
                        rid, amount_due, Decimal(str(cash_tendered))
                    )
                    # Clear session cart on success
                    st.session_state["cart"] = []
                    st.success(
                        f"✅ Paid ₹{amount_due} via CASH. "
                        f"Change: ₹{res['change']}"
                    )
                    st.balloons()
            else:
                res = payment_service.process_card_or_upi(rid, amount_due, method)
                if res["status"] == "APPROVED":
                    st.session_state["cart"] = []
                    st.success(f"✅ Paid ₹{amount_due} via {method}")
                    st.balloons()
                else:
                    st.error(f"❌ {method} payment declined.")
    except ValueError as e:
        st.error(str(e))

# --- VOID SECTION (US-014) ----------------------------------------------------
st.markdown("---")
st.subheader("🚫 Void Receipt (US-014)")

void_reason = st.text_area(
    "Reason for Void",
    placeholder="e.g., Customer cancelled, Wrong items, etc.",
    help="Required to void receipt"
)

col_void1, col_void2 = st.columns(2)

with col_void1:
    # Cashier requests void approval
    if st.button(
        "📋 Request Void Approval",
        type="secondary",
        disabled=not rid or user['role_name'] == 'MANAGER'
    ):
        if not rid:
            st.error("No active receipt to void")
        elif not void_reason.strip():
            st.error("Please provide a reason for voiding")
        else:
            try:
                request_id = approval_service.request_void_approval(
                    rid, user['user_id'], void_reason
                )
                st.success(f"✅ Void request created (Request ID: {request_id})")
                st.info(
                    "Please ask a Manager to approve this request "
                    "in the Approvals page"
                )
            except ValueError as e:
                st.error(f"Error requesting void: {e}")

with col_void2:
    # Manager can void directly
    if st.button(
        "🚫 Void Receipt (Manager Override)",
        type="secondary",
        disabled=not rid or user['role_name'] != 'MANAGER'
    ):
        if not rid:
            st.error("No active receipt to void")
        elif not void_reason.strip():
            st.error("Please provide a reason for voiding")
        else:
            try:
                approval_service.manager_override_void(
                    rid, user['user_id'], void_reason
                )
                st.session_state["active_receipt_id"] = None
                st.success(
                    f"✅ Manager Override: Receipt {rid} has been VOIDED"
                )
                st.rerun()
            except ValueError as e:
                st.error(str(e))

# Role info
if user['role_name'] == 'CASHIER':
    st.info(
        "ℹ️ **Cashier:** You can request void approval. "
        "Managers can void directly."
    )
elif user['role_name'] == 'MANAGER':
    st.info(
        "ℹ️ **Manager:** You can void receipts directly without approval."
    )
