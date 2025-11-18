from __future__ import annotations

from pathlib import Path

from tests.ui.fake_streamlit import FakeStreamlit, load_page

PAGES_DIR = Path(__file__).resolve().parents[2] / "pages"


def test_stock_management_page(monkeypatch):
    monkeypatch.setattr(
        "services.auth_service.require_role",
        lambda roles: {"role_name": roles[0], "user_id": 1},
    )

    products = [
        {
            "product_id": 1,
            "sku": "SKU1",
            "name": "Item One",
            "stock": 5,
            "low_stock_threshold": 10,
        }
    ]

    def fake_fetch_all(query, params=None):
        if "low_stock_threshold" in query and "SELECT product_id" in query:
            return products
        if "SELECT product_id, sku, name, stock FROM products" in query:
            return products
        if "SELECT product_id FROM products WHERE sku" in query:
            return [{"product_id": 1}]
        if "audit_logs" in query and "GROUP BY action" in query:
            return [
                {"action": "UPDATE_STOCK", "count": 3},
            ]
        if "audit_logs" in query and "DATE_SUB" in query:
            return [
                {"date": "2024-01-01", "activity_count": 5},
            ]
        return []

    def fake_fetch_one(query, params=None):
        if "COUNT(*) as count FROM products" in query:
            return {"count": len(products)}
        if "stock = 0" in query:
            return {"count": 0}
        return {"count": 1}

    monkeypatch.setattr("services.db.fetch_all", fake_fetch_all)
    monkeypatch.setattr("services.db.fetch_one", fake_fetch_one)

    update_calls = {}

    def fake_update_stock(**kwargs):
        update_calls["update_stock"] = kwargs
        return {"status": "ok"}

    monkeypatch.setattr("services.stock_service.update_stock", fake_update_stock)
    monkeypatch.setattr(
        "services.stock_service.get_active_alerts",
        lambda: [
            {
                "alert_id": 9,
                "sku": "SKU1",
                "name": "Item One",
                "alert_type": "LOW_STOCK",
                "current_actual_stock": 5,
                "threshold": 10,
                "created_at": "2024-01-01",
            }
        ],
    )
    monkeypatch.setattr(
        "services.stock_service.get_low_stock_products",
        lambda: [
            {
                "sku": "SKU1",
                "name": "Item One",
                "status": "LOW",
            }
        ],
    )
    monkeypatch.setattr(
        "services.stock_service.get_stock_update_history",
        lambda **kwargs: [
            {
                "product_id": 1,
                "sku": "SKU1",
                "change": 2,
                "created_at": "2024-01-02",
            }
        ],
    )

    threshold_calls = {}

    def fake_update_threshold(product_id, threshold):
        threshold_calls[product_id] = threshold

    monkeypatch.setattr(
        "services.stock_service.update_low_stock_threshold", fake_update_threshold
    )

    st_sequences = {
        "selectbox": ["SKU1 - Item One (Current: 5)", "All Products"],
        "radio": ["Adjust (+/-)"],
        "number_input": [2, 20, 8],
        "text_input": ["Restock"],
        "button": [True, True, True],
    }

    st_double = FakeStreamlit(sequences=st_sequences)
    load_page(str(PAGES_DIR / "6_Stock_Management.py"), st_double, monkeypatch)

    assert "update_stock" in update_calls
    assert 1 in threshold_calls
    assert st_double.calls, "Streamlit interactions should be recorded"
