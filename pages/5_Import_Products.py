# US-010: Import Products from CSV/JSON
import streamlit as st
import io
from services import import_service, auth_service

# Require Manager role only
user = auth_service.require_role(['MANAGER'])

st.set_page_config(page_title="Import Products")

st.header("📦 Import Products (US-010)")
st.write("Import products from CSV or JSON file to quickly populate the catalog.")

# File upload
uploaded_file = st.file_uploader(
    "Choose a CSV or JSON file", 
    type=['csv', 'json'],
    help="Upload a file with product data. See templates below."
)

col1, col2 = st.columns(2)

with col1:
    st.subheader("📄 CSV Template")
    csv_template = import_service.get_import_template_csv()
    st.code(csv_template, language='csv')
    st.download_button(
        label="Download CSV Template",
        data=csv_template,
        file_name="product_import_template.csv",
        mime="text/csv"
    )

with col2:
    st.subheader("📄 JSON Template")
    json_template = import_service.get_import_template_json()
    st.code(json_template, language='json')
    st.download_button(
        label="Download JSON Template",
        data=json_template,
        file_name="product_import_template.json",
        mime="application/json"
    )

st.divider()

if uploaded_file is not None:
    file_details = {
        "Filename": uploaded_file.name,
        "FileType": uploaded_file.type,
        "FileSize": f"{uploaded_file.size} bytes"
    }
    st.write("**File Details:**", file_details)
    
    if st.button("🚀 Import Products", type="primary"):
        with st.spinner("Importing products..."):
            try:
                # Read file content
                file_content = uploaded_file.read()
                
                # Import based on file type
                if uploaded_file.name.endswith('.csv'):
                    results = import_service.import_from_csv(file_content)
                elif uploaded_file.name.endswith('.json'):
                    results = import_service.import_from_json(file_content)
                else:
                    st.error("Unsupported file format. Please use CSV or JSON.")
                    st.stop()
                
                # Display results
                st.success(f"✅ Import Complete!")
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Total Rows", results['total'])
                with col2:
                    st.metric("✅ Successful", len(results['success']))
                with col3:
                    st.metric("❌ Failed", len(results['errors']))
                
                # Show successful imports
                if results['success']:
                    st.subheader("✅ Successfully Imported")
                    st.dataframe(results['success'], use_container_width=True)
                
                # Show errors
                if results['errors']:
                    st.subheader("❌ Import Errors")
                    for error in results['errors']:
                        with st.expander(f"Row {error['row']}: {error.get('data', {}).get('sku', 'Unknown SKU')}"):
                            st.error("**Errors:**")
                            for err in error['errors']:
                                st.write(f"- {err}")
                            if error.get('data'):
                                st.write("**Row Data:**")
                                st.json(error['data'])
                
            except Exception as e:
                st.error(f"Import failed: {str(e)}")
                import traceback
                st.code(traceback.format_exc())

st.divider()

# Import instructions
st.subheader("📖 Import Instructions")
st.markdown("""
### Required Fields:
- **sku**: Unique product code (e.g., SKU001)
- **name**: Product name
- **price**: Product price (decimal)

### Optional Fields:
- **gst_rate**: GST percentage (default: 18.0)
- **stock**: Initial stock quantity (default: 0)
- **low_stock_threshold**: Alert threshold (default: 10)

### Notes:
- If SKU already exists, it will update the product details
- Stock quantities will be **added** to existing stock
- Invalid rows will show detailed error messages
- All changes are logged in the audit trail
""")
