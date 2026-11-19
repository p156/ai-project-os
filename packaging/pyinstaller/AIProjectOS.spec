import os
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

SPEC_DIR = Path(SPEC).resolve().parent
ROOT = SPEC_DIR.parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"

hiddenimports = collect_submodules("uvicorn") + collect_submodules("pystray")
owner_preview = os.environ.get("AI_PROJECT_OS_OWNER_PREVIEW_BUILD") == "1"

a = Analysis(
    [str(BACKEND / "app" / "launcher.py")],
    pathex=[str(BACKEND)],
    binaries=[],
    datas=[
        *((str(FRONTEND / name), "frontend") for name in ("index.html", "app.css", "app.js")),
        (str(BACKEND / "alembic.ini"), "."),
        (str(BACKEND / "migrations" / "env.py"), "migrations"),
        (str(BACKEND / "migrations" / "versions" / "*.py"), "migrations/versions"),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[str(SPEC_DIR / "owner_preview_runtime.py")] if owner_preview else [],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AIProjectOS",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    name="AIProjectOS",
)
