from app.config import Settings


def test_settings_uses_explicit_root(tmp_path) -> None:
    settings = Settings.load(tmp_path / "AIProjectOS")
    assert settings.host == "127.0.0.1"
    assert settings.paths.root == (tmp_path / "AIProjectOS").resolve()
