# backend/graph/nodes/intake.py
try:
    import crewai
    from crewai import Crew
except ModuleNotFoundError:
    import types as _t
    _msg = "crewai not installed (requires Python <3.14 — use Docker with Python 3.13 in production)"
    class _Missing:
        def __init__(self, *a, **kw): raise RuntimeError(_msg)
    crewai = _t.SimpleNamespace(Task=_Missing, Agent=_Missing, Crew=_Missing)  # type: ignore[assignment]
    Crew = _Missing  # type: ignore[assignment,misc]

from agents.factory import build_agent
from graph.state import GraphState, get_contributors, get_intake_agent


def intake(state: GraphState) -> dict:
    """
    First non-decider agent opens the conversation thread with a framing brief.
    Ends with one direct @mention question per contributor (by name).
    """
    config = get_intake_agent(state)
    contributors = get_contributors(state, exclude_intake=True)

    if contributors:
        mention_lines = "\n".join(
            f"@{c['name']}: [short question]" for c in contributors
        )
        names_csv = ", ".join(f"@{c['name']}" for c in contributors)
        ask_clause = (
            f"Write 1-2 sentences framing the problem, then ask each teammate "
            f"({names_csv}) ONE short question (under 15 words each). "
            "Total response under 80 words.\n\n"
            f"Format the questions like:\n{mention_lines}"
        )
        expected = (
            f"1-2 casual sentences then one short @-mention question per teammate "
            f"({names_csv}). Under 80 words total."
        )
    else:
        ask_clause = (
            "Write 2-3 casual sentences framing the problem and your initial take. "
            "Under 80 words. No headers, no bullets."
        )
        expected = "2-3 casual framing sentences, under 80 words."

    agent = build_agent(config["role"], config)

    history_text = "\n".join(
        f"[{m.get('role', 'user')}]: {m['content']}"
        for m in state["discussion_history"][-20:]
    )

    task = crewai.Task(
        description=(
            f"{config['system_prompt']}\n\n"
            f"--- CONVERSATION HISTORY ---\n{history_text}\n\n"
            f"--- USER REQUEST ---\n{state['user_message']}\n\n"
            "Open a quick team chat. Talk like a real teammate on Slack — casual, short, "
            "no corporate jargon, no bullet lists, no headers.\n\n"
            f"{ask_clause}"
        ),
        expected_output=expected,
        agent=agent,
    )

    crew = Crew(agents=[agent], tasks=[task], verbose=False)
    output = str(crew.kickoff())

    new_history = state["discussion_history"] + [
        {"role": config["role"], "content": output}
    ]
    new_outputs = {**state.get("agent_outputs", {}), config["role"]: output}

    return {
        "agent_outputs": new_outputs,
        "discussion_history": new_history,
        "current_node": "intake",
    }
