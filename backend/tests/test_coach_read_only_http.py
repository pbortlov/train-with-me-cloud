"""Training authorization through HTTP, using synthetic in-memory data only."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models import TrainingSpaceMembership, Workout
from app.db.session import get_db_session
from app.main import app


WORKOUT = {"activity": "run", "date": "2026-11-28", "distance": 5, "time": "22:00", "pace": 4.4}
PLAN = {"type": "run", "title": "Synthetic run", "date": "2026-11-29"}
PROGRAM = {"name": "Synthetic program", "duration_weeks": 1, "template_json": {"weekdaySlots": [{"weekday": 1, "title": "Strength A", "blocks": [{"sets": "3", "exercises": [{"name": "Squat", "reps": "8", "weight": 30}]}]}]}}


@pytest.fixture
def training():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    def sessions():
        with Session(engine) as session:
            yield session
    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_db_session] = sessions
    try:
        with TestClient(app) as client:
            def register(email):
                response = client.post("/api/auth/register", json={"email": email, "password": "synthetic-test-password", "display_name": "Test"})
                assert response.status_code == 201
                return {"Authorization": "Bearer " + response.json()["access_token"]}
            owner = register("athlete@example.test")
            coach = register("coach@example.test")
            outsider = register("outsider@example.test")
            response = client.post("/api/training-spaces", headers=owner, json={"name": "Synthetic"})
            assert response.status_code == 201
            sid = response.json()["id"]
            root = f"/api/training-spaces/{sid}"
            saved = client.post(root + "/workouts", headers=owner, json=WORKOUT)
            assert saved.status_code == 201
            plan = client.post(root + "/planned-sessions", headers=owner, json=PLAN)
            assert plan.status_code == 201
            template = client.post(root + "/program-templates", headers=owner, json=PROGRAM)
            assert template.status_code == 201
            instance = client.post(root + "/program-templates/" + template.json()["id"] + "/schedule", headers=owner, json={"start_date": "2026-12-01"})
            assert instance.status_code == 201
            invite = client.post(root + "/coach-invites", headers=owner)
            assert invite.status_code == 201
            assert client.post("/api/coach-invites/" + invite.json()["token"] + "/accept", headers=coach).status_code == 200
            yield client, {"owner": owner, "coach": coach, "outsider": outsider}, {
                "root": root, "sid": sid, "wid": saved.json()["id"], "pid": plan.json()["id"],
                "tid": template.json()["id"], "iid": instance.json()["id"], "engine": engine,
            }
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        engine.dispose()


MUTATIONS = [
    ("POST", "{root}/workouts", WORKOUT),
    ("PATCH", "{root}/workouts/{wid}", WORKOUT),
    ("DELETE", "{root}/workouts/{wid}", None),
    ("POST", "{root}/planned-sessions", PLAN),
    ("PATCH", "{root}/planned-sessions/{pid}", {"title": "Changed"}),
    ("DELETE", "{root}/planned-sessions/{pid}", None),
    ("PUT", "{root}/goals/run", {"target_json": {"distance": 10}}),
    ("POST", "{root}/program-templates", PROGRAM),
    ("PATCH", "{root}/program-templates/{tid}", PROGRAM),
    ("DELETE", "{root}/program-templates/{tid}", None),
    ("POST", "{root}/program-templates/{tid}/schedule", {"start_date": "2026-12-01"}),
    ("DELETE", "{root}/program-templates/instances/{iid}", None),
]


def test_training_mutation_methods_are_documented():
    paths = app.openapi()["paths"]
    route_ids = {
        "root": "/api/training-spaces/{training_space_id}",
        "wid": "{workout_id}",
        "pid": "{session_id}",
        "tid": "{template_id}",
        "iid": "{instance_id}",
    }
    for method, path, _ in MUTATIONS:
        documented_path = path.format(**route_ids).replace("/goals/run", "/goals/{activity}")
        assert method.lower() in paths[documented_path]


@pytest.mark.parametrize("method,path,payload", MUTATIONS)
@pytest.mark.parametrize("role,expected", [("coach", 403), ("outsider", 404)])
def test_training_writes_require_athlete_access(training, method, path, payload, role, expected):
    client, users, ids = training
    before = client.get(f"/api/imports/v2/export/{ids['sid']}", headers=users["owner"]).json()
    response = client.request(method, path.format(**ids), headers=users[role], **({"json": payload} if payload is not None else {}))
    assert response.status_code == expected
    after = client.get(f"/api/imports/v2/export/{ids['sid']}", headers=users["owner"]).json()
    before.pop("exportedAt", None)
    after.pop("exportedAt", None)
    assert after == before


@pytest.mark.parametrize("suffix", ["workouts", "planned-sessions", "goals", "program-templates", "program-templates/instances"])
def test_coach_can_still_review_training(training, suffix):
    client, users, ids = training
    assert client.get(ids["root"] + "/" + suffix, headers=users["coach"]).status_code == 200


@pytest.mark.parametrize("route", ["/api/imports/v1/commit", "/api/imports/v2/commit", "/api/imports/v1/backfill/{sid}"])
def test_coach_cannot_import_or_backfill(training, route):
    client, users, ids = training
    payload = {"trainingSpaceId": ids["sid"], "backup": {"workouts": [], "goals": {}}, "exportData": {"exportFormat": "train-with-me-cloud-v2-native"}}
    assert client.post(route.format(**ids), headers=users["coach"], json=payload).status_code == 403


def test_revoked_membership_cannot_read_or_write_with_old_token(training):
    client, users, ids = training
    with Session(ids["engine"]) as session:
        membership = session.scalar(select(TrainingSpaceMembership).where(TrainingSpaceMembership.training_space_id == ids["sid"], TrainingSpaceMembership.role == "coach"))
        session.delete(membership)
        session.commit()
    assert client.get(ids["root"] + "/workouts", headers=users["coach"]).status_code == 404
    assert client.post(ids["root"] + "/workouts", headers=users["coach"], json=WORKOUT).status_code == 404


def test_owner_keeps_edit_access(training):
    client, users, ids = training
    response = client.patch(ids["root"] + "/workouts/" + ids["wid"], headers=users["owner"], json={**WORKOUT, "notes": "Athlete correction"})
    assert response.status_code == 200
    assert response.json()["notes"] == "Athlete correction"


@pytest.mark.parametrize("method,path,payload", MUTATIONS)
def test_owner_keeps_training_write_access(training, method, path, payload):
    client, users, ids = training
    response = client.request(method, path.format(**ids), headers=users["owner"], **({"json": payload} if payload is not None else {}))
    # Deleting a template with an active instance must retain the existing guard.
    expected = 409 if method == "DELETE" and path == "{root}/program-templates/{tid}" else {"POST": 201, "PATCH": 200, "PUT": 200, "DELETE": 204}[method]
    assert response.status_code == expected


@pytest.mark.parametrize("source", ["manual", "v1_import"])
@pytest.mark.parametrize("coach_editable", [True, False])
@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
def test_source_and_legacy_flag_never_grant_coach_write_access(training, source, coach_editable, method):
    client, users, ids = training
    with Session(ids["engine"]) as session:
        saved = session.get(Workout, ids["wid"])
        saved.source = source
        saved.coach_editable = coach_editable
        session.commit()
    response = client.request(method, ids["root"] + "/workouts/" + ids["wid"], headers=users["coach"], **({"json": WORKOUT} if method == "PATCH" else {}))
    assert response.status_code == 403
    response = client.get(ids["root"] + "/workouts", headers=users["owner"])
    assert any(item["id"] == ids["wid"] for item in response.json())


@pytest.mark.parametrize("method,path,payload", MUTATIONS)
def test_unauthenticated_training_writes_are_denied(training, method, path, payload):
    client, _, ids = training
    response = client.request(method, path.format(**ids), **({"json": payload} if payload is not None else {}))
    assert response.status_code == 401
