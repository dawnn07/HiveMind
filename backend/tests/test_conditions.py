# backend/tests/test_conditions.py
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from tests.conftest import make_graph_state


def test_routes_to_debate_when_disagreement_detected():
    from graph.conditions import check_disagreement
    state = make_graph_state(disagreement_detected=True)
    assert check_disagreement(state) == "debate"


def test_routes_to_decider_when_no_disagreement_and_discuss_mode():
    from graph.conditions import check_disagreement
    state = make_graph_state(disagreement_detected=False, mode="discuss")
    assert check_disagreement(state) == "decider_summary"


def test_routes_to_debate_when_mode_is_debate_regardless_of_flag():
    from graph.conditions import check_disagreement
    state = make_graph_state(disagreement_detected=False, mode="debate")
    assert check_disagreement(state) == "debate"


def test_routes_to_debate_when_both_flag_and_debate_mode():
    from graph.conditions import check_disagreement
    state = make_graph_state(disagreement_detected=True, mode="debate")
    assert check_disagreement(state) == "debate"
