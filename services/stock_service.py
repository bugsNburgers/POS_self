# US-011: Stock Management Service
import json
from services import db

def update_stock(product_id, new_stock, updated_by_user_id=None, notes=""):
    """Update stock for a product and log the change"""
    # Get current stock
    product = db.fetch_one("SELECT stock, sku, name FROM products WHERE product_id = %s", (product_id,))
    
    if not product:
        raise ValueError(f"Product ID {product_id} not found")
    
    old_stock = product['stock']
    
    # Update stock
    db.execute(
        "UPDATE products SET stock = %s WHERE product_id = %s",
        (new_stock, product_id)
    )
    
    # Log the update
    db.execute(
        """INSERT INTO stock_updates 
           (product_id, old_stock, new_stock, updated_by, update_type, notes)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (product_id, old_stock, new_stock, updated_by_user_id, 'MANUAL', notes)
    )
    
    # Check if low stock alert needed
    check_low_stock_alert(product_id)
    
    # Log audit
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        ('STOCK_UPDATED', 'system', json.dumps({
            'product_id': product_id,
            'sku': product['sku'],
            'old_stock': old_stock,
            'new_stock': new_stock
        }))
    )
    
    return {
        'product_id': product_id,
        'sku': product['sku'],
        'name': product['name'],
        'old_stock': old_stock,
        'new_stock': new_stock,
        'change': new_stock - old_stock
    }

def update_stock_by_sku(sku, new_stock, updated_by_user_id=None, notes=""):
    """Update stock by SKU"""
    product = db.fetch_one("SELECT product_id FROM products WHERE sku = %s", (sku,))
    
    if not product:
        raise ValueError(f"Product SKU {sku} not found")
    
    return update_stock(product['product_id'], new_stock, updated_by_user_id, notes)

def adjust_stock(product_id, adjustment, updated_by_user_id=None, notes=""):
    """Adjust stock by adding/subtracting from current value"""
    product = db.fetch_one("SELECT stock FROM products WHERE product_id = %s", (product_id,))
    
    if not product:
        raise ValueError(f"Product ID {product_id} not found")
    
    new_stock = max(0, product['stock'] + adjustment)
    return update_stock(product_id, new_stock, updated_by_user_id, notes)

def check_low_stock_alert(product_id):
    """Check if product is below threshold and create alert"""
    product = db.fetch_one(
        "SELECT stock, low_stock_threshold, sku, name FROM products WHERE product_id = %s",
        (product_id,)
    )
    
    if not product:
        return None
    
    # Check if already has unresolved alert
    existing_alert = db.fetch_one(
        "SELECT alert_id FROM stock_alerts WHERE product_id = %s AND is_resolved = 0",
        (product_id,)
    )
    
    if product['stock'] <= 0:
        # Out of stock
        if not existing_alert:
            db.execute(
                """INSERT INTO stock_alerts 
                   (product_id, alert_type, current_stock, threshold)
                   VALUES (%s, %s, %s, %s)""",
                (product_id, 'OUT_OF_STOCK', product['stock'], product['low_stock_threshold'])
            )
        return 'OUT_OF_STOCK'
    
    elif product['stock'] < product['low_stock_threshold']:
        # Low stock
        if not existing_alert:
            db.execute(
                """INSERT INTO stock_alerts 
                   (product_id, alert_type, current_stock, threshold)
                   VALUES (%s, %s, %s, %s)""",
                (product_id, 'LOW_STOCK', product['stock'], product['low_stock_threshold'])
            )
        return 'LOW_STOCK'
    
    else:
        # Stock is sufficient, resolve any existing alerts
        if existing_alert:
            db.execute(
                "UPDATE stock_alerts SET is_resolved = 1, resolved_at = NOW() WHERE product_id = %s AND is_resolved = 0",
                (product_id,)
            )
        return None

def get_low_stock_products():
    """Get all products with stock below threshold"""
    query = """
        SELECT p.product_id, p.sku, p.name, p.stock, p.low_stock_threshold,
               CASE 
                   WHEN p.stock <= 0 THEN 'OUT_OF_STOCK'
                   WHEN p.stock < p.low_stock_threshold THEN 'LOW_STOCK'
                   ELSE 'OK'
               END as status
        FROM products p
        WHERE p.stock < p.low_stock_threshold AND p.is_active = 1
        ORDER BY p.stock ASC
    """
    return db.fetch_all(query)

def get_active_alerts():
    """Get all unresolved stock alerts"""
    query = """
        SELECT a.alert_id, a.alert_type, a.current_stock, a.threshold, a.created_at,
               p.product_id, p.sku, p.name, p.stock as current_actual_stock
        FROM stock_alerts a
        JOIN products p ON a.product_id = p.product_id
        WHERE a.is_resolved = 0
        ORDER BY a.created_at DESC
    """
    return db.fetch_all(query)

def get_stock_update_history(product_id=None, limit=50):
    """Get stock update history"""
    if product_id:
        query = """
            SELECT s.update_id, s.old_stock, s.new_stock, s.update_type, s.notes, s.created_at,
                   p.sku, p.name, u.username
            FROM stock_updates s
            JOIN products p ON s.product_id = p.product_id
            LEFT JOIN users u ON s.updated_by = u.user_id
            WHERE s.product_id = %s
            ORDER BY s.created_at DESC
            LIMIT %s
        """
        return db.fetch_all(query, (product_id, limit))
    else:
        query = """
            SELECT s.update_id, s.old_stock, s.new_stock, s.update_type, s.notes, s.created_at,
                   p.sku, p.name, p.product_id, u.username
            FROM stock_updates s
            JOIN products p ON s.product_id = p.product_id
            LEFT JOIN users u ON s.updated_by = u.user_id
            ORDER BY s.created_at DESC
            LIMIT %s
        """
        return db.fetch_all(query, (limit,))

def update_low_stock_threshold(product_id, new_threshold):
    """Update the low stock threshold for a product"""
    db.execute(
        "UPDATE products SET low_stock_threshold = %s WHERE product_id = %s",
        (new_threshold, product_id)
    )
    
    # Re-check alerts with new threshold
    check_low_stock_alert(product_id)
    
    return True
