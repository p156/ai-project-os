import logging

from app.logging_config import configure_logging


def test_sensitive_message_is_redacted(tmp_path) -> None:
    configure_logging(tmp_path)
    logging.getLogger("test").warning("Authorization token=super-secret")
    for handler in logging.getLogger().handlers:
        handler.flush()
    text = (tmp_path / "application.log").read_text(encoding="utf-8")
    assert "super-secret" not in text
    assert "REDACTED" in text
