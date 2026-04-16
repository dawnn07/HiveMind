# backend/graph/nodes/decider_summary.py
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
from graph.state import GraphState, get_decider


def decider_summary(state: GraphState) -> dict:
    """
    Decider agent reads the full graph state and issues a final decision.
    Output format: DECISION / WHY / NEXT (enforced by system prompt).
    """
    config = get_decider(state)
    agent = build_agent(config["role"], config)

    outputs = state.get("agent_outputs", {})
    sections = []
    for a in state["agents_config"]:
        if a["id"] == config["id"]:
            continue
        content = outputs.get(a["role"], "")
        if content:
            label = f"{a['name']} ({a['role']})".upper()
            sections.append(f"--- {label} ---\n{content}")
    sections_text = "\n\n".join(sections)

    debate_section = ""
    if state.get("debate_transcript"):
        debate_lines = "\n".join(
            f"Round {e['round']} [{e['role']}]: {e['content']}"
            for e in state["debate_transcript"]
        )
        debate_section = f"\n\n--- DEBATE TRANSCRIPT ---\n{debate_lines}"

    task = crewai.Task(
        description=(
            f"{config['system_prompt']}\n\n"
            f"--- USER REQUEST ---\n{state['user_message']}\n\n"
            f"{sections_text}"
            f"{debate_section}\n\n"
            "Make the call. Talk like a real decision-maker wrapping a quick meeting — "
            "direct, confident, no hedging, no corporate filler.\n\n"
            "Keep it SHORT. Under 80 words total. Format:\n"
            "DECISION: [one line]\n"
            "WHY: [one sentence referencing the team]\n"
            "NEXT: [one short action]"
        ),
        expected_output=(
            "DECISION, WHY, NEXT — under 80 words total, plain direct language."
        ),
        agent=agent,
    )

    crew = Crew(agents=[agent], tasks=[task], verbose=False)
    output = str(crew.kickoff())

    return {
        "final_summary": output,
        "current_node": "decider_summary",
    }
