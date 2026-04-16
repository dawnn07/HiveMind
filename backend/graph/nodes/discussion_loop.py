# backend/graph/nodes/discussion_loop.py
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

DISAGREEMENT_MARKERS = [
    "i disagree",
    "counter:",
    "that assumption",
    "push back",
    "pushback",
    "wrong",
]

DISCUSSION_ROUNDS = 2


def _build_thread_text(history: list[dict]) -> str:
    """Format discussion history as a readable conversation thread."""
    return "\n".join(
        f"[{m.get('role', 'user').upper()}]: {m['content']}"
        for m in history[-30:]
    )


def discussion_loop_iter(state: GraphState):
    """
    Synchronous generator — yields (role, round_num, content, agent_name) per agent call.
    Iterates non-decider, non-intake agents in display_order.
    Caller is responsible for state accumulation.
    """
    intake = get_intake_agent(state)
    contributors = get_contributors(state, exclude_intake=True)
    history = list(state["discussion_history"])

    for round_num in range(1, DISCUSSION_ROUNDS + 1):
        for config in contributors:
            agent = build_agent(config["role"], config)
            thread_text = _build_thread_text(history)

            if round_num == 1:
                intake_name = intake["name"]
                task_description = (
                    f"{config['system_prompt']}\n\n"
                    f"--- CHAT THREAD ---\n{thread_text}\n\n"
                    f"--- TOPIC ---\n{state['user_message']}\n\n"
                    f"{intake_name} just asked you something. Reply like a normal person "
                    "on a Slack team chat. Short, direct, casual. No headers, no bullet "
                    "lists, no corporate speak.\n\n"
                    "2-3 sentences max. Under 60 words. Start with @-mention of who "
                    "you're replying to.\n\n"
                    f"Example: '@{intake_name}: honestly I think [quick take]. [one reason].'"
                )
                expected_output = (
                    f"Casual Slack-style reply, 2-3 sentences, under 60 words, starts with @{intake_name}."
                )
            else:
                other_names = [c["name"] for c in contributors if c["id"] != config["id"]]
                if not other_names:
                    other_names = [intake["name"]]
                examples = "\n".join(
                    f"'@{n}: disagree — [one reason].'" for n in other_names[:2]
                )
                task_description = (
                    f"{config['system_prompt']}\n\n"
                    f"--- CHAT THREAD ---\n{thread_text}\n\n"
                    "Round 2 — react to what one teammate above said. Pick ONE "
                    "specific point from their message and agree, disagree, or build on it. "
                    "Talk like a normal person in a Slack chat — short, casual, direct.\n\n"
                    "Rules: 1-2 sentences max. Under 50 words. Start with @mention. "
                    "Do NOT repeat your Round 1 points. No lists, no headers.\n\n"
                    f"Examples:\n{examples}"
                )
                expected_output = (
                    "1-2 sentence reaction, under 50 words, starts with @-mention of a teammate."
                )

            task = crewai.Task(
                description=task_description,
                expected_output=expected_output,
                agent=agent,
            )

            crew = Crew(agents=[agent], tasks=[task], verbose=False)
            response = str(crew.kickoff())

            history.append({"role": config["role"], "content": response})

            yield config["role"], round_num, response, config["name"]


def discussion_loop(state: GraphState) -> dict:
    """
    Non-streaming wrapper — exhausts discussion_loop_iter and returns final state dict.
    """
    new_outputs = dict(state.get("agent_outputs", {}))
    history = list(state["discussion_history"])
    disagreement_detected = bool(state.get("disagreement_detected"))

    for role, _round_num, response, _agent_name in discussion_loop_iter(state):
        new_outputs[role] = response  # latest round wins per role
        history.append({"role": role, "content": response})

        if not disagreement_detected:
            if any(marker in response.lower() for marker in DISAGREEMENT_MARKERS):
                disagreement_detected = True

    return {
        "agent_outputs": new_outputs,
        "discussion_history": history,
        "disagreement_detected": disagreement_detected,
        "current_node": "discussion_loop",
    }
