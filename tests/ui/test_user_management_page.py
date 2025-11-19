from __future__ import annotations

from pathlib import Path

from tests.ui.fake_streamlit import FakeStreamlit, load_page

PAGES_DIR = Path(__file__).resolve().parents[2] / "pages"


def test_user_management_page(monkeypatch):
    created_users = []
    toggled = []

    monkeypatch.setattr(
        "services.auth_service.require_role", lambda roles: {"role_name": roles[0], "user_id": 5}
    )

    users = [
        {
            "user_id": 1,
            "username": "active.user",
            "full_name": "Active User",
            "role_name": "CASHIER",
            "is_active": True,
            "created_at": "2024-01-01",
            "last_login": "2024-01-05",
        },
        {
            "user_id": 2,
            "username": "inactive.user",
            "full_name": "Inactive User",
            "role_name": "AUDITOR",
            "is_active": False,
            "created_at": "2024-01-02",
            "last_login": None,
        },
    ]

    monkeypatch.setattr("services.auth_service.get_all_users", lambda: users)

    def fake_create_user(**kwargs):
        created_users.append(kwargs)
        return 10

    monkeypatch.setattr("services.auth_service.create_user", fake_create_user)

    monkeypatch.setattr(
        "services.auth_service.deactivate_user", lambda user_id: toggled.append((user_id, False))
    )
    monkeypatch.setattr(
        "services.auth_service.activate_user", lambda user_id: toggled.append((user_id, True))
    )

    st_sequences = {
        "button": [True, True],
        "text_input": ["new.user", "New User", "Password1", "Password1"],
        "selectbox": ["MANAGER"],
        "form_submit_button": [True],
    }

    st_double = FakeStreamlit(sequences=st_sequences)
    st_double.session_state["user"] = {"role_name": "MANAGER", "user_id": 5}

    load_page(str(PAGES_DIR / "user_management.py"), st_double, monkeypatch)

    assert len(created_users) == 1
    assert toggled == [(1, False), (2, True)]
    assert st_double.reruns >= 1
