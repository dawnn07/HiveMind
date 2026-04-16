# backend/tests/test_graph_service.py
import uuid
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from tests.conftest import make_graph_state


TEAM_ID = uuid.uuid4()
CHANNEL_ID = "discord-channel-123"
CONV_ID = uuid.uuid4()


def make_mock_team():
    team = MagicMock()
    team.id = TEAM_ID
    return team


def make_mock_conv():
    conv = MagicMock()
    conv.id = CONV_ID
    conv.team_id = TEAM_ID
    return conv


def make_mock_agent(role, display_order=0, is_decider=False):
    a = MagicMock()
    a.id = uuid.uuid4()
    a.role = role
    a.name = f"{role.upper()}-AI"
    a.description = "desc"
    a.personality = "p"
    a.system_prompt = "sys"
    a.display_order = display_order
    a.is_decider = is_decider
    a.is_active = True
    return a


@pytest.mark.asyncio
async def test_graph_service_run_returns_responses(mock_db):
    from services.graph_service import GraphService

    mock_agents_list = [
        make_mock_agent("pm", display_order=0),
        make_mock_agent("engineer", display_order=1),
        make_mock_agent("marketing", display_order=2),
        make_mock_agent("finance", display_order=3),
        make_mock_agent("ceo", display_order=4, is_decider=True),
    ]

    mock_db.execute.return_value.scalar_one_or_none.side_effect = [
        make_mock_team(),   # team lookup
        make_mock_conv(),   # upsert_conversation
        None,               # get_history (no messages)
    ]
    mock_db.execute.return_value.scalars.return_value.all.return_value = mock_agents_list

    final_state = make_graph_state(
        agent_outputs={"pm": "PM brief", "engineer": "eng",
                       "marketing": "mkt", "finance": "fin"},
        final_summary="DECISION: go",
        disagreement_detected=False,
        current_node="decider_summary",
    )

    with (
        patch.object(GraphService, "_resolve_team_from_channel", new_callable=AsyncMock, return_value=TEAM_ID),
        patch.object(GraphService, "_load_agents_config", new_callable=AsyncMock, return_value=[
            {"id": str(a.id), "role": a.role, "name": a.name, "description": a.description,
             "personality": a.personality, "system_prompt": a.system_prompt,
             "display_order": a.display_order, "is_decider": a.is_decider}
            for a in mock_agents_list
        ]),
        patch("services.graph_service.upsert_conversation", new_callable=AsyncMock) as mock_upsert,
        patch("services.graph_service.save_message", new_callable=AsyncMock),
        patch("services.graph_service.get_history", new_callable=AsyncMock, return_value=[]),
        patch("services.graph_service.save_graph_state", new_callable=AsyncMock),
        patch("services.graph_service.asyncio.to_thread", new_callable=AsyncMock, return_value=final_state),
    ):
        mock_upsert.return_value = make_mock_conv()
        mock_db.execute.return_value.scalar_one_or_none.return_value = make_mock_team()

        service = GraphService(graph=MagicMock())
        result = await service.run(
            db=mock_db,
            message="Build a SaaS",
            team_id=str(TEAM_ID),
            channel_id=CHANNEL_ID,
            mode="discuss",
        )

    assert "responses" in result
    assert "graph_run_id" in result
    assert result["mode"] == "discuss"


@pytest.mark.asyncio
async def test_graph_service_run_raises_404_for_missing_team(mock_db):
    from services.graph_service import GraphService
    from fastapi import HTTPException

    # _resolve_team_from_channel returns a team_id, but the team doesn't exist
    with patch.object(
        GraphService, "_resolve_team_from_channel",
        new_callable=AsyncMock, return_value=uuid.uuid4(),
    ):
        mock_db.execute.return_value.scalar_one_or_none.return_value = None

        service = GraphService(graph=MagicMock())
        with pytest.raises(HTTPException) as exc:
            await service.run(
                db=mock_db,
                message="test",
                team_id=str(uuid.uuid4()),
                channel_id="ch",
                mode="discuss",
            )
        assert exc.value.status_code == 404
