"""
Receipt Page Module (US-006)

Generate and download receipt PDFs for completed transactions.
Provides interface for cashiers and managers to create PDF receipts.
"""
import io
import streamlit as st
from services import db, auth_service, receipt_service

# Require login and role check
user = auth_service.require_role(['CASHIER', 'MANAGER'])

st.header("Receipt (US-006)")

rid = st.text_input(
    "Receipt ID for PDF",
    value=str(st.session_state.get("active_receipt_id") or "")
)


def _fetch_head_and_lines(receipt_id: int):
    """Fetch receipt header, line items, and payments from database."""
    receipt_head = db.fetch_one("""
        SELECT r.receipt_id, r.created_at, r.subtotal,
               r.discount_total, r.tax_total, r.grand_total, r.status
        FROM receipts r WHERE r.receipt_id=%s
    """, (receipt_id,))
    receipt_lines = db.fetch_all("""
        SELECT p.sku, p.name, ri.qty, ri.unit_price,
               ri.line_discount, ri.gst_amount, ri.line_total
        FROM receipt_items ri
        JOIN products p ON p.product_id = ri.product_id
        WHERE ri.receipt_id=%s
        ORDER BY ri.item_id
    """, (receipt_id,))
    receipt_pmts = db.fetch_all("""
        SELECT method, amount, details, created_at
        FROM payments
        WHERE receipt_id=%s
        ORDER BY payment_id
    """, (receipt_id,))
    return receipt_head, receipt_lines, receipt_pmts


def _render_pdf_bytes(receipt_head: dict, receipt_lines: list,
                      receipt_pmts: list) -> bytes:
    """Render a valid binary PDF using receipt_service."""
    # Use the receipt_service to generate PDF
    import tempfile
    import os
    
    # Create a temporary file for the PDF
    with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp:
        temp_path = tmp.name
    
    try:
        # Generate PDF using receipt_service
        receipt_service.generate_pdf(receipt_head['receipt_id'], 
                                     output_dir=os.path.dirname(temp_path),
                                     filename=os.path.basename(temp_path))
        
        # Read the generated PDF
        with open(temp_path, 'rb') as f:
            pdf_bytes = f.read()
        
        return pdf_bytes
    finally:
        # Clean up temporary file
        if os.path.exists(temp_path):
            os.unlink(temp_path)


if st.button("Generate PDF"):
    try:
        if not rid:
            st.error("Enter a receipt id.")
        else:
            head, lines, pmts = _fetch_head_and_lines(int(rid))
            if not head:
                st.error("Receipt not found.")
            else:
                pdf_bytes = _render_pdf_bytes(head, lines, pmts)
                st.download_button(
                    "Download Receipt PDF",
                    data=pdf_bytes,
                    file_name=f"receipt_{rid}.pdf",
                    mime="application/pdf"
                )
                st.success("PDF generated from latest DB data.")
    except Exception as exc:
        st.error(str(exc))
