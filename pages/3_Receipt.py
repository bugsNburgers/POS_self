"""
Receipt Page Module (US-006)

Generate and download receipt PDFs for completed transactions.
Provides interface for cashiers and managers to create PDF receipts.
"""
import io
import streamlit as st
from xhtml2pdf import pisa
from services import db, auth_service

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
    """Render a valid binary PDF using xhtml2pdf (pisa)."""
    from html import escape  # pylint: disable=import-outside-toplevel

    def td(x):
        return f"<td>{escape(str(x))}</td>"

    pay_block = ""
    if receipt_pmts:
        last = receipt_pmts[-1]
        method = last["method"]
        details = last["details"] or "{}"
        pay_block = (
            f"<p><b>Payment Method:</b> {method} &nbsp; "
            f"<b>Details:</b> {escape(str(details))}</p>"
        )

    rows_html = "".join(
        f"<tr>{td(line['sku'])}{td(line['name'])}{td(line['qty'])}"
        f"{td(line['unit_price'])}{td(line['line_discount'])}"
        f"{td(line['gst_amount'])}{td(line['line_total'])}</tr>"
        for line in receipt_lines
    )

    html = f"""
    <html>
      <head>
        <style>
          body {{ font-family: Arial; font-size: 13px; }}
          table, th, td {{
            border: 1px solid #000;
            border-collapse: collapse;
            padding: 6px;
          }}
          .right {{ text-align: right; }}
        </style>
      </head>
      <body>
        <h3>Receipt {receipt_head['receipt_id']}</h3>
        <p>Date: {receipt_head['created_at']}</p>
        {pay_block}
        <table width="100%">
          <thead>
            <tr>
              <th>SKU</th><th>Name</th><th>Qty</th><th>Unit</th>
              <th>Discount</th><th>GST</th><th>Total</th>
            </tr>
          </thead>
          <tbody>{rows_html}</tbody>
        </table>
        <p>
          Subtotal: {receipt_head['subtotal']} |
          Discount: {receipt_head['discount_total']} |
          Tax: {receipt_head['tax_total']}
        </p>
        <h4>Grand Total: {receipt_head['grand_total']}</h4>
      </body>
    </html>
    """

    pdf_buffer = io.BytesIO()
    pisa.CreatePDF(io.StringIO(html), dest=pdf_buffer)
    pdf_buffer.seek(0)
    return pdf_buffer.read()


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
