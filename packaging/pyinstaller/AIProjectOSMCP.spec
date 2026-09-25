from pathlib import Path

SPEC_DIR = Path(SPEC).resolve().parent
ROOT = SPEC_DIR.parents[1]
BACKEND = ROOT / "backend"

# Do not collect the entire "mcp" package. Doing so imports optional
# mcp.cli modules during analysis, which require the optional Typer CLI
# dependency even though AI Project OS only uses the MCP server runtime.
hiddenimports = [
    "mcp.server.fastmcp",
    "mcp.server.fastmcp.server",
]

a = Analysis(
    [str(BACKEND / "mcp_server.py")],
    pathex=[str(BACKEND)],
    binaries=[],
    datas=[],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["mcp.cli"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="AIProjectOSMCP",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)
