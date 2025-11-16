"""
US-014: Discount & Void Approval System
Manages approval workflow for discounts >10% and void requests
"""

import json
from services import db

# Configuration
DISCOUNT_THRESHOLD_PERCENT = 10.0


def request_discount_approval(receipt_id, discount_amount, subtotal,
                               requested_by_user_id, reason=""):
    """
    Create a discount approval request

    Args:
        receipt_id: The receipt ID
        discount_amount: Amount of discount requested
        subtotal: Subtotal before discount
        requested_by_user_id: User ID of requester
        reason: Reason for discount

    Returns:
        dict: {'request_id': int, 'requires_approval': bool,
               'discount_percent': float}
    """
    discount_percent = (discount_amount / subtotal * 100) \
        if subtotal > 0 else 0

    # If discount is within threshold, no approval needed
    if discount_percent <= DISCOUNT_THRESHOLD_PERCENT:
        return {
            'requires_approval': False,
            'discount_percent': discount_percent,
            'message': f'Discount of {discount_percent:.1f}% approved automatically'
        }

    # Create approval request
    request_id = db.execute(
        """INSERT INTO approval_requests 
           (request_type, receipt_id, requested_by, discount_amount, reason)
           VALUES (%s, %s, %s, %s, %s)""",
        ('DISCOUNT', receipt_id, requested_by_user_id, discount_amount, reason)
    )

    # Log audit
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        ('DISCOUNT_APPROVAL_REQUESTED', f'user_{requested_by_user_id}',
         json.dumps({
             'request_id': request_id,
             'receipt_id': receipt_id,
             'discount_amount': float(discount_amount),
             'discount_percent': discount_percent
         }))
    )

    return {
        'requires_approval': True,
        'request_id': request_id,
        'discount_percent': discount_percent,
        'message': (f'Discount of {discount_percent:.1f}% requires Manager '
                    f'approval (Request ID: {request_id})')
    }

def request_void_approval(receipt_id, requested_by_user_id, reason=""):
    """
    Create a void approval request

    Args:
        receipt_id: The receipt ID to void
        requested_by_user_id: User ID of requester
        reason: Reason for void

    Returns:
        int: request_id
    """
    request_id = db.execute(
        """INSERT INTO approval_requests 
           (request_type, receipt_id, requested_by, reason)
           VALUES (%s, %s, %s, %s)""",
        ('VOID', receipt_id, requested_by_user_id, reason)
    )

    # Log audit
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        ('VOID_APPROVAL_REQUESTED', f'user_{requested_by_user_id}',
         json.dumps({
             'request_id': request_id,
             'receipt_id': receipt_id,
             'reason': reason
         }))
    )

    return request_id

def approve_request(request_id, approved_by_user_id):
    """
    Approve a discount or void request

    Args:
        request_id: The approval request ID
        approved_by_user_id: User ID of approver (must be Manager)

    Returns:
        dict: {'success': bool, 'message': str, 'request_type': str}
    """
    # Get request details
    request = db.fetch_one(
        """SELECT request_type, receipt_id, discount_amount, requested_by
           FROM approval_requests WHERE request_id = %s""",
        (request_id,)
    )

    if not request:
        return {'success': False, 'message': 'Request not found'}

    # Update approval request
    db.execute(
        """UPDATE approval_requests
           SET status = 'APPROVED', approved_by = %s, approved_at = NOW()
           WHERE request_id = %s""",
        (approved_by_user_id, request_id)
    )

    # Apply the approved action
    action = ''
    message = ''

    if request['request_type'] == 'DISCOUNT':
        # Apply discount to receipt
        db.execute(
            """UPDATE receipts
               SET discount_total = discount_total + %s,
                   grand_total = subtotal - (discount_total + %s) + tax_total
               WHERE receipt_id = %s""",
            (request['discount_amount'], request['discount_amount'],
             request['receipt_id'])
        )

        action = 'DISCOUNT_APPROVED'
        message = f'Discount of ₹{request["discount_amount"]} approved'

    elif request['request_type'] == 'VOID':
        # Void the receipt
        db.execute(
            "UPDATE receipts SET status = 'VOID' WHERE receipt_id = %s",
            (request['receipt_id'],)
        )

        # Restore stock for voided items
        items = db.fetch_all(
            "SELECT product_id, qty FROM receipt_items WHERE receipt_id = %s",
            (request['receipt_id'],)
        )
        for item in items:
            db.execute(
                "UPDATE products SET stock = stock + %s WHERE product_id = %s",
                (item['qty'], item['product_id'])
            )

        action = 'VOID_APPROVED'
        message = f'Receipt #{request["receipt_id"]} voided'

    # Log audit
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        (action, f'user_{approved_by_user_id}', json.dumps({
            'request_id': request_id,
            'receipt_id': request['receipt_id'],
            'requested_by': request['requested_by']
        }))
    )

    return {
        'success': True,
        'message': message,
        'request_type': request['request_type']
    }

