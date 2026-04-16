# backend/tests/test_nodes.py
from unittest.mock import patch, MagicMock
from tests.conftest import make_graph_state

# ── intake ───────────────────────────────────────────────────────────────────

def test_intake_writes_agent_output():
    from graph.nodes.intake import intake
    state = make_graph_state()

    mock_output = MagicMock()
    mock_output.__str__ = lambda self: "PM structured brief"

    with patch("graph.nodes.intake.Crew") as MockCrew:
        MockCrew.return_value.kickoff.return_value = mock_output
        result = intake(state)

    assert result["agent_outputs"]["pm"] == "PM structured brief"


def test_intake_sets_current_node():
    from graph.nodes.intake import intake
    state = make_graph_state()

    with patch("graph.nodes.intake.Crew") as MockCrew:
        MockCrew.return_value.kickoff.return_value = MagicMock(__str__=lambda s: "output")
        result = intake(state)

    assert result["current_node"] == "intake"


def test_intake_appends_to_discussion_history():
    from graph.nodes.intake import intake
    state = make_graph_state(discussion_history=[{"role": "user", "content": "Hi"}])

    with patch("graph.nodes.intake.Crew") as MockCrew:
        MockCrew.return_value.kickoff.return_value = MagicMock(__str__=lambda s: "PM brief")
        result = intake(state)

    assert len(result["discussion_history"]) == 2
    assert result["discussion_history"][-1]["role"] == "pm"
    assert result["discussion_history"][-1]["content"] == "PM brief"


# ── discussion_loop ───────────────────────────────────────────────────────────

NO_DISAGREEMENT_OUTPUT = "Solid plan, here are my technical constraints."


def test_discussion_loop_writes_agent_outputs():
    from graph.nodes.discussion_loop import discussion_loop
    state = make_graph_state(agent_outputs={"pm": "PM brief here"})

    with patch("graph.nodes.discussion_loop.Crew") as MockCrew:
        MockCrew.return_value.kickoff.return_value = MagicMock(__str__=lambda s: "agent output")
        result = discussion_loop(state)

    # Contributors are engineer, marketing, finance (3 non-decider, non-intake agents)
    assert result["agent_outputs"]["engineer"] == "agent output"
    assert result["agent_outputs"]["marketing"] == "agent output"
    assert result["agent_outputs"]["finance"] == "agent output"
    # Intake output preserved
    assert result["agent_outputs"]["pm"] == "PM brief here"


def test_discussion_loop_detects_disagreement_keyword():
    from graph.nodes.discussion_loop import discussion_loop
    state = make_graph_state(agent_outputs={"pm": "PM brief"})

    call_count = 0
    def side_effect():
        nonlocal call_count
        call_count += 1
        m = MagicMock()
        m.__str__ = lambda s: "I disagree with PM on this point" if call_count == 1 else "Looks good"
        return m

    with patch("graph.nodes.discussion_loop.Crew") as MockCrew:
        MockCrew.return_value.kickoff.side_effect = side_effect
        result = discussion_loop(state)

    assert result["disagreement_detected"] is True


def test_discussion_loop_no_disagreement_when_no_markers():
    from graph.nodes.discussion_loop import discussion_loop
    state = make_graph_state(agent_outputs={"pm": "PM brief"})

    with patch("graph.nodes.discussion_loop.Crew") as MockCrew:
        MockCrew.return_value.kickoff.return_value = MagicMock(
            __str__=lambda s: NO_DISAGREEMENT_OUTPUT
        )
        result = discussion_loop(state)

    assert result["disagreement_detected"] is False


def test_discussion_loop_history_has_entries_for_all_rounds():
    from graph.nodes.discussion_loop import discussion_loop, DISCUSSION_ROUNDS
    from graph.state import get_contributors
    state = make_graph_state(agent_outputs={"pm": "PM brief"}, discussion_history=[])

    with patch("graph.nodes.discussion_loop.Crew") as MockCrew:
        MockCrew.return_value.kickoff.return_value = MagicMock(__str__=lambda s: "output")
        result = discussion_loop(state)

    contributors = get_contributors(state, exclude_intake=True)
    expected = len(contributors) * DISCUSSION_ROUNDS
    assert len(result["discussion_history"]) == expected
    roles = [m["role"] for m in result["discussion_history"]]
    for c in contributors:
        assert roles.count(c["role"]) == DISCUSSION_ROUNDS


