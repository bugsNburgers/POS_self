"""Monitoring helpers: performance and error logging utilities.

This module provides lightweight decorators and helpers used by the
System Monitoring page (US-016, US-019). The functions here are I/O
light and intentionally keep error-handling conservative so application
flows are not interrupted by telemetry failures.
"""

from __future__ import annotations

import logging
import time
import traceback
from functools import wraps
from typing import Any, Callable, List, Optional
from datetime import datetime, timedelta

from services import db  # pylint: disable=import-error

logger = logging.getLogger(__name__)

# Public API exported by this module
__all__ = [
    "log_performance",
    "measure_performance",
    "log_error",
    "get_performance_stats",
    "get_slow_transactions",
    "get_recent_errors",
    "resolve_error",
    "get_error_stats",
    "ErrorLogger",
]

def log_performance(transaction_type: str, receipt_id: Optional[str] = None) -> Callable:
    """Decorator to measure and log transaction performance.

    The decorator records duration (ms) and stores a lightweight record in
    performance_logs. Failures during logging are swallowed to avoid
    impacting the primary transaction.
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any):
            start_time = time.time()
            status = "SUCCESS"

            try:
                return func(*args, **kwargs)
            except Exception:  # allow caller to handle the exception
                # Intentionally broad: we only change status and re-raise.
                # pylint: disable=broad-except
                status = "FAILED"
                raise
            finally:
                duration_ms = int((time.time() - start_time) * 1000)

                try:
                    db.execute(
                        """INSERT INTO performance_logs 
                           (transaction_type, receipt_id, duration_ms, status)
                           VALUES (%s, %s, %s, %s)""",
                        (transaction_type, receipt_id, duration_ms, status),
                    )
                except Exception:  # pragma: no cover - telemetry best-effort  # pylint: disable=broad-except
                    # Best-effort telemetry; don't allow failures to bubble.
                    logger.debug("Failed to persist performance log", exc_info=True)

        return wrapper

    return decorator

def measure_performance(func: Callable) -> Callable:
    """Simple decorator to log function runtime for debugging."""

    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any):
        start_time = time.time()
        result = func(*args, **kwargs)
        duration_ms = int((time.time() - start_time) * 1000)

        logger.debug("%s executed in %sms", func.__name__, duration_ms)
        return result

    return wrapper

def log_error(
    error_type: str,
    error_message: str,
    user_id: Optional[int] = None,
    receipt_id: Optional[int] = None,
    severity: str = "MEDIUM",
) -> None:
    """Log an error to the database, falling back to a file if necessary."""

    stack = traceback.format_exc()

    try:
        db.execute(
            """INSERT INTO error_logs 
               (error_type, error_message, stack_trace, user_id, receipt_id, severity)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (error_type, error_message, stack, user_id, receipt_id, severity),
        )
    except Exception:  # pragma: no cover - fallback path exercised in tests  # pylint: disable=broad-except
        # Fallback logging to file if database fails
        with open("error_log_fallback.txt", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} - {error_type}: {error_message}\n")
            f.write(f"{stack}\n\n")
        logger.debug("Logged error to fallback file: %s", error_type)

def get_performance_stats(days: int = 7) -> List[dict]:
    """Get performance statistics for the last days days."""

    start_date = datetime.now() - timedelta(days=days)

    # MySQL doesn't support PERCENTILE_CONT; use a reduced query. Keep lines
    # under pylint's 100-char limit.
    query = (
        """
        SELECT
            transaction_type,
            COUNT(*) as total_transactions,
            AVG(duration_ms) as avg_duration,
            MIN(duration_ms) as min_duration,
            MAX(duration_ms) as max_duration,
            SUM(CASE WHEN duration_ms <= 5000 THEN 1 ELSE 0 END)
                * 100.0 / COUNT(*) as within_5s_percent
        FROM performance_logs
        WHERE created_at >= %s AND status = 'SUCCESS'
        GROUP BY transaction_type
        """
    )

    return db.fetch_all(query, (start_date,))

def get_slow_transactions(threshold_ms: int = 5000, limit: int = 50) -> List[dict]:
    """Return transactions that exceeded the performance threshold in ms."""

    query = (
            """
            SELECT
                log_id, transaction_type, receipt_id, duration_ms, created_at
            FROM performance_logs
            WHERE duration_ms > %s
            ORDER BY duration_ms DESC
            LIMIT %s
            """
    )

    return db.fetch_all(query, (threshold_ms, limit))

def get_recent_errors(severity: Optional[str] = None, limit: int = 50) -> List[dict]:
    """Get recent errors, optionally filtered by severity."""

    query = (
        """
        SELECT error_id, error_type, error_message, severity, created_at, is_resolved
        FROM error_logs
        WHERE 1=1
        """
    )

    params: List[Any] = []

    if severity:
        query += " AND severity = %s"
        params.append(severity)

    query += " ORDER BY created_at DESC LIMIT %s"
    params.append(limit)

    return db.fetch_all(query, params if params else None)

def resolve_error(error_id: int) -> None:
    """Mark an error as resolved by id."""

    db.execute(
        "UPDATE error_logs SET is_resolved = 1 WHERE error_id = %s",
        (error_id,),
    )

def get_error_stats(days: int = 7) -> List[dict]:
    """Return aggregated error statistics for the last days days."""

    start_date = datetime.now() - timedelta(days=days)

    query = (
        """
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
    )

    return db.fetch_all(query, (start_date,))

class ErrorLogger:
    """Context manager that logs exceptions using :func:`log_error`.

    Usage:

    with ErrorLogger("PAYMENT_ERROR", user_id=1, receipt_id=42):
        ...
    """

    def __init__(self, error_type: str, user_id: Optional[int] = None, receipt_id: Optional[int] = None,
                 severity: str = "MEDIUM") -> None:
        self.error_type = error_type
        self.user_id = user_id
        self.receipt_id = receipt_id
        self.severity = severity

    def __enter__(self) -> "ErrorLogger":
        return self

    def __exit__(self, exc_type: Optional[type], exc_val: Optional[BaseException], _exc_tb: Optional[object]) -> bool:
        """Log exception details (if any) and do not suppress the exception.

        The exc_tb argument is intentionally unused but present to satisfy the
        context manager protocol. We prefix it with an underscore to silence
        unused-argument lint warnings.
        """
        if exc_type is not None and exc_val is not None:
            log_error(
                self.error_type,
                str(exc_val),
                self.user_id,
                self.receipt_id,
                self.severity,
            )

        return False  # Don't suppress the exception
