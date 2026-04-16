# backend/tests/conftest.py
import sys
import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from sqlalchemy.ext.asyncio import AsyncSession


# ── crewai stub for Python 3.14 (crewai requires Python <3.14) ───────────────
# Installed once at import time so all node modules can `import crewai` safely.
if "crewai" not in sys.modules:

    class _Agent:
        def __init__(self, role="", goal="", backstory="", llm=None, verbose=False, allow_delegation=False):
            self.role = role
            self.goal = goal
            self.backstory = backstory
            self.llm = llm
            self.verbose = verbose
            self.allow_delegation = allow_delegation

    class _Task:
        def __init__(self, description="", expected_output="", agent=None):
            self.description = description
            self.expected_output = expected_output
            self.agent = agent

    class _Crew:
        def __init__(self, agents=None, tasks=None, verbose=False):
            self.agents = agents
            self.tasks = tasks

        def kickoff(self):
            return MagicMock(__str__=lambda s: "mock crewai output")

    class _LLM:
        def __init__(self, model="", temperature=0.7, api_key=""):
            self.model = model
            self.temperature = temperature
            self.api_key = api_key

    sys.modules["crewai"] = SimpleNamespace(Agent=_Agent, Task=_Task, Crew=_Crew, LLM=_LLM)

# ── langchain_openai stub ─────────────────────────────────────────────────────
if "langchain_openai" not in sys.modules:
    sys.modules["langchain_openai"] = SimpleNamespace(ChatOpenAI=MagicMock)


@pytest.fixture
def mock_db():
    """Async SQLAlchemy session mock for unit tests."""
    session = AsyncMock(spec=AsyncSession)
    # Use a plain MagicMock as return_value so that methods like
    # scalar_one_or_none() and scalars() are synchronous (not coroutines).
    # This is required for Python 3.14 where AsyncMock.return_value is
    # automatically another AsyncMock.
    execute_result = MagicMock()
    session.execute = AsyncMock(return_value=execute_result)
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.close = AsyncMock()
    return session


def make_graph_state(**overrides) -> dict:
    """Factory for a minimal valid GraphState dict."""
    defaults = {
        "conversation_id": "conv-uuid-1",
        "team_id": "team-uuid-1",
        "user_message": "Build a SaaS idea",
        "mode": "discuss",
        "agents_config": [
            {
                "id": "agent-pm",
                "role": "pm",
                "name": "PM-AI",
                "description": "Product Manager",
                "personality": "Direct and strategic",
                "system_prompt": "You are PM-AI...",
                "display_order": 0,
                "is_decider": False,
            },
            {
                "id": "agent-eng",
                "role": "engineer",
                "name": "Engineer-AI",
                "description": "Senior Engineer",
                "personality": "Blunt and precise",
                "system_prompt": "You are Engineer-AI...",
                "display_order": 1,
                "is_decider": False,
            },
            {
                "id": "agent-mkt",
                "role": "marketing",
                "name": "Marketing-AI",
                "description": "Growth Marketer",
                "personality": "Data-driven",
                "system_prompt": "You are Marketing-AI...",
                "display_order": 2,
                "is_decider": False,
            },
            {
                "id": "agent-fin",
                "role": "finance",
                "name": "Finance-AI",
                "description": "Financial Analyst",
                "personality": "Numbers-first",
                "system_prompt": "You are Finance-AI...",
                "display_order": 3,
                "is_decider": False,
            },
            {
                "id": "agent-ceo",
                "role": "ceo",
                "name": "CEO-AI",
                "description": "Chief Executive",
                "personality": "Decisive",
                "system_prompt": "You are CEO-AI...",
                "display_order": 4,
                "is_decider": True,
            },
        ],
        "discussion_history": [],
        "agent_outputs": {},
        "disagreement_detected": False,
        "debate_transcript": [],
        "final_summary": "",
        "current_node": "",
    }
    return {**defaults, **overrides}
