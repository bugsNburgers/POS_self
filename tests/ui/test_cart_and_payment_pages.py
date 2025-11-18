from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from tests.ui.fake_streamlit import FakeStreamlit, load_page

PAGES_DIR = Path(__file__).resolve().parents[2] / "pages"


def _run_page(filename: str, st_sequences: dict, monkeypatch, patches: dict | None = None, session_state: dict | None = None):
    st_double = FakeStreamlit(sequences=st_sequences)
    if session_state:
        st_double.session_state.update(session_state)
    load_page(str(PAGES_DIR / filename), st_double, monkeypatch, patches)
    return st_double


def test_cart_page_happy_flow(monkeypatch):
    def fake_add(cart, sku, qty):
        item = {
            "sku": sku or "SKU123",
            "product_id": 1,
            "name": "Sample",
            "qty": qty,
            "unit_price": Decimal("10.00"),
            "discount": Decimal("0.00"),
            "gst_amount": Decimal("0.00"),
            "line_total": Decimal("10.00"),
        }
        cart.append(item)
        return item, cart

    def fake_update(cart, sku, qty):
        cart[0]["qty"] = qty
        cart[0]["line_total"] = Decimal("20.00")
        return cart[0]

    def fake_discount(cart, sku, discount):
        cart[0]["discount"] = discount
        return cart[0]

    def fake_recalc(cart):
        return (
            Decimal("20.00"), Decimal("1.00"), Decimal("3.00"), Decimal("22.00")
        )

    monkeypatch.setattr("services.cart_service.add_to_session_cart", fake_add)
    monkeypatch.setattr("services.cart_service.update_item_qty", fake_update)
    monkeypatch.setattr("services.cart_service.apply_line_discount", fake_discount)
    monkeypatch.setattr("services.cart_service.recalc_taxes_and_totals", fake_recalc)

    st_sequences = {
        "text_input": ["SKU123", "SKU123", "SKU123"],
        "number_input": [2, 5, 10.0],
        "button": [True, True, True, True],
    }

    st_double = _run_page(
        "1_Cart.py",
        st_sequences,
        monkeypatch,
        session_state={"cart": [], "active_receipt_id": None},
    )

    assert st_double.session_state["cart"], "cart should have an item"
    assert st_double.session_state["cart"][0]["qty"] == 5
    assert any(call[0] == "success" for call in st_double.calls)


def test_payment_page_cashier_flow(monkeypatch):
    def fake_require_role(_roles):
        return {"user_id": 7, "role_name": "CASHIER"}

    monkeypatch.setattr("services.auth_service.require_role", fake_require_role)

    def fake_open(cart, active_receipt_id):
        return 42

    def fake_sync(receipt_id, cart):
        return (
            Decimal("90.00"), Decimal("5.00"), Decimal("8.00"), Decimal("93.00")
        )

    def fake_preview(_rid):
        return [{"sku": "SKU123", "qty": 1}]

    def fake_process_cash(rid, amount_due, tendered):
        assert tendered >= amount_due
        return {"status": "APPROVED", "change": "0.00"}

    def fake_process_card(rid, amount_due, method):
        return {"status": "APPROVED"}

    monkeypatch.setattr("services.payment_service.open_receipt_if_needed", fake_open)
    monkeypatch.setattr("services.payment_service.sync_totals_to_receipt", fake_sync)
    monkeypatch.setattr("services.payment_service.get_receipt_cart_preview", fake_preview)
    monkeypatch.setattr("services.payment_service.process_cash", fake_process_cash)
    monkeypatch.setattr("services.payment_service.process_card_or_upi", fake_process_card)
    monkeypatch.setattr(
        "services.cart_service.recalc_taxes_and_totals",
        lambda cart: (
            Decimal("90.00"), Decimal("5.00"), Decimal("8.00"), Decimal("93.00")
        ),
    )

    def fake_db_fetch_one(query, params):
        if "receipts" in query:
            return {
                "subtotal": "90.00",
                "discount_total": "5.00",
                "tax_total": "8.00",
                "grand_total": "93.00",
                "status": "OPEN",
            }
        return {"count": 0}

    def fake_db_fetch_all(_query, _params=None):
        return []

    monkeypatch.setattr("services.db.fetch_one", fake_db_fetch_one)
    monkeypatch.setattr("services.db.fetch_all", fake_db_fetch_all)

    void_calls = {}

    def fake_request_void(rid, user_id, reason):
        void_calls["request"] = (rid, user_id, reason)
        return 55

    def fake_manager_override(rid, user_id, reason):
        void_calls["override"] = (rid, user_id, reason)

    monkeypatch.setattr(
        "services.approval_service.request_void_approval", fake_request_void
    )
    monkeypatch.setattr(
        "services.approval_service.manager_override_void", fake_manager_override
    )

    st_sequences = {
        "button": [True, True, True, False],
        "selectbox": ["CASH"],
        "number_input": [100.0],
        "text_area": ["Need approval"],
    }

    session_state = {
        "cart": [
            {
                "sku": "SKU123",
                "product_id": 1,
                "name": "Sample",
                "qty": 1,
                "unit_price": Decimal("90.00"),
                "discount": Decimal("0.00"),
                "gst_amount": Decimal("0.00"),
                "line_total": Decimal("90.00"),
            }
        ],
        "active_receipt_id": 24,
    }

    st_double = _run_page("2_Payment.py", st_sequences, monkeypatch, session_state=session_state)

    assert "request" in void_calls
    assert st_double.session_state["cart"] == []


def test_payment_page_manager_override(monkeypatch):
    def fake_require_role(_roles):
        return {"user_id": 99, "role_name": "MANAGER"}

    monkeypatch.setattr("services.auth_service.require_role", fake_require_role)

    monkeypatch.setattr("services.payment_service.open_receipt_if_needed", lambda *a, **k: 99)
    monkeypatch.setattr(
        "services.payment_service.sync_totals_to_receipt",
        lambda *a, **k: (Decimal("0"),) * 4,
    )
    monkeypatch.setattr("services.payment_service.get_receipt_cart_preview", lambda *_: [])
    monkeypatch.setattr(
        "services.payment_service.process_card_or_upi",
        lambda *_: {"status": "APPROVED"},
    )
    monkeypatch.setattr(
        "services.payment_service.process_cash",
        lambda *_: {"status": "APPROVED", "change": "0"},
    )
    monkeypatch.setattr(
        "services.cart_service.recalc_taxes_and_totals",
        lambda cart: (
            Decimal("0.00"), Decimal("0.00"), Decimal("0.00"), Decimal("0.00")
        ),
    )

    monkeypatch.setattr(
        "services.db.fetch_one",
        lambda *_, **__: {
            "subtotal": "0",
            "discount_total": "0",
            "tax_total": "0",
            "grand_total": "0",
            "status": "OPEN",
        },
    )

    monkeypatch.setattr("services.db.fetch_all", lambda *_: [])

    override_called = {}

    def fake_manager_override(rid, uid, reason):
        override_called["args"] = (rid, uid, reason)

    monkeypatch.setattr(
        "services.approval_service.manager_override_void", fake_manager_override
    )
    monkeypatch.setattr(
        "services.approval_service.request_void_approval", lambda *_, **__: 0
    )

    st_sequences = {
        "button": [True, True, False, True],
        "selectbox": ["CARD"],
        "text_area": ["Manager override"],
    }

    session_state = {
        "cart": [],
        "active_receipt_id": 77,
    }

    st_double = _run_page("2_Payment.py", st_sequences, monkeypatch, session_state=session_state)

    assert "args" in override_called
    assert st_double.reruns >= 1