def reject_request(request_id, approved_by_user_id, rejection_reason=""):
    """
    Reject a discount or void request

    Args:
        request_id: The approval request ID
        approved_by_user_id: User ID of approver (must be Manager)
        rejection_reason: Reason for rejection

    Returns:
        dict: {'success': bool, 'message': str}
    """
    # Get request details
    request = db.fetch_one(
        """SELECT request_type, receipt_id FROM approval_requests
           WHERE request_id = %s""",
        (request_id,)
    )

    if not request:
        return {'success': False, 'message': 'Request not found'}

    # Update approval request with rejection reason
    updated_reason = (f"REJECTED: {rejection_reason}"
                      if rejection_reason else "REJECTED")
    db.execute(
        """UPDATE approval_requests
           SET status = 'REJECTED', approved_by = %s,
               approved_at = NOW(), reason = %s
           WHERE request_id = %s""",
        (approved_by_user_id, updated_reason, request_id)
    )

    # Log audit
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        ('REQUEST_REJECTED', f'user_{approved_by_user_id}', json.dumps({
            'request_id': request_id,
            'request_type': request['request_type'],
            'reason': rejection_reason
        }))
    )

    return {
        'success': True,
        'message': f'{request["request_type"]} request rejected'
    }

def get_pending_approvals():
    """
    Get all pending approval requests

    Returns:
        list: Pending approval requests with details
    """
    query = """
        SELECT a.request_id, a.request_type, a.receipt_id, a.discount_amount,
               a.reason, a.requested_at,
               u.username as requested_by_name, u.full_name,
               r.subtotal, r.discount_total, r.tax_total, r.grand_total
        FROM approval_requests a
        JOIN users u ON a.requested_by = u.user_id
        LEFT JOIN receipts r ON a.receipt_id = r.receipt_id
        WHERE a.status = 'PENDING'
        ORDER BY a.requested_at DESC
    """
    return db.fetch_all(query)

def get_approval_history(limit=50, request_type=None, status=None):
    """
    Get approval history with optional filters

    Args:
        limit: Maximum number of records
        request_type: Filter by type ('DISCOUNT', 'VOID', or None for all)
        status: Filter by status ('APPROVED', 'REJECTED', or None for all)

    Returns:
        list: Approval request history
    """
    query = """
        SELECT a.request_id, a.request_type, a.receipt_id, a.discount_amount,
               a.reason, a.status, a.requested_at, a.approved_at,
               u1.username as requested_by_name, u1.full_name as requester_name,
               u2.username as approved_by_name, u2.full_name as approver_name
        FROM approval_requests a
        JOIN users u1 ON a.requested_by = u1.user_id
        LEFT JOIN users u2 ON a.approved_by = u2.user_id
        WHERE a.status IN ('APPROVED', 'REJECTED')
    """

    params = []
    if request_type:
        query += " AND a.request_type = %s"
        params.append(request_type)
    if status:
        query += " AND a.status = %s"
        params.append(status)

    query += " ORDER BY a.approved_at DESC LIMIT %s"
    params.append(limit)

    return db.fetch_all(query, tuple(params) if params else ())

def check_pending_approval(receipt_id):
    """
    Check if a receipt has any pending approval requests

    Args:
        receipt_id: The receipt ID

    Returns:
        dict: Pending request info or None
    """
    return db.fetch_one(
        """SELECT request_id, request_type, discount_amount, status
           FROM approval_requests
           WHERE receipt_id = %s AND status = 'PENDING'
           ORDER BY requested_at DESC LIMIT 1""",
        (receipt_id,)
    )

def manager_override_discount(receipt_id, discount_amount, user_id,
                              reason="Manager Override"):
    """
    Manager applies discount directly without approval

    Args:
        receipt_id: The receipt ID
        discount_amount: Amount of discount
        user_id: Manager's user ID
        reason: Reason for discount

    Returns:
        bool: Success
    """
    # Apply discount directly
    db.execute(
        """UPDATE receipts
           SET discount_total = discount_total + %s,
               grand_total = subtotal - (discount_total + %s) + tax_total
           WHERE receipt_id = %s""",
        (discount_amount, discount_amount, receipt_id)
    )

    # Log audit
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        ('MANAGER_DISCOUNT_OVERRIDE', f'user_{user_id}', json.dumps({
            'receipt_id': receipt_id,
            'discount_amount': float(discount_amount),
            'reason': reason
        }))
    )

    return True

def manager_override_void(receipt_id, user_id, reason="Manager Override"):
    """
    Manager voids receipt directly without approval

    Args:
        receipt_id: The receipt ID
        user_id: Manager's user ID
        reason: Reason for void

    Returns:
        bool: Success
    """
    # Void the receipt
    db.execute(
        "UPDATE receipts SET status = 'VOID' WHERE receipt_id = %s",
        (receipt_id,)
    )

    # Restore stock
    items = db.fetch_all(
        "SELECT product_id, qty FROM receipt_items WHERE receipt_id = %s",
        (receipt_id,)
    )
    for item in items:
        db.execute(
            "UPDATE products SET stock = stock + %s WHERE product_id = %s",
            (item['qty'], item['product_id'])
        )

    # Log audit
    db.execute(
        "INSERT INTO audit_logs (action, user, meta) VALUES (%s, %s, %s)",
        ('MANAGER_VOID_OVERRIDE', f'user_{user_id}', json.dumps({
            'receipt_id': receipt_id,
            'reason': reason
        }))
    )

    return True
