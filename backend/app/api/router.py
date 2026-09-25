from fastapi import APIRouter

router = APIRouter(prefix="/api/v1")


@router.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/detail", tags=["system"])
def health_detail() -> dict[str, object]:
    return {
        "status": "ok",
        "database": "not-yet-initialized",
        "storage": "not-yet-initialized",
    }
