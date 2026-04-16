# backend/agents/factory.py
try:
    import crewai
except ModuleNotFoundError:
    import types as _t
    _msg = "crewai not installed (requires Python <3.14 — use Docker with Python 3.13 in production)"
    class _Missing:
        def __init__(self, *a, **kw): raise RuntimeError(_msg)
    crewai = _t.SimpleNamespace(Agent=_Missing, Task=_Missing, Crew=_Missing, LLM=_Missing)  # type: ignore[assignment]

from config import settings


def build_agent(role: str, config: dict) -> "crewai.Agent":
    """
    Build a CrewAI Agent from a config dict loaded from the DB.

    config keys: id, role, name, description, personality, system_prompt
    The system_prompt is NOT passed here — it is injected into each Task.description
    by the node that runs this agent.
    """
    # CrewAI >=0.70 uses litellm under the hood. Pass an `crewai.LLM` instance
    # (or a model name string) rather than a langchain ChatOpenAI, which is no
    # longer accepted by Agent's pydantic validator.
    llm = crewai.LLM(
        model=settings.OPENAI_MODEL,
        temperature=0.7,
        api_key=settings.OPENAI_API_KEY,
    )
    return crewai.Agent(
        role=config["name"],
        goal=config["description"],
        backstory=config.get("personality") or "",
        llm=llm,
        verbose=False,
        allow_delegation=False,
    )
