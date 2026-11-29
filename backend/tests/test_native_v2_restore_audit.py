"""Native V2 restore evidence and explicit safety gaps; synthetic data only."""
from copy import deepcopy
from datetime import date, datetime
import time

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.models import (
    ImportedV2Identity, PlannedSession, ProgramInstance, ProgramTemplate,
    SprintSet, TrainingGoal, User, Workout, WorkoutSet, WorkoutStrengthExercise,
)
from app.imports.routes import commit_v2_cloud_data, export_v2_cloud_data
from app.imports.schemas import V2ImportCommitRequest
from app.spaces.routes import create_training_space
from app.spaces.schemas import TrainingSpaceCreateRequest


@pytest.fixture(autouse=True)
def audit_timezone(monkeypatch):
    if not hasattr(time, "tzset"):
        pytest.skip("Timezone audit requires POSIX tzset")
    monkeypatch.setenv("TZ", "UTC")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


@pytest.fixture
def audit():
    engine = create_engine("sqlite:///:memory:")
    @event.listens_for(engine, "connect")
    def foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        owner = User(email="athlete@example.test", display_name="Synthetic athlete", password_hash="unused-test-only")
        other = User(email="other@example.test", display_name="Other athlete", password_hash="unused-test-only")
        db.add_all([owner, other])
        db.commit()
        source = create_training_space(TrainingSpaceCreateRequest(name="Source"), owner, db)
        target = create_training_space(TrainingSpaceCreateRequest(name="Restore"), owner, db)
        unrelated = create_training_space(TrainingSpaceCreateRequest(name="Unrelated"), other, db)
        stamp = datetime(2026, 11, 28, 12, 0)
        strength = Workout(training_space_id=source.id, activity="strength", date=date(2026, 11, 27), notes="Exact set order", created_at=stamp)
        strength.strength_exercises = [
            WorkoutStrengthExercise(order=1, name="Squat", sets=[
                WorkoutSet(order=1, reps=10, weight=30, load_type="kg"),
                WorkoutSet(order=2, reps=8, weight=32.5, load_type="kg"),
            ]),
            WorkoutStrengthExercise(order=2, name="Pull-up", sets=[WorkoutSet(order=1, reps=6, load_type="bodyweight")]),
            WorkoutStrengthExercise(order=3, name="Band row", sets=[WorkoutSet(order=1, reps=12, load_type="band", band_color="red")]),
        ]
        run = Workout(training_space_id=source.id, activity="run", date=date(2026, 11, 28), distance=5, time="22:00", pace=4.4, notes="Synthetic run", created_at=stamp)
        sprint = Workout(training_space_id=source.id, activity="sprint", date=date(2026, 11, 29), sprint_feeling="sharp", created_at=stamp)
        sprint.sprint_sets = [SprintSet(order=1, distance_m=20, time_sec=3.21), SprintSet(order=2, distance_m=20, time_sec=3.19)]
        template = ProgramTemplate(training_space_id=source.id, name="Synthetic program", duration_weeks=2, template_json={"weekdaySlots": []}, notes="Template", created_at=stamp, updated_at=stamp)
        db.add_all([strength, run, sprint, template])
        db.flush()
        instance = ProgramInstance(training_space_id=source.id, template_id=template.id, template_name=template.name, start_date=date(2026, 11, 23), duration_weeks=2, generated_session_ids=[], created_at=stamp)
        db.add(instance)
        db.flush()
        planned = PlannedSession(training_space_id=source.id, type="strength", title="Moved strength session", date=date(2026, 11, 27), phase_template_id=template.id, phase_instance_id=instance.id, phase_slot_id="slot-a", phase_week_index=0, generated_date=date(2026, 11, 23), date_moved_manually=True, modification_note="Athlete moved it", actual_json={"notes": "Completed work"}, details_json={"blocks": [{"sets": "3", "exercises": [{"name": "Squat", "reps": "8-10"}]}]}, linked_workout_id=strength.id, status="modified", source="phase-generated", created_at=stamp)
        db.add(planned)
        db.flush()
        instance.generated_session_ids = [planned.id]
        for activity, goal in [("strength", {"exercise": "Squat", "weight": 100, "reps": 5}), ("run", {"distance": 5, "time": "21:00"}), ("sprint", {"distance": 20, "time": 3.1})]:
            db.add(TrainingGoal(training_space_id=source.id, activity=activity, target_json=goal, notes="Synthetic goal", created_at=stamp, updated_at=stamp))
        db.commit()
        yield db, owner, other, source.id, target.id, unrelated.id
    engine.dispose()


def commit(db, owner, target, payload):
    return commit_v2_cloud_data(V2ImportCommitRequest(trainingSpaceId=target, exportData=payload), owner, db)


