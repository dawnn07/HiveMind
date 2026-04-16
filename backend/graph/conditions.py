# backend/graph/conditions.py
from graph.state import GraphState


def check_disagreement(state: GraphState) -> str:
    """
    Conditional edge after discussion_loop.
    Routes to 'debate' if disagreement was detected OR if mode is 'debate'.
    Routes to 'ceo_summary' otherwise.
    """
    if state["disagreement_detected"] or state["mode"] == "debate":
        return "debate"
    return "decider_summary"
