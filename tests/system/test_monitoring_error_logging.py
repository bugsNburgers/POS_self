"""TC-030: Validate error handling when persistence fails."""


def test_log_error_falls_back_to_file(monkeypatch, tmp_path, monitoring_service_module):
    """Ensure error logging survives DB outages by writing to fallback storage."""
    monitoring_service = monitoring_service_module

    def failing_execute(*args, **kwargs):
        raise RuntimeError("database offline")

    monkeypatch.setattr(monitoring_service.db, "execute", failing_execute)
    monkeypatch.chdir(tmp_path)

    try:
        raise ValueError("Simulated payment failure")
    except ValueError as err:
        monitoring_service.log_error(
            "PAYMENT_FAILURE",
            str(err),
            user_id=99,
            receipt_id=55,
            severity="HIGH",
        )

    fallback_path = tmp_path / "error_log_fallback.txt"
    assert fallback_path.exists()
    content = fallback_path.read_text()
    assert "PAYMENT_FAILURE" in content
    assert "Simulated payment failure" in content
    assert "ValueError" in content
