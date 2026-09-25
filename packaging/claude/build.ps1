param(
    [string]$Output = "dist\claude\ai-project-os.mcpb"
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$Python = Join-Path $Root "backend\.venv\Scripts\python.exe"
$Stage = Join-Path $Root "build\claude-mcpb"
$ServerDir = Join-Path $Stage "server"
$McpExe = Join-Path $Root "dist\AIProjectOSMCP.exe"
$OutputPath = Join-Path $Root $Output

if (-not (Test-Path $Python)) {
    throw "Python venv not found: $Python"
}

Push-Location $Root
try {
    & $Python -m PyInstaller --clean --noconfirm "packaging\pyinstaller\AIProjectOSMCP.spec"
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }

    Remove-Item -Recurse -Force $Stage -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $ServerDir | Out-Null
    Copy-Item "packaging\claude\manifest.json" (Join-Path $Stage "manifest.json")
    Copy-Item $McpExe (Join-Path $ServerDir "AIProjectOSMCP.exe")

    New-Item -ItemType Directory -Force (Split-Path $OutputPath -Parent) | Out-Null

    npx --yes @anthropic-ai/mcpb validate $Stage
    if ($LASTEXITCODE -ne 0) { throw "MCPB manifest validation failed." }

    npx --yes @anthropic-ai/mcpb pack $Stage $OutputPath
    if ($LASTEXITCODE -ne 0) { throw "MCPB pack failed." }

    Write-Host ""
    Write-Host "Created: $OutputPath"
} finally {
    Pop-Location
}
