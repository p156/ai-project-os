# Packaging

Phase 0ではPyInstaller One-folderを第一候補として検証する。

## Build

Repository RootでPowerShellを開く。

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev,packaging]"
cd ..
python -m PyInstaller --clean --noconfirm packaging\pyinstaller\AIProjectOS.spec
```

生成物:

```text
dist\AIProjectOS\AIProjectOS.exe
```

## 実機確認

```powershell
.\dist\AIProjectOS\AIProjectOS.exe
```

確認項目:

- FastAPIが起動する
- Browserが自動で開く
- Frontendが表示される
- BackendがOnlineになる
- Tray Iconが表示される
- Tray Openが動く
- Browserを閉じても常駐する
- Tray Exitで終了する
- `%LOCALAPPDATA%\AIProjectOS` が作成される
- EXEを2回起動した場合に二重Backendが起動しない

## 未確認

実機で以下を確認するまでPackaging Taskは完了扱いにしない。

- Windows 11 x64でBuild成功
- EXEからFastAPI起動
- Browser Auto Open
- SQLite/User Data Directory書込み
- Python未導入環境で起動
- Node.js未導入環境で起動
