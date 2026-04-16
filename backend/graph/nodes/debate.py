# backend/graph/nodes/debate.py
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
from graph.state import GraphState, get_contributors

MAX_ROUNDS = 2


def debate_iter(state: GraphState):
    """
    Synchronous generator — yields (role, round_num, content, agent_name) per agent call.
    All non-decider agents debate in display_order.
    """
    debaters = get_contributors(state, exclude_intake=False)
    transcript = list(state.get("debate_transcript", []))
    outputs = state.get("agent_outputs", {})

    prior_outputs_text = "\n".join(
        f"{d['name']} ({d['role']}): {outputs.get(d['role'], '')}"
        for d in debaters
    )

    for round_num in range(1, MAX_ROUNDS + 1):
        for config in debaters:
            agent = build_agent(config["role"], config)

            transcript_text = "\n".join(
                f"Round {e['round']} [{e['role']}]: {e['content']}"
                for e in transcript
            )

            task = crewai.Task(
                description=(
                    f"{config['system_prompt']}\n\n"
                    f"--- DEBATE TOPIC ---\n{state['user_message']}\n\n"
                    f"--- PRIOR ANALYSIS ---\n{prior_outputs_text}\n\n"
                    f"--- DEBATE TRANSCRIPT SO FAR ---\n{transcript_text}\n\n"
                    f"Round {round_num}. Argue your position like a real person in a "
                    "heated Slack debate — short, punchy, confident. No headers, no lists. "
                    "1-2 sentences. Under 50 words. "
                    "If someone outargued you, just say: 'changing my mind — [new take].'"
                ),
                expected_output=(
                    "Short punchy argument, 1-2 sentences, under 50 words."
                ),
                agent=agent,
            )

            crew = Crew(agents=[agent], tasks=[task], verbose=False)
            response = str(crew.kickoff())

            transcript.append({"round": round_num, "role": config["role"], "content": response})

            yield config["role"], round_num, response, config["name"]


def debate(state: GraphState) -> dict:
    """
    Non-streaming wrapper — exhausts debate_iter and returns final state dict.
    """
    transcript = list(state.get("debate_transcript", []))

    for role, round_num, response, _agent_name in debate_iter(state):
        transcript.append({"round": round_num, "role": role, "content": response})

    return {
        "debate_transcript": transcript,
        "current_node": "debate",
    }
