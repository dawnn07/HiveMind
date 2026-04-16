# backend/graph/state.py
from typing import TypedDict


class GraphState(TypedDict):
    conversation_id: str
    team_id: str
    user_message: str
    mode: str                       # "discuss" | "debate"

    # Ordered by display_order ASC. Each entry has:
    #   id, role, name, description, personality, system_prompt, is_decider
    agents_config: list[dict]

    # Conversation history (last 20 DB messages, accumulates during run)
    discussion_history: list[dict]

    # Map role -> latest discussion output (used by debate + summary nodes)
    agent_outputs: dict[str, str]

    disagreement_detected: bool
    debate_transcript: list[dict]
    final_summary: str
    current_node: str


# ---------- helpers used by graph nodes ----------

def get_decider(state: GraphState) -> dict:
    """Return the agent flagged is_decider, or the last agent in order as fallback."""
    for a in state["agents_config"]:
        if a.get("is_decider"):
            return a
    return state["agents_config"][-1]


def get_intake_agent(state: GraphState) -> dict:
    """First non-decider in display_order — opens the conversation with a framing brief."""
    for a in state["agents_config"]:
        if not a.get("is_decider"):
            return a
    # Pathological: only one agent and it's the decider
    return state["agents_config"][0]


def get_contributors(state: GraphState, exclude_intake: bool = False) -> list[dict]:
    """
    All non-decider agents, in display_order. If `exclude_intake` is True,
    also skips the intake agent (used in discussion rounds, where the intake
    has already spoken in its own opening turn).
    """
    intake_id = get_intake_agent(state)["id"] if exclude_intake else None
    return [
        a
        for a in state["agents_config"]
        if not a.get("is_decider") and a["id"] != intake_id
    ]