def canonical(value, mapping):
    if isinstance(value, dict):
        return {key: canonical(item, mapping) for key, item in value.items() if key not in {"exportedAt", "trainingSpace"}}
    if isinstance(value, list):
        return [canonical(item, mapping) for item in value]
    return mapping.get(value, value) if isinstance(value, str) else value


def test_native_roundtrip_preserves_all_exported_training_and_links(audit):
    db, owner, _, source, target, _ = audit
    before = export_v2_cloud_data(source, owner, db)
    counts = commit(db, owner, target, before)
    assert (counts.imported_workout_count, counts.imported_training_goal_count) == (3, 3)
    assert counts.imported_program_template_count == counts.imported_program_instance_count == counts.imported_planned_session_count == 1
    assert counts.warnings == []
    identities = db.scalars(select(ImportedV2Identity).where(ImportedV2Identity.training_space_id == target)).all()
    mapping = {identity.target_id: identity.source_id for identity in identities}
    mapping[target] = source
    after = export_v2_cloud_data(target, owner, db)
    assert canonical(after, mapping) == canonical(before, {})
    assert len(identities) == 9


def test_reimport_does_not_duplicate_native_records(audit):
    db, owner, _, source, target, _ = audit
    payload = export_v2_cloud_data(source, owner, db)
    commit(db, owner, target, payload)
    before = export_v2_cloud_data(target, owner, db)
    counts = commit(db, owner, target, payload)
    assert counts.imported_workout_count == counts.imported_training_goal_count == 0
    assert counts.existing_workout_count == counts.existing_training_goal_count == 3
    assert canonical(export_v2_cloud_data(target, owner, db), {}) == canonical(before, {})


def test_unrelated_account_cannot_export_or_restore(audit):
    db, owner, other, source, target, _ = audit
    payload = export_v2_cloud_data(source, owner, db)
    with pytest.raises(HTTPException) as read:
        export_v2_cloud_data(source, other, db)
    assert read.value.status_code == 404
    with pytest.raises(HTTPException) as write:
        commit(db, other, target, payload)
    assert write.value.status_code == 404
    assert export_v2_cloud_data(target, owner, db)["workouts"] == []


@pytest.mark.parametrize("marker", [None, "train-with-me-cloud-v2"])
def test_version_two_number_is_not_enough_without_native_marker(audit, marker):
    db, owner, _, _, target, _ = audit
    payload = {"version": 2, "workouts": [], "goals": {}}
    if marker:
        payload["exportFormat"] = marker
    with pytest.raises(HTTPException) as rejected:
        commit(db, owner, target, payload)
    assert rejected.value.status_code == 400


@pytest.mark.xfail(strict=True, reason="C02 blocker: invalid dates silently become today's date")
def test_restore_rejects_invalid_dates_without_writing(audit):
    db, owner, _, source, target, _ = audit
    payload = deepcopy(export_v2_cloud_data(source, owner, db))
    payload["workouts"][0]["date"] = "invalid-date"
    with pytest.raises(HTTPException):
        commit(db, owner, target, payload)
    assert export_v2_cloud_data(target, owner, db)["workouts"] == []


@pytest.mark.xfail(strict=True, reason="C02 blocker: malformed collections silently restore as empty")
def test_restore_rejects_malformed_collections_without_writing(audit):
    db, owner, _, source, target, _ = audit
    payload = deepcopy(export_v2_cloud_data(source, owner, db))
    payload["workouts"] = "not-an-array"
    with pytest.raises(HTTPException):
        commit(db, owner, target, payload)
    assert export_v2_cloud_data(target, owner, db)["programTemplates"] == []


@pytest.mark.xfail(strict=True, reason="C02 blocker: same-space restore duplicates native source records")
def test_restore_into_source_space_does_not_duplicate_training(audit):
    db, owner, _, source, _, _ = audit
    payload = export_v2_cloud_data(source, owner, db)
    commit(db, owner, source, payload)
    assert len(export_v2_cloud_data(source, owner, db)["workouts"]) == 3


@pytest.mark.xfail(strict=True, reason="C02 blocker: SQLite naive workout timestamps drift on non-UTC hosts")
def test_restore_preserves_workout_creation_timestamps_on_non_utc_host(audit, monkeypatch):
    db, owner, _, source, target, _ = audit
    monkeypatch.setenv("TZ", "Europe/Prague")
    time.tzset()
    payload = export_v2_cloud_data(source, owner, db)
    commit(db, owner, target, payload)
    restored = export_v2_cloud_data(target, owner, db)
    assert [item["createdAt"] for item in restored["workouts"]] == [item["createdAt"] for item in payload["workouts"]]
