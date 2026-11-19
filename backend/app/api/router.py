from fastapi import APIRouter

from app.api.backups import router as backups_router
from app.api.continuity import router as continuity_router
from app.api.markdown_sources import router as markdown_sources_router
from app.api.mcp_status import router as mcp_status_router
from app.api.owner_review import router as owner_review_router
from app.api.phase3 import router as phase3_router
from app.api.phase5 import router as phase5_router
from app.api.projects import router as projects_router
from app.api.search import router as search_router
from app.api.today import router as today_router
from app.api.top_action import router as top_action_router
from app.api.work import router as work_router

router = APIRouter(prefix="/api/v1")
router.include_router(projects_router)
router.include_router(work_router)
router.include_router(phase3_router)
router.include_router(phase5_router)
router.include_router(mcp_status_router)
router.include_router(search_router)
router.include_router(backups_router)
router.include_router(continuity_router)
router.include_router(today_router)
router.include_router(top_action_router)
router.include_router(owner_review_router)
router.include_router(markdown_sources_router)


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
