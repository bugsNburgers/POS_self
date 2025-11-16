# pages/1_Cart.py
import streamlit as st
from decimal import Decimal
from services import cart_service

st.set_page_config(page_title="Cart")

# session bootstrap
if "cart" not in st.session_state:
    st.session_state.cart = []
if "active_receipt_id" not in st.session_state:
    st.session_state.active_receipt_id = None

st.header("Cart")
colA, colB = st.columns(2)
with colA:
    sku = st.text_input("Add by SKU (US-001)")
with colB:
    qty = st.number_input("Qty", min_value=1, value=1, step=1)

if st.button("Add Item"):
    try:
        cart_service.add_to_session_cart(st.session_state.cart, sku.strip(), int(qty))
        st.success("Added")
    except Exception as e:
        st.error(str(e))

if st.session_state.cart:
    st.subheader("Current Cart")
    st.table(st.session_state.cart)

st.divider()
st.subheader("Update Quantity / Discount (US-002)")
sku_u = st.text_input("SKU to update qty")
qty_u = st.number_input("New qty", min_value=1, max_value=999, value=1, step=1)
if st.button("Update Qty"):
    try:
        it = cart_service.update_item_qty(st.session_state.cart, sku_u, qty_u)
        st.success(f"Updated qty: {it['name']} → {it['qty']}")
    except Exception as e:
        st.error(str(e))

sku_d = st.text_input("SKU to discount")
disc = st.number_input("Discount amount (₹)", min_value=0.0, value=0.0, step=1.0)
if st.button("Apply Discount"):
    try:
        it = cart_service.apply_line_discount(st.session_state.cart, sku_d, Decimal(str(disc)))
        st.success(f"Discount applied to {it['name']}")
    except Exception as e:
        st.error(str(e))

st.divider()
st.subheader("Calculate GST & Totals (US-003)")
if st.button("Recalculate Taxes & Totals"):
    try:
        sub, dsc, tax, total = cart_service.recalc_taxes_and_totals(st.session_state.cart)
        st.success(f"Subtotal ₹{sub} | Discount ₹{dsc} | Tax ₹{tax} | Grand Total ₹{total}")
    except Exception as e:
        st.error(str(e))
