from sqlalchemy.exc import SQLAlchemyError

from app.application.read_models import OPERATIONAL_LIMIT, ReadModelBuilder, database_error
from app.domain.common import utc_now
from app.infrastructure.project_reads import ProjectReadRepository


class ResumePackageService:
    def __init__(self, factory, *, clock=utc_now):
        self.factory = factory
        self.clock = clock

    def get_resume_package(self, project_id, session_id=None):
        now = self.clock()
        try:
            with self.factory() as db, db.begin():
                repository = ProjectReadRepository(db, project_id)
                builder = ReadModelBuilder(repository, now)
                builder.row(repository.project())
                sessions = (
                    [repository.explicit_session(session_id)]
                    if session_id is not None
                    else repository.sessions(1)
                )
                previous = sessions[0] if sessions else None
                payload = builder.payload(previous) if previous else None
                handoff = payload["handoff_json"] if payload else {}
                result = {
                    "project_id": str(project_id),
                    "previous_work_session": builder.session_summary(previous)
                    if previous
                    else None,
                }
                for name in ("completed", "blocked", "decision_needed"):
                    result[name] = builder.entries(handoff.get(name, []))
                selections = (
                    repository.context_selections(previous["id"], OPERATIONAL_LIMIT)
                    if previous
                    else []
                )
                changes = (
                    repository.entity_changes(previous["id"], OPERATIONAL_LIMIT) if previous else []
                )
                result["context_selections"] = builder.collection(selections)
                for item in result["context_selections"]["items"]:
                    builder.reference("CONTEXT", item["context_id"])
                    item["freshness"] = builder.row({"updated_at": item["freshness"]})["updated_at"]
                    del item["work_session_id"]
                entity_changes = builder.collection(changes)
                for item in entity_changes["items"]:
                    builder.reference(item["entity_type"], item["entity_id"])
                result["changed"] = {
                    "handoff": builder.entries(handoff.get("changed", [])),
                    "entity_changes": entity_changes,
                }
                result["owner_judgement_needed"] = {
                    "handoff": builder.entries(handoff.get("owner_judgement_needed", [])),
                    "proposed_actions": builder.entries(
                        [
                            item
                            for item in handoff.get("proposed_actions", [])
                            if item["owner_decision"] == "PENDING"
                        ]
                    ),
                    "pending_approvals": builder.collection(
                        repository.approvals(OPERATIONAL_LIMIT) if previous else []
                    ),
                    "decision_drafts": builder.collection(
                        repository.decisions(OPERATIONAL_LIMIT, drafts=True) if previous else []
                    ),
                }
                result["open_questions"] = builder.questions(sessions)
                result["next_action"] = handoff.get("next_action")
                result["resume_point"] = None
                result["has_resume_information"] = bool(
                    previous
                    and (
                        previous["handoff_json"] is not None
                        or previous["resume_point_json"] is not None
                        or selections
                        or changes
                    )
                )
                return builder.finish(
                    result, resume_point=payload["resume_point"] if payload else None
                )
        except SQLAlchemyError as exc:
            raise database_error(exc) from exc