# ── debate ────────────────────────────────────────────────────────────────────

def test_debate_produces_transcript_with_rounds():
    from graph.nodes.debate import debate
    from graph.state import get_contributors
    state = make_graph_state(
        agent_outputs={"pm": "PM brief", "engineer": "Eng output",
                       "marketing": "Mkt output", "finance": "Fin output"},
    )

    with patch("graph.nodes.debate.Crew") as MockCrew:
        MockCrew.return_value.kickoff.return_value = MagicMock(__str__=lambda s: "arg")
        result = debate(state)

    debaters = get_contributors(state, exclude_intake=False)
    # debaters × 2 rounds
    assert len(result["debate_transcript"]) == len(debaters) * 2


def test_debate_transcript_entries_have_required_keys():
    from graph.nodes.debate import debate
    state = make_graph_state(agent_outputs={"pm": "brief"})

    with patch("graph.nodes.debate.Crew") as MockCrew:
        MockCrew.return_value.kickoff.return_value = MagicMock(__str__=lambda s: "content")
        result = debate(state)

    for entry in result["debate_transcript"]:
        assert "round" in entry
        assert "role" in entry
        assert "content" in entry


def test_debate_sets_current_node():
    from graph.nodes.debate import debate
    state = make_graph_state()

    with patch("graph.nodes.debate.Crew") as MockCrew:
        MockCrew.return_value.kickoff.return_value = MagicMock(__str__=lambda s: "x")
        result = debate(state)

    assert result["current_node"] == "debate"


def test_debate_preserves_existing_transcript_entries():
    from graph.nodes.debate import debate
    from graph.state import get_contributors
    prior = [{"round": 0, "role": "pm", "content": "opening"}]
    state = make_graph_state(debate_transcript=prior)

    with patch("graph.nodes.debate.Crew") as MockCrew:
        MockCrew.return_value.kickoff.return_value = MagicMock(__str__=lambda s: "new arg")
        result = debate(state)

    debaters = get_contributors(state, exclude_intake=False)
    # prior 1 + debaters × 2 rounds
    assert len(result["debate_transcript"]) == 1 + len(debaters) * 2


# ── decider_summary ──────────────────────────────────────────────────────────

def test_decider_summary_writes_final_summary():
    from graph.nodes.decider_summary import decider_summary
    state = make_graph_state(
        agent_outputs={"pm": "PM brief", "engineer": "Eng output",
                       "marketing": "Mkt output", "finance": "Fin output"},
    )

    with patch("graph.nodes.decider_summary.Crew") as MockCrew:
        MockCrew.return_value.kickoff.return_value = MagicMock(
            __str__=lambda s: "DECISION: Go\nWHY: ...\nNEXT: Ship"
        )
        result = decider_summary(state)

    assert "DECISION" in result["final_summary"]


def test_decider_summary_sets_current_node():
    from graph.nodes.decider_summary import decider_summary
    state = make_graph_state()

    with patch("graph.nodes.decider_summary.Crew") as MockCrew:
        MockCrew.return_value.kickoff.return_value = MagicMock(__str__=lambda s: "DECISION: X")
        result = decider_summary(state)

    assert result["current_node"] == "decider_summary"


def test_decider_summary_includes_debate_transcript_in_context():
    """Decider task description must mention debate transcript when it exists."""
    from graph.nodes.decider_summary import decider_summary
    state = make_graph_state(
        debate_transcript=[{"round": 1, "role": "pm", "content": "my stance"}]
    )

    with patch("graph.nodes.decider_summary.Crew") as MockCrew:
        MockCrew.return_value.kickoff.return_value = MagicMock(__str__=lambda s: "DECISION: Y")
        with patch("graph.nodes.decider_summary.crewai.Task") as MockTask:
            MockTask.return_value = MagicMock()
            decider_summary(state)
            call_kwargs = MockTask.call_args[1]
            assert "my stance" in call_kwargs["description"]
