"""
Receipt Service Module (US-006)

Handles receipt generation and PDF creation for the POS system.
Provides functions to retrieve receipt data and generate PDF documents.
"""
import os
from jinja2 import Environment, FileSystemLoader
from xhtml2pdf import pisa  # type: ignore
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
    Generate PDF receipt from receipt data.
    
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
    env = Environment(loader=FileSystemLoader(ASSET_DIR))
    template = env.get_template("receipt_template.html")
    html = template.render(receipt=receipt, items=items)

    if not filename:
        filename = f"receipt_{receipt_id}.pdf"
    output_path = os.path.join(output_dir, filename)
    with open(output_path, "wb", encoding='utf-8') as pdf_file:
        pisa.CreatePDF(html, dest=pdf_file)
    return output_path
