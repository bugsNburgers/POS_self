import os
from jinja2 import Environment, FileSystemLoader
from xhtml2pdf import pisa  # type: ignore
from services import db

ASSET_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets")

def get_receipt(receipt_id: int):
    r = db.fetch_one("SELECT * FROM receipts WHERE receipt_id=%s", (receipt_id,))
    items = db.fetch_all("""
        SELECT ri.*, p.sku, p.name
        FROM receipt_items ri
        JOIN products p ON p.product_id = ri.product_id
        WHERE ri.receipt_id=%s
    """, (receipt_id,))
    return r, items

def generate_pdf(receipt_id: int, output_dir=".", filename=None):
    r, items = get_receipt(receipt_id)
    if not r:
        raise ValueError("Receipt not found")
    env = Environment(loader=FileSystemLoader(ASSET_DIR))
    template = env.get_template("receipt_template.html")
    html = template.render(receipt=r, items=items)

    if not filename:
        filename = f"receipt_{receipt_id}.pdf"
    output_path = os.path.join(output_dir, filename)
    with open(output_path, "wb") as f:
        pisa.CreatePDF(html, dest=f)
    return output_path
