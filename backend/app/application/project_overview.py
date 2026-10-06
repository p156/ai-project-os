from sqlalchemy.exc import SQLAlchemyError

from app.application.read_models import (
    OPERATIONAL_LIMIT,
    QUESTION_SESSION_LIMIT,
    RECENT_LIMIT,
    STALE_THRESHOLD,
    ReadModelBuilder,
    database_error,
)
from app.domain.common import utc_now
from app.infrastructure.project_reads import ProjectReadRepository


class ProjectOverviewService:
    def __init__(self, factory, *, clock=utc_now):
        self.factory = factory
        self.clock = clock

    def get_project_overview(self, project_id):
        now = self.clock()
        try:
            with self.factory() as db, db.begin():
                repository = ProjectReadRepository(db, project_id)
                builder = ReadModelBuilder(repository, now)
                result = {"project": builder.row(repository.project())}
                result["active_goals"] = builder.collection(
                    repository.active_goals(OPERATIONAL_LIMIT)
                )
                for category in ("open", "blocked", "due", "stale"):
                    result[f"{category}_tasks"] = builder.collection(
                        repository.tasks(
                            category, builder.now, builder.now - STALE_THRESHOLD, OPERATIONAL_LIMIT
                        )
                    )
                result["decision_drafts"] = builder.collection(
                    repository.decisions(OPERATIONAL_LIMIT, drafts=True)
                )
                result["pending_approvals"] = builder.collection(
                    repository.approvals(OPERATIONAL_LIMIT)
                )
                result["recent_decisions"] = builder.collection(
                    repository.decisions(RECENT_LIMIT), RECENT_LIMIT
                )
                result["recent_activities"] = builder.collection(
                    repository.activities(RECENT_LIMIT), RECENT_LIMIT
                )
                result["recent_artifacts"] = builder.collection(
                    repository.artifacts(RECENT_LIMIT), RECENT_LIMIT
                )
                sessions = repository.sessions(QUESTION_SESSION_LIMIT + 1)
                result["last_ai_work_session"] = (
                    builder.session_summary(sessions[0]) if sessions else None
                )
                result["open_questions"] = builder.questions(
                    sessions[:QUESTION_SESSION_LIMIT],
                    scope_truncated=len(sessions) > QUESTION_SESSION_LIMIT,
                    source_limit=QUESTION_SESSION_LIMIT,
                )
                return builder.finish(result)
        except SQLAlchemyError as exc:
            raise database_error(exc) from exc
