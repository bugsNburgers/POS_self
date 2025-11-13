# US-011, US-012: Stock Management and Low Stock Alerts
import streamlit as st
from services import stock_service, db, auth_service

# Require Manager role only
user = auth_service.require_role(['MANAGER'])

st.set_page_config(page_title="Stock Management", layout="wide")

st.header("📊 Stock Management (US-011, US-012)")

tab1, tab2, tab3, tab4 = st.tabs([
    "📦 Update Stock", 
    "⚠️ Low Stock Alerts", 
    "📜 Stock History",
    "⚙️ Configure Thresholds"
])

# Tab 1: Update Stock
with tab1:
    st.subheader("Update Product Stock")
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Get all products
        products = db.fetch_all("SELECT product_id, sku, name, stock FROM products WHERE is_active = 1 ORDER BY sku")
        
        if products:
            product_options = {f"{p['sku']} - {p['name']} (Current: {p['stock']})": p['product_id'] 
                             for p in products}
            
            selected_product = st.selectbox("Select Product", options=list(product_options.keys()))
            product_id = product_options[selected_product]
            
            # Get current stock
            current_product = next(p for p in products if p['product_id'] == product_id)
            st.info(f"**Current Stock:** {current_product['stock']} units")
            
            update_type = st.radio("Update Type", ["Set Absolute Value", "Adjust (+/-)"])
            
            if update_type == "Set Absolute Value":
                new_stock = st.number_input("New Stock Level", min_value=0, value=current_product['stock'], step=1)
            else:
                adjustment = st.number_input("Adjustment", value=0, step=1, 
                                            help="Positive to add, negative to subtract")
                new_stock = max(0, current_product['stock'] + adjustment)
                st.write(f"**New Stock:** {new_stock}")
            
            notes = st.text_input("Notes (optional)", placeholder="Reason for update...")
    
    with col2:
        st.subheader("Update Preview")
        if 'current_product' in locals():
            st.metric(
                "Stock Change", 
                f"{new_stock}", 
                delta=int(new_stock - current_product['stock'])
            )
            
            if new_stock == 0:
                st.error("⚠️ Stock will be OUT OF STOCK")
            elif new_stock < current_product.get('low_stock_threshold', 10):
                st.warning(f"⚠️ Stock will be below threshold ({current_product.get('low_stock_threshold', 10)})")
            else:
                st.success("✅ Stock level is healthy")
    
    if st.button("💾 Update Stock", type="primary"):
        try:
            result = stock_service.update_stock(
                product_id=product_id,
                new_stock=new_stock,
                notes=notes
            )
            st.success(f"✅ Stock updated successfully!")
            st.json(result)
            st.rerun()
        except Exception as e:
            st.error(f"❌ Error: {str(e)}")

# Tab 2: Low Stock Alerts
with tab2:
    st.subheader("⚠️ Low Stock Alerts")
    
    # Get active alerts
    active_alerts = stock_service.get_active_alerts()
    
    if active_alerts:
        st.error(f"**{len(active_alerts)} Active Alerts**")
        
        for alert in active_alerts:
            with st.expander(
                f"{'🔴' if alert['alert_type'] == 'OUT_OF_STOCK' else '🟡'} "
                f"{alert['sku']} - {alert['name']}"
            ):
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Current Stock", alert['current_actual_stock'])
                with col2:
                    st.metric("Threshold", alert['threshold'])
                with col3:
                    st.write(f"**Alert Type:** {alert['alert_type']}")
                
                st.write(f"**Created:** {alert['created_at']}")
                
                if st.button(f"Restock {alert['sku']}", key=f"restock_{alert['alert_id']}"):
                    st.info(f"Navigate to 'Update Stock' tab to restock {alert['sku']}")
    else:
        st.success("✅ No low stock alerts! All products are well-stocked.")
    
    st.divider()
    
    # Show all low stock products
    st.subheader("📉 All Low Stock Products")
    low_stock_products = stock_service.get_low_stock_products()
    
    if low_stock_products:
        st.dataframe(
            low_stock_products,
            use_container_width=True,
            column_config={
                "status": st.column_config.TextColumn(
                    "Status",
                    help="Stock status"
                )
            }
        )
    else:
        st.info("All products have adequate stock levels.")

# Tab 3: Stock History
with tab3:
    st.subheader("📜 Stock Update History")
    
    # Filter options
    col1, col2 = st.columns([2, 1])
    
    with col1:
        history_filter = st.selectbox(
            "Filter by Product",
            ["All Products"] + [f"{p['sku']} - {p['name']}" for p in products]
        )
    
    with col2:
        limit = st.number_input("Show Last N Records", min_value=10, max_value=500, value=50, step=10)
    
    # Get history
    if history_filter == "All Products":
        history = stock_service.get_stock_update_history(limit=limit)
    else:
        sku = history_filter.split(" - ")[0]
        product = db.fetch_one("SELECT product_id FROM products WHERE sku = %s", (sku,))
        history = stock_service.get_stock_update_history(product_id=product['product_id'], limit=limit)
    
    if history:
        st.dataframe(
            history,
            use_container_width=True,
            column_config={
                "created_at": st.column_config.DatetimeColumn(
                    "Date/Time",
                    format="DD/MM/YYYY HH:mm:ss"
                )
            }
        )
    else:
        st.info("No stock update history found.")

# Tab 4: Configure Thresholds
with tab4:
    st.subheader("⚙️ Configure Low Stock Thresholds")
    
    st.write("Set the low stock threshold for each product. An alert will be triggered when stock falls below this level.")
    
    # Get all products with thresholds
    products_with_threshold = db.fetch_all(
        "SELECT product_id, sku, name, stock, low_stock_threshold FROM products WHERE is_active = 1 ORDER BY sku"
    )
    
    if products_with_threshold:
        for product in products_with_threshold:
            with st.expander(f"{product['sku']} - {product['name']} (Stock: {product['stock']})"):
                col1, col2 = st.columns([2, 1])
                
                with col1:
                    new_threshold = st.number_input(
                        "Low Stock Threshold",
                        min_value=0,
                        value=product['low_stock_threshold'],
                        step=1,
                        key=f"threshold_{product['product_id']}"
                    )
                
                with col2:
                    if st.button("Update", key=f"update_threshold_{product['product_id']}"):
                        try:
                            stock_service.update_low_stock_threshold(product['product_id'], new_threshold)
                            st.success("✅ Updated!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error: {str(e)}")
    else:
        st.info("No products found.")

st.divider()

# Quick Stats
st.subheader("📊 Quick Statistics")
col1, col2, col3, col4 = st.columns(4)

total_products = db.fetch_one("SELECT COUNT(*) as count FROM products WHERE is_active = 1")['count']
low_stock_count = len(stock_service.get_low_stock_products())
active_alerts_count = len(stock_service.get_active_alerts())
out_of_stock = db.fetch_one("SELECT COUNT(*) as count FROM products WHERE stock = 0 AND is_active = 1")['count']

with col1:
    st.metric("Total Products", total_products)
with col2:
    st.metric("Low Stock Items", low_stock_count)
with col3:
    st.metric("Active Alerts", active_alerts_count)
with col4:
    st.metric("Out of Stock", out_of_stock)
