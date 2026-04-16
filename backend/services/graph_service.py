# backend/services/graph_service.py
import asyncio
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from graph.state import get_decider, get_intake_agent
from models.agent import Agent
from models.team import Team
from services.conversation_service import (
    get_graph_state_by_run_id,
    get_history,
    save_graph_state,
    save_message,
    upsert_conversation,
)


class GraphService:
    def __init__(self, graph):
        """
        graph: compiled LangGraph StateGraph (from graph.builder.build_graph()).
        Injected so it can be mocked in tests.
        """
        self._graph = graph

    @staticmethod
    async def _resolve_team_from_channel(
        db: AsyncSession, channel_id: str, explicit_team_id: str | None
    ) -> uuid.UUID:
        """
        Enforce the 'channel must be bound to a team' rule.

        If `explicit_team_id` is provided, it must match the channel's active
        binding (if any). If no binding exists, we raise a clear 400 asking
        the user to link a team via the web app.
        """
        from models.conversation import Conversation

        result = await db.execute(
            select(Conversation).where(
                Conversation.channel_id == channel_id,
                Conversation.status == "active",
            )
        )
        conv = result.scalar_one_or_none()

        if conv is None:
            raise HTTPException(
                status_code=400,
                detail=(
                    "This channel isn't linked to a HiveMind team. "
                    "Open the web app and bind a team to this channel first."
                ),
            )

        if explicit_team_id:
            try:
                explicit_uuid = uuid.UUID(explicit_team_id)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid team_id")
            if explicit_uuid != conv.team_id:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Channel is bound to a different team ({conv.team_id}). "
                        "Unbind it from the web app first."
                    ),
                )

        return conv.team_id

    async def run(
        self,
        db: AsyncSession,
        message: str,
        channel_id: str,
        mode: str,
        team_id: str | None = None,
    ) -> dict:
        """
        Full graph execution flow:
        1. Resolve team from channel binding (required — fails if unbound)
        2. Upsert conversation + save user message
        3. Load history + agent configs
        4. Invoke LangGraph (sync, wrapped in asyncio.to_thread)
        5. Persist agent messages + graph state
        6. Return ordered responses
        """
        # 1. Resolve team via channel binding
        team_uuid = await self._resolve_team_from_channel(db, channel_id, team_id)
        result = await db.execute(select(Team).where(Team.id == team_uuid))
        team = result.scalar_one_or_none()
        if not team:
            raise HTTPException(status_code=404, detail=f"Team {team_uuid} not found")
        team_id = str(team_uuid)

        # 2. Upsert conversation + save user message
        conv = await upsert_conversation(db, channel_id, team_uuid)
        await save_message(
            db=db,
            conversation_id=conv.id,
            content=message,
            sender_type="user",
            metadata={"mode": mode},
        )

        # 3. Load history + agent configs (ordered by display_order ASC)
        history = await get_history(db, conv.id, limit=20)
        agents_config = await self._load_agents_config(db, team_uuid)

        # 4. Build initial state + invoke graph (sync → thread)
        run_id = str(uuid.uuid4())
        initial_state = {
            "conversation_id": str(conv.id),
            "team_id": team_id,
            "user_message": message,
            "mode": mode,
            "agents_config": agents_config,
            "discussion_history": history,
            "agent_outputs": {},
            "disagreement_detected": False,
            "debate_transcript": [],
            "final_summary": "",
            "current_node": "",
        }
        final_state = await asyncio.to_thread(self._graph.invoke, initial_state)

        # 5. Persist agent messages
        agents_by_role = {a["role"]: a for a in agents_config}
        ordered_outputs = self._extract_ordered_outputs(final_state, agents_config)
        for item in ordered_outputs:
            agent_config = agents_by_role.get(item["role"])
            await save_message(
                db=db,
                conversation_id=conv.id,
                content=item["content"],
                sender_type="agent",
                agent_id=uuid.UUID(agent_config["id"]) if agent_config else None,
                metadata={
                    "graph_node": item["node"],
                    "role": item["role"],
                    "agent_name": item["agent"],
                },
            )

        # Persist graph state
        await save_graph_state(
            db=db,
            conversation_id=conv.id,
            run_id=run_id,
            graph_type=mode,
            state_snapshot=dict(final_state),
            current_node=final_state.get("current_node", "decider_summary"),
            disagreement_detected=bool(final_state.get("disagreement_detected")),
            phase="complete",
        )
        await db.commit()

        return {
            "graph_run_id": run_id,
            "conversation_id": str(conv.id),
            "mode": mode,
            "graph_phase": "complete",
            "disagreement_triggered": bool(final_state.get("disagreement_detected")),
            "responses": ordered_outputs,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def summarize(self, db: AsyncSession, conversation_id: str) -> dict:
        """
        Run decider_summary node in isolation for an existing conversation.
        Loads history, builds minimal state, calls node directly (no full graph).
        """
        from graph.nodes.decider_summary import decider_summary as decider_node
        from models.conversation import Conversation

        conv_uuid = uuid.UUID(conversation_id)
        result = await db.execute(select(Conversation).where(Conversation.id == conv_uuid))
        conv = result.scalar_one_or_none()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")

        history = await get_history(db, conv_uuid, limit=50)
        agents_config = await self._load_agents_config(db, conv.team_id)
        if not agents_config:
            raise HTTPException(status_code=400, detail="Team has no active agents")

        state = {
            "conversation_id": conversation_id,
            "team_id": str(conv.team_id),
            "user_message": "",
            "mode": "summarize",
            "agents_config": agents_config,
            "discussion_history": history,
            "agent_outputs": {},
            "disagreement_detected": False,
            "debate_transcript": [],
            "final_summary": "",
            "current_node": "",
        }
        result_state = await asyncio.to_thread(decider_node, state)
        summary = result_state.get("final_summary", "")

        decider_config = get_decider(state)
        return {
            "summary": summary,
            "generated_by": decider_config.get("name", "Decider"),
            "graph_node": "decider_summary",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def ask(
        self,
        db: AsyncSession,
        message: str,
        channel_id: str,
        role: str,
        team_id: str | None = None,
    ) -> dict:
        """
        Run a single agent against a message — no graph, no discussion.
        Used for /ask <agent> <question>. Persists the exchange to the conversation.
        """
        from agents.factory import build_agent

        try:
            import crewai
            from crewai import Crew
        except ModuleNotFoundError:
            raise HTTPException(status_code=500, detail="crewai not available")

        team_uuid = await self._resolve_team_from_channel(db, channel_id, team_id)
        team_result = await db.execute(select(Team).where(Team.id == team_uuid))
        if not team_result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail=f"Team {team_uuid} not found")

        agents_result = await db.execute(
            select(Agent).where(
                Agent.team_id == team_uuid,
                Agent.role == role,
                Agent.is_active == True,  # noqa: E712
            )
        )
        db_agent = agents_result.scalar_one_or_none()
        if not db_agent:
            raise HTTPException(status_code=404, detail=f"No '{role}' agent in team")

        config = {
            "id": str(db_agent.id),
            "role": db_agent.role,
            "name": db_agent.name,
            "description": db_agent.description,
            "personality": db_agent.personality or "",
            "system_prompt": db_agent.system_prompt or "",
        }

        conv = await upsert_conversation(db, channel_id, team_uuid)
        await save_message(
            db=db,
            conversation_id=conv.id,
            content=message,
            sender_type="user",
            metadata={"mode": "ask", "role": role},
        )
        history = await get_history(db, conv.id, limit=10)
        history_text = "\n".join(
            f"[{m.get('role','user')}]: {m.get('content','')}" for m in history[-10:]
        )

        def _run() -> str:
            agent = build_agent(role, config)
            task = crewai.Task(
                description=(
                    f"{config['system_prompt']}\n\n"
                    f"--- RECENT CHAT ---\n{history_text}\n\n"
                    f"--- QUESTION ---\n{message}\n\n"
                    "Reply like a person on Slack — short, direct, casual. "
                    "2-3 sentences, under 80 words. No headers or bullet lists."
                ),
                expected_output="Short casual reply, under 80 words.",
                agent=agent,
            )
            crew = Crew(agents=[agent], tasks=[task], verbose=False)
            return str(crew.kickoff())

        response = await asyncio.to_thread(_run)

        await save_message(
            db=db,
            conversation_id=conv.id,
            content=response,
            sender_type="agent",
            agent_id=db_agent.id,
            metadata={"graph_node": "ask", "role": role, "agent_name": config["name"]},
        )
        await db.commit()

        return {
            "role": role,
            "agent": config["name"],
            "content": response,
            "conversation_id": str(conv.id),
            "node": "ask",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    @staticmethod
    async def _iter_in_thread(iter_func, state):
        """
        Async generator that runs a sync generator in a thread pool.
        Bridges blocking Crew.kickoff() calls to the async event loop via a Queue.
        Each yielded item is a tuple from the underlying sync generator.
        """
        queue: asyncio.Queue = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def _worker():
            try:
                for item in iter_func(state):
                    loop.call_soon_threadsafe(queue.put_nowait, item)
            except Exception as exc:
                loop.call_soon_threadsafe(queue.put_nowait, ("__error__", exc))
            finally:
                loop.call_soon_threadsafe(queue.put_nowait, None)

        loop.run_in_executor(None, _worker)

        while True:
            item = await queue.get()
            if item is None:
                break
            if isinstance(item, tuple) and len(item) == 2 and item[0] == "__error__":
                raise item[1]
            yield item

    async def stream(
        self,
        db: AsyncSession,
        message: str,
        channel_id: str,
        mode: str,
        team_id: str | None = None,
    ):
        """
        Async generator — yields SSE event dicts as each agent finishes.
        Runs intake → discussion_loop_iter → (debate_iter if triggered) → decider_summary.
        Each agent response is yielded immediately; DB writes happen at the end.
        """
        from graph.nodes.debate import debate_iter
        from graph.nodes.decider_summary import decider_summary as decider_node
        from graph.nodes.discussion_loop import (
            DISAGREEMENT_MARKERS,
            discussion_loop_iter,
        )
        from graph.nodes.intake import intake as intake_node

        # 1. Resolve team via channel binding
        team_uuid = await self._resolve_team_from_channel(db, channel_id, team_id)
        result = await db.execute(select(Team).where(Team.id == team_uuid))
        team = result.scalar_one_or_none()
        if not team:
            raise HTTPException(status_code=404, detail=f"Team {team_uuid} not found")
        team_id = str(team_uuid)

        # 2. Upsert conversation + save user message
        conv = await upsert_conversation(db, channel_id, team_uuid)
        await save_message(
            db=db,
            conversation_id=conv.id,
            content=message,
            sender_type="user",
            metadata={"mode": mode},
        )

        # 3. Load history + agent configs (ordered by display_order ASC)
        history = await get_history(db, conv.id, limit=20)
        agents_config = await self._load_agents_config(db, team_uuid)
        if not agents_config:
            raise HTTPException(status_code=400, detail="Team has no active agents")

        run_id = str(uuid.uuid4())
        state: dict = {
            "conversation_id": str(conv.id),
            "team_id": team_id,
            "user_message": message,
            "mode": mode,
            "agents_config": agents_config,
            "discussion_history": history,
            "agent_outputs": {},
            "disagreement_detected": False,
            "debate_transcript": [],
            "final_summary": "",
            "current_node": "",
        }

        agents_by_role = {a["role"]: a for a in agents_config}
        intake_config = get_intake_agent(state)
        decider_config = get_decider(state)
        messages_to_save: list[tuple[str, str, str]] = []
        seq = 0

        def _event(node: str, role: str, content: str, round_num=None, agent_name=None) -> dict:
            nonlocal seq
            seq += 1
            a = agents_by_role.get(role, {})
            ev: dict = {
                "event": "agent",
                "run_id": run_id,
                "node": node,
                "role": role,
                "agent": agent_name or a.get("name", role),
                "content": content,
                "seq": seq,
            }
            if round_num is not None:
                ev["round"] = round_num
            return ev

        # 4. intake
        intake_result = await asyncio.to_thread(intake_node, state)
        state.update(intake_result)
        intake_content = state["agent_outputs"].get(intake_config["role"], "")
        yield _event("intake", intake_config["role"], intake_content, agent_name=intake_config["name"])
        messages_to_save.append(("intake", intake_config["role"], intake_content))

        # 5. discussion_loop — streaming
        discussion_history = list(state["discussion_history"])
        agent_outputs = dict(state.get("agent_outputs", {}))
        disagreement_detected = False

        async for role, round_num, response, agent_name in self._iter_in_thread(
            discussion_loop_iter, state
        ):
            agent_outputs[role] = response
            discussion_history.append({"role": role, "content": response})
            if not disagreement_detected and any(
                m in response.lower() for m in DISAGREEMENT_MARKERS
            ):
                disagreement_detected = True
            yield _event("discussion_loop", role, response, round_num=round_num, agent_name=agent_name)
            messages_to_save.append(("discussion_loop", role, response))

        state["agent_outputs"] = agent_outputs
        state["discussion_history"] = discussion_history
        state["disagreement_detected"] = disagreement_detected

        # 6. debate — streaming (if triggered)
        if disagreement_detected or mode == "debate":
            debate_transcript: list[dict] = []
            async for role, round_num, response, agent_name in self._iter_in_thread(
                debate_iter, state
            ):
                debate_transcript.append({"round": round_num, "role": role, "content": response})
                yield _event("debate", role, response, round_num=round_num, agent_name=agent_name)
                messages_to_save.append(("debate", role, response))
            state["debate_transcript"] = debate_transcript

        # 7. decider_summary
        decider_result = await asyncio.to_thread(decider_node, state)
        decider_content = decider_result.get("final_summary", "")
        yield _event(
            "decider_summary",
            decider_config["role"],
            decider_content,
            agent_name=decider_config["name"],
        )
        messages_to_save.append(("decider_summary", decider_config["role"], decider_content))

        # 8. Persist agent messages
        for node, role, content in messages_to_save:
            agent_config = agents_by_role.get(role)
            await save_message(
                db=db,
                conversation_id=conv.id,
                content=content,
                sender_type="agent",
                agent_id=uuid.UUID(agent_config["id"]) if agent_config else None,
                metadata={
                    "graph_node": node,
                    "role": role,
                    "agent_name": agents_by_role.get(role, {}).get("name", role),
                },
            )

        await save_graph_state(
            db=db,
            conversation_id=conv.id,
            run_id=run_id,
            graph_type=mode,
            state_snapshot={**state, "final_summary": decider_content, "current_node": "decider_summary"},
            current_node="decider_summary",
            disagreement_detected=bool(disagreement_detected),
            phase="complete",
        )
        await db.commit()

        yield {"event": "done", "run_id": run_id, "conversation_id": str(conv.id)}

    @staticmethod
    async def _load_agents_config(db: AsyncSession, team_uuid: uuid.UUID) -> list[dict]:
        """Load active agents for a team, ordered by display_order ASC."""
        result = await db.execute(
            select(Agent)
            .where(Agent.team_id == team_uuid, Agent.is_active == True)  # noqa: E712
            .order_by(Agent.display_order.asc())
        )
        db_agents = list(result.scalars().all())
        return [
            {
                "id": str(a.id),
                "role": a.role,
                "name": a.name,
                "description": a.description,
                "personality": a.personality or "",
                "system_prompt": a.system_prompt or "",
                "is_decider": bool(a.is_decider),
                "display_order": int(a.display_order),
            }
            for a in db_agents
        ]

    @staticmethod
    def _extract_ordered_outputs(state: dict, agents_config: list[dict]) -> list[dict]:
        """
        Build ordered response list from final graph state.
        Order: intake → contributors (display_order) → debate transcript → decider.
        """
        responses: list[dict] = []
        outputs = state.get("agent_outputs", {})

        intake = next((a for a in agents_config if not a.get("is_decider")), None)
        decider = next((a for a in agents_config if a.get("is_decider")), agents_config[-1] if agents_config else None)

        def _entry(node, agent_cfg, content):
            return {
                "node": node,
                "agent": agent_cfg["name"],
                "role": agent_cfg["role"],
                "content": content,
            }

        if intake and outputs.get(intake["role"]):
            responses.append(_entry("intake", intake, outputs[intake["role"]]))

        for a in agents_config:
            if a.get("is_decider"):
                continue
            if intake and a["id"] == intake["id"]:
                continue
            if outputs.get(a["role"]):
                responses.append(_entry("discussion_loop", a, outputs[a["role"]]))

        agents_by_role = {a["role"]: a for a in agents_config}
        for entry in state.get("debate_transcript", []):
            cfg = agents_by_role.get(entry["role"], {"name": entry["role"], "role": entry["role"]})
            responses.append({
                "node": "debate",
                "agent": cfg.get("name", entry["role"]),
                "role": entry["role"],
                "content": entry["content"],
            })

        if decider and state.get("final_summary"):
            responses.append(_entry("decider_summary", decider, state["final_summary"]))

        return responses
