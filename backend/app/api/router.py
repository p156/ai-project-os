from fastapi import APIRouter

from app.api.projects import router as projects_router

router = APIRouter(prefix="/api/v1")
router.include_router(projects_router)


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
