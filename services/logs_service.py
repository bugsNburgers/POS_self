"""
US-015: Activity Logs Service
Provides functions to query and export activity logs
"""

import csv
import io
from datetime import datetime, timedelta
from services import db


def get_activity_logs(start_date=None, end_date=None, action_filter=None,
                      user_filter=None, limit=100):
    """Get activity logs with optional filters"""
    query = """
        SELECT audit_id, action, user, at, meta
        FROM audit_logs
        WHERE 1=1
    """
    params = []

    if start_date:
        query += " AND at >= %s"
        params.append(start_date)

    if end_date:
        query += " AND at <= %s"
        params.append(end_date)

    if action_filter:
        query += " AND action LIKE %s"
        params.append(f"%{action_filter}%")

    if user_filter:
        query += " AND user LIKE %s"
        params.append(f"%{user_filter}%")

    query += " ORDER BY at DESC LIMIT %s"
    params.append(limit)

    return db.fetch_all(query, params if params else None)

def get_user_activity(username, days=7):
    """Get activity for a specific user"""
    start_date = datetime.now() - timedelta(days=days)
    return get_activity_logs(start_date=start_date, user_filter=username)


def get_recent_transactions(limit=50):
    """Get recent transaction-related activities"""
    query = """
        SELECT audit_id, action, user, at, meta
        FROM audit_logs
        WHERE action IN ('RECEIPT_CREATED', 'PAYMENT_PROCESSED',
                        'RETURN_CREATED', 'EXCHANGE_CREATED')
        ORDER BY at DESC
        LIMIT %s
    """
    return db.fetch_all(query, (limit,))


def get_security_events(days=30):
    """Get security-related events"""
    start_date = datetime.now() - timedelta(days=days)
    query = """
        SELECT audit_id, action, user, at, meta
        FROM audit_logs
        WHERE action IN ('USER_LOGIN', 'USER_CREATED', 'USER_DEACTIVATED',
                        'DISCOUNT_APPROVAL_REQUESTED', 'VOID_APPROVAL_REQUESTED')
        AND at >= %s
        ORDER BY at DESC
    """
    return db.fetch_all(query, (start_date,))


def export_logs_csv(logs):
    """Export logs to CSV format"""
    output = io.StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow(['Audit ID', 'Action', 'User', 'Timestamp', 'Metadata'])

    # Data
    for log in logs:
        writer.writerow([
            log['audit_id'],
            log['action'],
            log['user'],
            log['at'],
            log['meta'] if log['meta'] else ''
        ])

    return output.getvalue()
