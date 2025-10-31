import streamlit as st
from decimal import Decimal
from services import payment_service, cart_service

st.header("Payment (US-004) and Cancel/Void (US-005)")

# ensure we have a receipt and totals
if st.button("Prepare Receipt from Cart"):
    rid = payment_service.open_receipt_if_needed(st.session_state.cart, st.session_state.active_receipt_id)
    sub, disc, tax, total = payment_service.sync_totals_to_receipt(rid, st.session_state.cart)
    st.session_state.active_receipt_id = rid
    st.success(f"Receipt #{rid} prepared. Amount due ₹{total}")

if st.session_state.active_receipt_id:
    st.info(f"Active Receipt: {st.session_state.active_receipt_id}")

method = st.selectbox("Method", ["CASH","CARD","UPI"])
amount_due = st.text_input("Amount Due (auto if prepared)", value="")
tendered = st.text_input("Cash Tendered (only for CASH)", value="")

if st.button("Pay"):
    if not st.session_state.active_receipt_id:
        st.error("Prepare a receipt first.")
    else:
        # compute due from cart to avoid mismatch
        sub, disc, tax, total = cart_service.recalc_taxes_and_totals(st.session_state.cart)
        amt_due = total if not amount_due else Decimal(amount_due)
        try:
            if method == "CASH":
                res = payment_service.process_cash(st.session_state.active_receipt_id, amt_due, Decimal(tendered or "0"))
            else:
                res = payment_service.process_card_or_upi(st.session_state.active_receipt_id, amt_due, method)
            st.success(res)
        except Exception as e:
            st.error(str(e))

st.divider()
st.subheader("Cancel / Void Transaction (US-005)")

if st.button("Void Active Receipt"):
    if not st.session_state.active_receipt_id:
        st.error("No active receipt to void")
    else:
        from services import db
        # Do not change stock on VOID per typical POS rule
        db.execute("UPDATE receipts SET status='VOID' WHERE receipt_id=%s", (st.session_state.active_receipt_id,))
        db.execute("INSERT INTO audit_logs (action, user, meta) VALUES ('VOID_RECEIPT','cashier1', JSON_OBJECT('receipt_id', %s))", (st.session_state.active_receipt_id,))
        st.success(f"Receipt {st.session_state.active_receipt_id} voided.")
        st.session_state.active_receipt_id = None
        st.session_state.cart = []
