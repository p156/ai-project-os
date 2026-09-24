from fastapi import FastAPI

app = FastAPI(
    title="AI Project OS",
    version="0.1.0",
    docs_url="/docs",
    redoc_url=None,
)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    """Return the minimum liveness status for the local backend."""
    return {"status": "ok"}
