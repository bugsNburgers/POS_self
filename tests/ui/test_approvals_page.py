from __future__ import annotations

from pathlib import Path

from tests.ui.fake_streamlit import FakeStreamlit, load_page

PAGES_DIR = Path(__file__).resolve().parents[2] / "pages"


def test_approvals_page_handles_actions(monkeypatch):
    monkeypatch.setattr(
        "services.auth_service.require_role",
        lambda roles: {"role_name": roles[0], "user_id": 100},
    )

    pending_requests = [
        {
            "request_id": 1,
            "request_type": "DISCOUNT",
            "receipt_id": 200,
            "full_name": "Cashier One",
            "requested_by_name": "cashier1",
            "requested_at": "2024-01-01",
            "reason": "Holiday offer",
            "discount_amount": 50,
            "subtotal": 100,
            "discount_total": 10,
            "tax_total": 5,
            "grand_total": 95,
        },
        {
            "request_id": 2,
            "request_type": "VOID",
            "receipt_id": 201,
            "full_name": "Cashier Two",
            "requested_by_name": "cashier2",
            "requested_at": "2024-01-02",
            "reason": "Mistake",
            "discount_amount": 0,
            "subtotal": 0,
            "discount_total": 0,
            "tax_total": 0,
            "grand_total": 0,
        },
    ]

    monkeypatch.setattr(
        "services.approval_service.get_pending_approvals",
        lambda: pending_requests,
    )
    monkeypatch.setattr(
        "services.approval_service.DISCOUNT_THRESHOLD_PERCENT", 10
    )

    approve_calls = []
    reject_calls = []

    def fake_approve(request_id, user_id):
        approve_calls.append((request_id, user_id))
        return {"success": True, "message": "Approved"}

    def fake_reject(request_id, user_id, reason):
        reject_calls.append((request_id, user_id, reason))
        return {"success": True, "message": "Rejected"}

    monkeypatch.setattr("services.approval_service.approve_request", fake_approve)
    monkeypatch.setattr("services.approval_service.reject_request", fake_reject)

    monkeypatch.setattr(
        "services.approval_service.get_approval_history",
        lambda **kwargs: [
            {
                "request_id": 10,
                "receipt_id": 300,
                "request_type": "DISCOUNT",
                "status": "APPROVED",
                "requester_name": "Cashier",
                "requested_by_name": "cashier1",
                "requested_at": "2024-01-03",
                "approver_name": "Manager",
                "approved_by_name": "manager1",
                "approved_at": "2024-01-04",
                "discount_amount": 15,
                "reason": "Promo",
            }
        ],
    )

    st_sequences = {
        "button": [True, True, True, False, True, True, False, True],
        "text_area": ["Too risky", "Incorrect"],
        "selectbox": ["All", "All"],
        "number_input": [50],
    }

    st_double = FakeStreamlit(sequences=st_sequences)
    load_page(str(PAGES_DIR / "8_Approvals.py"), st_double, monkeypatch)

    assert approve_calls
    assert reject_calls
    assert st_double.reruns >= 2
