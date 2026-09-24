# Packaging

Phase 0ではPyInstaller One-folderを第一候補として検証する。

## Build

PowerShellでRepository Rootから実行する。

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev,packaging]"
cd ..
pyinstaller packaging\pyinstaller\AIProjectOS.spec
```

生成物は `dist/AIProjectOS/` を想定する。

## 未確認

実機で以下を確認するまでPackaging Taskは完了扱いにしない。

- Windows 11 x64でBuild成功
- EXEからFastAPI起動
- Browser Auto Open
- SQLite/User Data Directory書込み
- Python未導入環境で起動
- Node.js未導入環境で起動
