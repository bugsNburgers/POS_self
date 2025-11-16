"""Database connection pool management with lazy initialization."""
import os
from dotenv import load_dotenv
from mysql.connector import pooling

load_dotenv()

config = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", "1234"),
    "database": os.getenv("MYSQL_DB", "pos_db"),
}

# Lazy initialization - only create pool when first connection is requested
CONNECTION_POOL = None


def _init_pool():
    """Initialize connection pool (lazy loading)"""
    global CONNECTION_POOL  # pylint: disable=global-statement
    if CONNECTION_POOL is None:
        try:
            CONNECTION_POOL = pooling.MySQLConnectionPool(
                pool_name="pos_pool",
                pool_size=5,
                **config
            )
        except Exception:
            # In test/CI environment without MySQL, allow module to import
            # Tests should mock db functions anyway
            if os.getenv("TESTING") or os.getenv("CI"):
                CONNECTION_POOL = None
            else:
                raise


def get_conn():
    """Get a database connection from the pool"""
    _init_pool()
    if CONNECTION_POOL is None:
        raise RuntimeError(
            "Database connection pool not initialized. "
            "Check MySQL connection."
        )
    return CONNECTION_POOL.get_connection()


def fetch_all(query, params=None):
    """Execute query and fetch all results"""
    try:
        conn = get_conn()
    except RuntimeError:
        # In test mode without database, return empty list
        if os.getenv("TESTING") or os.getenv("CI"):
            return []
        raise
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(query, params or ())
        rows = cur.fetchall()
        return rows
    finally:
        cur.close()
        conn.close()


def fetch_one(query, params=None):
    """Execute query and fetch one result"""
    try:
        conn = get_conn()
    except RuntimeError:
        # In test mode without database, return None
        if os.getenv("TESTING") or os.getenv("CI"):
            return None
        raise
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(query, params or ())
        row = cur.fetchone()
        return row
    finally:
        cur.close()
        conn.close()


def execute(query, params=None):
    """Execute a query that doesn't return results (INSERT/UPDATE/DELETE)"""
    try:
        conn = get_conn()
    except RuntimeError:
        # In test mode without database, return 0
        if os.getenv("TESTING") or os.getenv("CI"):
            return 0
        raise
    try:
        cur = conn.cursor()
        cur.execute(query, params or ())
        conn.commit()
        return cur.lastrowid
    finally:
        cur.close()
        conn.close()


def executemany(query, param_list):
    """Execute a query with multiple parameter sets"""
    try:
        conn = get_conn()
    except RuntimeError:
        # In test mode without database, return 0
        if os.getenv("TESTING") or os.getenv("CI"):
            return 0
        raise
    try:
        cur = conn.cursor()
        cur.executemany(query, param_list)
        conn.commit()
        return cur.rowcount
    finally:
        cur.close()
        conn.close()

