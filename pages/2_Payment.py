import streamlit as st
from decimal import Decimal
from services import db
from services import payment_service
from services.cart_service import recalc_taxes_and_totals

st.header("Payment (US-004) and Cancel/Void (US-005)")

# --- Active receipt state -----------------------------------------------------
rid = st.session_state.get("active_receipt_id")
cart = st.session_state.get("cart", [])

colA, colB = st.columns(2)
with colA:
    if st.button("Prepare Receipt from Cart", type="primary"):
        # Create receipt if missing and push snapshot; then sync totals
        rid = payment_service.open_receipt_if_needed(cart, st.session_state.get("active_receipt_id"))
        recalc_taxes_and_totals(cart)  # ensure cart lines have gst_amount and line_total
        payment_service.sync_totals_to_receipt(rid, cart)
        st.session_state["active_receipt_id"] = rid
        st.success(f"Active Receipt: {rid}")

with colB:
    if st.session_state.get("active_receipt_id"):
        st.info(f"Active Receipt: {st.session_state['active_receipt_id']}")
    else:
        st.warning("No active receipt yet.")

# --- Cart preview for the active receipt -------------------------------------
if rid:
    rows = payment_service.get_receipt_cart_preview(rid)
    if rows:
        st.subheader("Cart Preview (snapshot on receipt)")
        st.dataframe(rows, use_container_width=True)

# --- Amount due from receipts head -------------------------------------------
amount_due = Decimal("0.00")
if rid:
    head = db.fetch_one("SELECT grand_total, status FROM receipts WHERE receipt_id=%s", (rid,))
    if head:
        amount_due = Decimal(str(head["grand_total"]))
        st.caption(f"Receipt Status: {head['status']}  |  Amount Due: ₹{amount_due}")

# --- Payment form -------------------------------------------------------------
st.subheader("Make Payment")

method = st.selectbox("Payment Method", options=["CASH", "CARD", "UPI"], index=0)

amt_readonly = st.text_input("Amount Due (auto)", value=str(amount_due), disabled=True)

cash_tendered = None
if method == "CASH":
    cash_tendered = st.number_input("Cash Tendered (for CASH only)", min_value=0.0, step=1.0, value=float(amount_due) if amount_due else 0.0)

if st.button("Pay"):
    try:
        if not rid:
            st.error("No active receipt. Click 'Prepare Receipt from Cart' first.")
        else:
            if method == "CASH":
                if cash_tendered is None:
                    st.error("Enter Cash Tendered.")
                else:
                    res = payment_service.process_cash(rid, amount_due, Decimal(str(cash_tendered)))
                    # Clear session cart on success
                    st.session_state["cart"] = []
                    st.success(f"Paid ₹{amount_due} via CASH. Change: ₹{res['change']}")
            else:
                res = payment_service.process_card_or_upi(rid, amount_due, method)
                if res["status"] == "APPROVED":
                    st.session_state["cart"] = []
                    st.success(f"Paid ₹{amount_due} via {method}")
                else:
                    st.error(f"{method} payment declined.")
    except Exception as e:
        st.error(str(e))

st.divider()
st.subheader("Void Current Receipt")

if st.button("Void Active Receipt", type="secondary"):
    try:
        if not rid:
            st.error("No active receipt to void.")
        else:
            payment_service.void_receipt(rid)
            # Do not clear DB items; just mark VOID. Keep cart as-is for operator to retry if needed.
            st.session_state["active_receipt_id"] = None
            st.success(f"Receipt {rid} has been VOIDed.")
    except Exception as e:
        st.error(str(e))
