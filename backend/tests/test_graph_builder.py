# backend/tests/test_graph_builder.py
from unittest.mock import patch, MagicMock


def test_build_graph_returns_compiled_graph():
    from graph.builder import build_graph
    graph = build_graph()
    assert graph is not None


def test_compiled_graph_has_invoke_method():
    from graph.builder import build_graph
    graph = build_graph()
    assert callable(getattr(graph, "invoke", None))


def test_compiled_graph_runs_with_mocked_nodes():
    """Verify the graph compiles and routes correctly with all nodes mocked."""
    from tests.conftest import make_graph_state

    with (
        patch("graph.nodes.intake.Crew") as MockIntake,
        patch("graph.nodes.discussion_loop.Crew") as MockDisc,
        patch("graph.nodes.decider_summary.Crew") as MockDecider,
        patch("agents.factory.crewai.LLM"),
    ):
        MockIntake.return_value.kickoff.return_value = MagicMock(__str__=lambda s: "PM brief")
        MockDisc.return_value.kickoff.return_value = MagicMock(__str__=lambda s: "output")
        MockDecider.return_value.kickoff.return_value = MagicMock(__str__=lambda s: "DECISION: go")

        from graph.builder import build_graph
        graph = build_graph()
        state = make_graph_state()
        result = graph.invoke(state)

    assert result["final_summary"] == "DECISION: go"
    assert result["current_node"] == "decider_summary"
