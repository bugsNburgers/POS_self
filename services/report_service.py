"""Reporting service: daily sales aggregation helpers.

This module provides utilities to compute daily sales summaries from receipts
without performing any side effects.
"""

from services import db

def daily_sales(date_str: str):
    """Return a summary dict for all PAID receipts on a given date.

    Args:
        date_str: Date string in YYYY-MM-DD format.

    Returns:
        dict with keys: date, transactions, gross_sales, tax_collected, rows.
    """
    # exclude voided
    rows = db.fetch_all("""
        SELECT r.receipt_id, DATE(r.created_at) as d, r.subtotal, r.discount_total, r.tax_total, r.grand_total, r.status
        FROM receipts r
        WHERE DATE(r.created_at)=%s AND r.status='PAID'
        ORDER BY r.receipt_id DESC
    """, (date_str,))
    total_tx = len(rows)
    gross = sum(float(r["grand_total"]) for r in rows) if rows else 0.0
    tax = sum(float(r["tax_total"]) for r in rows) if rows else 0.0
    return {
        "date": date_str,
        "transactions": total_tx,
        "gross_sales": round(gross, 2),
        "tax_collected": round(tax, 2),
        "rows": rows
    }
