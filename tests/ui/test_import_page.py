from __future__ import annotations

from pathlib import Path

from tests.ui.fake_streamlit import FakeStreamlit, load_page

PAGES_DIR = Path(__file__).resolve().parents[2] / "pages"


class FakeUpload:
    def __init__(self, name: str, payload: bytes, file_type: str = "text/csv") -> None:
        self.name = name
        self.type = file_type
        self._payload = payload
        self.size = len(payload)

    def read(self) -> bytes:
        return self._payload


def test_import_products_csv(monkeypatch):
    monkeypatch.setattr(
        "services.auth_service.require_role", lambda roles: {"role_name": roles[0]}
    )

    monkeypatch.setattr(
        "services.import_service.get_import_template_csv", lambda: "sku,name"
    )
    monkeypatch.setattr(
        "services.import_service.get_import_template_json", lambda: "{}"
    )

    import_calls = {}

    def fake_import_csv(content: bytes):
        import_calls["csv"] = content
        return {
            "total": 1,
            "success": [{"row": 1, "sku": "SKU1", "name": "Sample"}],
            "errors": [
                {
                    "row": 2,
                    "data": {"sku": "SKU2"},
                    "errors": ["Invalid price"],
                }
            ],
        }

    monkeypatch.setattr("services.import_service.import_from_csv", fake_import_csv)
    monkeypatch.setattr(
        "services.import_service.import_from_json",
        lambda *_: {"total": 0, "success": [], "errors": []},
    )

    upload = FakeUpload("products.csv", b"sku,name,price\nSKU1,Item,10")

    st_sequences = {
        "file_uploader": [upload],
        "button": [True],
    }

    st_double = FakeStreamlit(sequences=st_sequences)
    load_page(str(PAGES_DIR / "5_Import_Products.py"), st_double, monkeypatch)

    assert "csv" in import_calls
    assert any(call[0] == "metric" for call in st_double.calls)
