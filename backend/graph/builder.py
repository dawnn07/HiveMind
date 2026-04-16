# backend/graph/builder.py
from langgraph.graph import StateGraph, END

from graph.conditions import check_disagreement
from graph.nodes.debate import debate
from graph.nodes.decider_summary import decider_summary
from graph.nodes.discussion_loop import discussion_loop
from graph.nodes.intake import intake
from graph.state import GraphState


def build_graph():
    """
    Build and compile the HiveMind LangGraph StateGraph.
    Call once at startup and reuse the returned compiled graph across requests.

    Topology:
        START → intake → discussion_loop → check_disagreement
            [True / mode=debate] → debate → decider_summary → END
            [False]              → decider_summary → END
    """
    graph = StateGraph(GraphState)

    graph.add_node("intake", intake)
    graph.add_node("discussion_loop", discussion_loop)
    graph.add_node("debate", debate)
    graph.add_node("decider_summary", decider_summary)

    graph.set_entry_point("intake")
    graph.add_edge("intake", "discussion_loop")

    graph.add_conditional_edges(
        "discussion_loop",
        check_disagreement,
        {
            "debate": "debate",
            "decider_summary": "decider_summary",
        },
    )

    graph.add_edge("debate", "decider_summary")
    graph.add_edge("decider_summary", END)

    return graph.compile()
