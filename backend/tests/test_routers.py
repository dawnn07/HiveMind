# backend/tests/test_routers.py
import uuid
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient


def make_app():
    """Build a fresh app with mocked graph for each test."""
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    from database import get_db

    app = FastAPI()
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_headers=["*"], allow_methods=["*"])

    mock_db = AsyncMock()
    # Fix Python 3.14: AsyncMock.return_value is AsyncMock, making scalar_one_or_none()
    # return a coroutine. Use a plain MagicMock so sync methods work correctly.
    mock_db.execute = AsyncMock(return_value=MagicMock())
    app.dependency_overrides[get_db] = lambda: mock_db

    from routers import graph as graph_router, conversations as conv_router, teams as teams_router
    app.include_router(graph_router.router)
    app.include_router(conv_router.router)
    app.include_router(teams_router.router)

    @app.get("/health")
    def health():
        return {"status": "ok", "version": "2.0.0", "langgraph": "enabled"}

    return app, mock_db


def test_health_returns_200():
    app, _ = make_app()
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["langgraph"] == "enabled"


def test_graph_run_returns_200_with_valid_payload():
    app, mock_db = make_app()
    mock_service_result = {
        "graph_run_id": str(uuid.uuid4()),
        "conversation_id": str(uuid.uuid4()),
        "mode": "discuss",
        "graph_phase": "complete",
        "disagreement_triggered": False,
        "responses": [{"node": "decider_summary", "agent": "CEO-AI", "role": "ceo", "content": "DECISION: go"}],
        "timestamp": "2026-04-01T00:00:00+00:00",
    }
    with patch("routers.graph.GraphService") as MockService:
        MockService.return_value.run = AsyncMock(return_value=mock_service_result)
        client = TestClient(app)
        resp = client.post(
            "/graph/run",
            json={"message": "Build SaaS", "team_id": str(uuid.uuid4()), "channel_id": "ch-1", "mode": "discuss"},
            headers={"X-API-Key": "changeme"},
        )
    assert resp.status_code == 200
    assert resp.json()["mode"] == "discuss"


def test_graph_run_rejects_invalid_mode():
    app, _ = make_app()
    client = TestClient(app)
    resp = client.post(
        "/graph/run",
        json={"message": "test", "team_id": str(uuid.uuid4()), "channel_id": "ch", "mode": "invalid"},
        headers={"X-API-Key": "changeme"},
    )
    assert resp.status_code == 422


def test_graph_state_returns_404_for_missing_run_id():
    app, mock_db = make_app()
    with patch("routers.graph.get_graph_state_by_run_id", new_callable=AsyncMock, return_value=None):
        client = TestClient(app)
        resp = client.get("/graph/state/nonexistent-run", headers={"X-API-Key": "changeme"})
    assert resp.status_code == 404


def test_conversations_history_returns_404_for_unknown_channel():
    app, mock_db = make_app()
    mock_db.execute.return_value.scalar_one_or_none.return_value = None
    client = TestClient(app)
    resp = client.get("/conversations/unknown-channel", headers={"X-API-Key": "changeme"})
    assert resp.status_code == 404
