"""
Receipt Service Module (US-006)

Handles receipt generation and PDF creation for the POS system.
Provides functions to retrieve receipt data and generate PDF documents.
"""
import os
from io import BytesIO
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from services import db

ASSET_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets")

def get_receipt(receipt_id: int):
    """
    Retrieve receipt data and associated items from database.
    
    Args:
        receipt_id: Unique identifier for the receipt
        
    Returns:
        Tuple of (receipt_data, items_list)
    """
    receipt = db.fetch_one("SELECT * FROM receipts WHERE receipt_id=%s", (receipt_id,))
    items = db.fetch_all("""
        SELECT ri.*, p.sku, p.name
        FROM receipt_items ri
        JOIN products p ON p.product_id = ri.product_id
        WHERE ri.receipt_id=%s
    """, (receipt_id,))
    return receipt, items

def generate_pdf(receipt_id: int, output_dir=".", filename=None):
    """
    Generate PDF receipt from receipt data using ReportLab.
    
    Args:
        receipt_id: Unique identifier for the receipt
        output_dir: Directory to save the PDF (default: current directory)
        filename: Custom filename for PDF (default: receipt_{id}.pdf)
        
    Returns:
        Path to the generated PDF file
        
    Raises:
        ValueError: If receipt is not found
    """
    receipt, items = get_receipt(receipt_id)
    if not receipt:
        raise ValueError("Receipt not found")

    if not filename:
        filename = f"receipt_{receipt_id}.pdf"
    output_path = os.path.join(output_dir, filename)
    
    # Create PDF
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()
    
    # Title
    story.append(Paragraph(f"<b>Receipt #{receipt_id}</b>", styles['Title']))
    story.append(Spacer(1, 12))
    
    # Items table
    data = [['Item', 'Qty', 'Price', 'Total']]
    for item in items:
        data.append([
            item['name'],
            str(item['qty']),
            f"₹{item['price']:.2f}",
            f"₹{item['total']:.2f}"
        ])
    
    # Totals
    data.append(['', '', 'Subtotal:', f"₹{receipt['subtotal']:.2f}"])
    data.append(['', '', 'Tax:', f"₹{receipt['tax_total']:.2f}"])
    data.append(['', '', 'Discount:', f"₹{receipt['discount_total']:.2f}"])
    data.append(['', '', '<b>Grand Total:</b>', f"<b>₹{receipt['grand_total']:.2f}</b>"])
    
    table = Table(data)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    
    story.append(table)
    doc.build(story)
    
    # Save to file
    with open(output_path, 'wb') as f:
        f.write(buffer.getvalue())
    
    return output_path

