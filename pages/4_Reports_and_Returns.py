import streamlit as st
from decimal import Decimal
from services import report_service

st.header("Reports & Returns")
st.subheader("Daily Sales (US-007)")

date_str = st.date_input("Select date").strftime("%Y-%m-%d")
if st.button("Run Daily Report"):
    data = report_service.daily_sales(date_str)
    st.success(f"{data['transactions']} paid receipts | Gross ₹{data['gross_sales']} | Tax ₹{data['tax_collected']}")
    if data["rows"]:
        st.table(data["rows"])

from services import return_service

st.divider()
st.subheader("Return by Receipt (US-008)")

rid_r = st.text_input("Original Receipt ID", value="")
sku_r = st.text_input("Return SKU", value="")
qty_r = st.number_input("Return Qty", min_value=1, value=1, step=1)
note_r = st.text_input("Return Note", value="")

if st.button("Process Return"):
    try:
        items = [{"sku": sku_r, "qty": qty_r}]
        res = return_service.create_return(int(rid_r), items, note=note_r)
        st.success(res)
    except Exception as e:
        st.error(str(e))

st.divider()
st.subheader("Exchange / Replace (US-009)")

rid_x = st.text_input("Original Receipt ID (for exchange)", value="")
col1, col2 = st.columns(2)
with col1:
    sku_ret = st.text_input("Return SKU (part of exchange)", key="ret_sku")
    qty_ret = st.number_input("Return Qty", min_value=1, value=1, step=1, key="ret_qty")
with col2:
    sku_new = st.text_input("New SKU to take", key="new_sku")
    qty_new = st.number_input("New Qty", min_value=1, value=1, step=1, key="new_qty")

if st.button("Process Exchange"):
    try:
        from services.return_service import exchange_items
        res = exchange_items(int(rid_x), [{"sku": sku_ret, "qty": qty_ret}], [{"sku": sku_new, "qty": qty_new}])
        st.success(res)
        if Decimal(res["delta_due"]) > 0:
            st.info(f"Customer must pay ₹{res['delta_due']}")
        elif Decimal(res["delta_due"]) < 0:
            st.info(f"Refund to customer ₹{-Decimal(res['delta_due'])}")
        else:
            st.info("Even exchange. No payment due.")
    except Exception as e:
        st.error(str(e))