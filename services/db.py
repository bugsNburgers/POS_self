"""
Temporary DB interface mock for testing.
This allows imports like `from services import db`
without requiring a real SQL connection.
"""

def execute(query, params=None):
    """Mock DB execute function for testing."""
    print(f"[DB MOCK] Executing query: {query} | params: {params}")
    return 1

def fetch_all(query, params=None):
    """Mock DB fetch_all function."""
    print(f"[DB MOCK] Fetching all for: {query}")
    return [{"id": 1, "qty": 1}]

def fetch_one(query, params=None):
    """Mock DB fetch_one function."""
    print(f"[DB MOCK] Fetching one for: {query}")
    return {"id": 1}

def commit():
    """Mock DB commit."""
    print("[DB MOCK] Commit successful.")
