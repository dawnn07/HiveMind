# backend/graph/nodes/ceo_summary.py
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


def ceo_summary(state: GraphState) -> dict:
    """
    CEO reads the full graph state and issues a final decision.
    Output format: DECISION / RATIONALE / NEXT STEPS (enforced by system prompt).
    """
    config = next(a for a in state["agents_config"] if a["role"] == "ceo")
    agent = build_agent("ceo", config)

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
            f"--- PM BRIEF ---\n{state.get('pm_output', '')}\n\n"
            f"--- ENGINEER ---\n{state.get('engineer_output', '')}\n\n"
            f"--- MARKETING ---\n{state.get('marketing_output', '')}\n\n"
            f"--- FINANCE ---\n{state.get('finance_output', '')}"
            f"{debate_section}\n\n"
            "Make the call. Talk like a real CEO wrapping a quick meeting — "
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
        "ceo_summary": output,
        "current_node": "ceo_summary",
    }
