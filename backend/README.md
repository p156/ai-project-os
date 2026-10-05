# Backend

Phase 0 Technical Spike用の最小FastAPI Backendです。

## Requirements

- Python 3.12

## Setup

PowerShell:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

## Run

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

確認先:

- `http://127.0.0.1:8000/health`
- `http://127.0.0.1:8000/docs`

`/health` の期待値:

```json
{"status":"ok"}
```

## Test

Frontend DOM Testもpytestで実行します。
Node.jsを用意し、初回は次を実行してください。

```powershell
cd ../frontend
npm ci
cd ../backend
```

```powershell
pytest
```

## Security note

Technical Spike段階でも外部公開は行わず、Uvicornは `127.0.0.1` にBindして起動してください。
