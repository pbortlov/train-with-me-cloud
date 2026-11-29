from app.main import app, health


def test_health_returns_ok() -> None:
    assert health() == {"status": "ok"}


def test_health_route_is_registered() -> None:
    route_paths = app.openapi()["paths"]

    assert "/api/health" in route_paths
    assert "/api/db-health" in route_paths
