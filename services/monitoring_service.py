# US-016, US-019: Performance Monitoring and Error Logging
import time
import json
import traceback
from functools import wraps
from services import db

def log_performance(transaction_type, receipt_id=None):
    """Decorator to measure and log transaction performance"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            status = 'SUCCESS'
            result = None
            
            try:
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                status = 'FAILED'
                raise
            finally:
                duration_ms = int((time.time() - start_time) * 1000)
                
                try:
                    db.execute(
                        """INSERT INTO performance_logs 
                           (transaction_type, receipt_id, duration_ms, status)
                           VALUES (%s, %s, %s, %s)""",
                        (transaction_type, receipt_id, duration_ms, status)
                    )
                except:
                    pass  # Don't fail the transaction if logging fails
        
        return wrapper
    return decorator

def measure_performance(func):
    """Simple decorator to measure function performance"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        duration_ms = int((time.time() - start_time) * 1000)
        
        # Store in session or log
        return result
    return wrapper

def log_error(error_type, error_message, user_id=None, receipt_id=None, severity='MEDIUM'):
    """Log an error to the database"""
    stack = traceback.format_exc()
    
    try:
        db.execute(
            """INSERT INTO error_logs 
               (error_type, error_message, stack_trace, user_id, receipt_id, severity)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (error_type, error_message, stack, user_id, receipt_id, severity)
        )
    except Exception as e:
        # Fallback logging to file if database fails
        with open('error_log_fallback.txt', 'a') as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} - {error_type}: {error_message}\n")
            f.write(f"{stack}\n\n")

def get_performance_stats(days=7):
    """Get performance statistics"""
    from datetime import datetime, timedelta
    
    start_date = datetime.now() - timedelta(days=days)
    
    query = """
        SELECT 
            transaction_type,
            COUNT(*) as total_transactions,
            AVG(duration_ms) as avg_duration,
            MIN(duration_ms) as min_duration,
            MAX(duration_ms) as max_duration,
            PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY duration_ms) as p90_duration,
            SUM(CASE WHEN duration_ms <= 5000 THEN 1 ELSE 0 END) * 100.0 / COUNT(*) as within_5s_percent
        FROM performance_logs
        WHERE created_at >= %s AND status = 'SUCCESS'
        GROUP BY transaction_type
    """
    
    # MySQL doesn't support PERCENTILE_CONT, use alternative
    query = """
        SELECT 
            transaction_type,
            COUNT(*) as total_transactions,
            AVG(duration_ms) as avg_duration,
            MIN(duration_ms) as min_duration,
            MAX(duration_ms) as max_duration,
            SUM(CASE WHEN duration_ms <= 5000 THEN 1 ELSE 0 END) * 100.0 / COUNT(*) as within_5s_percent
        FROM performance_logs
        WHERE created_at >= %s AND status = 'SUCCESS'
        GROUP BY transaction_type
    """
    
    return db.fetch_all(query, (start_date,))

def get_slow_transactions(threshold_ms=5000, limit=50):
    """Get transactions that exceeded performance threshold"""
    query = """
        SELECT 
            log_id, transaction_type, receipt_id, duration_ms, created_at
        FROM performance_logs
        WHERE duration_ms > %s
        ORDER BY duration_ms DESC
        LIMIT %s
    """
    return db.fetch_all(query, (threshold_ms, limit))

def get_recent_errors(severity=None, limit=50):
    """Get recent errors"""
    query = """
        SELECT error_id, error_type, error_message, severity, created_at, is_resolved
        FROM error_logs
        WHERE 1=1
    """
    params = []
    
    if severity:
        query += " AND severity = %s"
        params.append(severity)
    
    query += " ORDER BY created_at DESC LIMIT %s"
    params.append(limit)
    
    return db.fetch_all(query, params if params else None)

def resolve_error(error_id):
    """Mark an error as resolved"""
    db.execute(
        "UPDATE error_logs SET is_resolved = 1 WHERE error_id = %s",
        (error_id,)
    )

def get_error_stats(days=7):
    """Get error statistics"""
    from datetime import datetime, timedelta
    
    start_date = datetime.now() - timedelta(days=days)
    
    query = """
        SELECT 
            error_type,
            severity,
            COUNT(*) as error_count,
            SUM(CASE WHEN is_resolved = 1 THEN 1 ELSE 0 END) as resolved_count
        FROM error_logs
        WHERE created_at >= %s
        GROUP BY error_type, severity
        ORDER BY error_count DESC
    """
    
    return db.fetch_all(query, (start_date,))

class ErrorLogger:
    """Context manager for automatic error logging"""
    def __init__(self, error_type, user_id=None, receipt_id=None, severity='MEDIUM'):
        self.error_type = error_type
        self.user_id = user_id
        self.receipt_id = receipt_id
        self.severity = severity
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            log_error(
                self.error_type,
                str(exc_val),
                self.user_id,
                self.receipt_id,
                self.severity
            )
        return False  # Don't suppress the exception
