from app.paths import ensure_app_paths


def test_ensure_app_paths_creates_expected_directories(tmp_path) -> None:
    paths = ensure_app_paths(tmp_path / "AIProjectOS")
    assert paths.root.is_dir()
    assert paths.data.is_dir()
    assert paths.artifacts.is_dir()
    assert paths.backups.is_dir()
    assert paths.logs.is_dir()
    assert paths.temp.is_dir()
    assert paths.runtime.is_dir()
    assert paths.database == paths.data / "project-os.sqlite3"
