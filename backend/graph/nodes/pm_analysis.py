# backend/graph/nodes/pm_analysis.py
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
from graph.state import GraphState


def pm_analysis(state: GraphState) -> dict:
    """
    PM Agent opens the conversation thread with a structured brief.
    Must end with direct @mention questions to each contributor by name.
    """
    config = next(a for a in state["agents_config"] if a["role"] == "pm")

    # Build name map from agents_config so @mentions match real names
    names = {a["role"]: a["name"] for a in state["agents_config"]}
    eng = names.get("engineer", "Engineer-AI")
    mkt = names.get("marketing", "Marketing-AI")
    fin = names.get("finance", "Finance-AI")

    agent = build_agent("pm", config)

    history_text = "\n".join(
        f"[{m.get('role', 'user')}]: {m['content']}"
        for m in state["discussion_history"][-20:]
    )

    task = crewai.Task(
        description=(
            f"{config['system_prompt']}\n\n"
            f"--- CONVERSATION HISTORY ---\n{history_text}\n\n"
            f"--- USER REQUEST ---\n{state['user_message']}\n\n"
            "Open a quick team chat. Talk like a real PM on Slack — casual, short, "
            "no corporate jargon, no bullet lists, no headers.\n\n"
            "Write 1-2 sentences framing the problem, then ask each teammate ONE short "
            "question (under 15 words each). Total response under 80 words.\n\n"
            f"Format the three questions like this:\n"
            f"@{eng}: [short question]\n"
            f"@{mkt}: [short question]\n"
            f"@{fin}: [short question]"
        ),
        expected_output=(
            "1-2 casual sentences, then three short @mention questions "
            f"(one each to @{eng}, @{mkt}, @{fin}). Under 80 words total."
        ),
        agent=agent,
    )

    crew = Crew(agents=[agent], tasks=[task], verbose=False)
    output = str(crew.kickoff())

    updated_history = state["discussion_history"] + [{"role": "pm", "content": output}]

    return {
        "pm_output": output,
        "discussion_history": updated_history,
        "current_node": "pm_analysis",
    }
