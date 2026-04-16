# backend/tests/test_factory.py
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, patch


# Fake crewai.Agent class that stores constructor kwargs as attributes
class _FakeAgent:
    def __init__(self, role, goal, backstory, llm, verbose=False, allow_delegation=False):
        self.role = role
        self.goal = goal
        self.backstory = backstory
        self.llm = llm
        self.verbose = verbose
        self.allow_delegation = allow_delegation


class _FakeLLM:
    def __init__(self, model="", temperature=0.7, api_key=""):
        self.model = model

_fake_crewai = SimpleNamespace(Agent=_FakeAgent, LLM=_FakeLLM)

AGENT_CONFIG = {
    "id": "agent-pm-uuid",
    "role": "pm",
    "name": "PM-AI",
    "description": "Product Manager — frames problems",
    "personality": "Direct and strategic",
    "system_prompt": "You are PM-AI...",
}


def _import_build_agent():
    """Import build_agent with crewai + langchain_openai mocked."""
    # Evict cached module to ensure fresh import under mock
    sys.modules.pop("agents.factory", None)
    with patch.dict(sys.modules, {"crewai": _fake_crewai, "langchain_openai": MagicMock()}):
        from agents import factory as _factory
        # Keep module alive by re-patching sys.modules for the duration
        return _factory


def test_build_agent_sets_role_from_name():
    sys.modules.pop("agents.factory", None)
    with patch.dict(sys.modules, {"crewai": _fake_crewai, "langchain_openai": MagicMock()}):
        from agents.factory import build_agent
        agent = build_agent("pm", AGENT_CONFIG)
    assert agent.role == "PM-AI"


def test_build_agent_sets_goal_from_description():
    sys.modules.pop("agents.factory", None)
    with patch.dict(sys.modules, {"crewai": _fake_crewai, "langchain_openai": MagicMock()}):
        from agents.factory import build_agent
        agent = build_agent("pm", AGENT_CONFIG)
    assert agent.goal == "Product Manager — frames problems"


def test_build_agent_sets_backstory_from_personality():
    sys.modules.pop("agents.factory", None)
    with patch.dict(sys.modules, {"crewai": _fake_crewai, "langchain_openai": MagicMock()}):
        from agents.factory import build_agent
        agent = build_agent("pm", AGENT_CONFIG)
    assert agent.backstory == "Direct and strategic"


def test_build_agent_empty_personality_uses_empty_string():
    sys.modules.pop("agents.factory", None)
    config = {**AGENT_CONFIG, "personality": None}
    with patch.dict(sys.modules, {"crewai": _fake_crewai, "langchain_openai": MagicMock()}):
        from agents.factory import build_agent
        agent = build_agent("pm", config)
    assert agent.backstory == ""
