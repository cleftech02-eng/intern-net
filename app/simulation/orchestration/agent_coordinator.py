"""Coordinates role-specific colleagues against a workplace snapshot."""

from __future__ import annotations

import random
from dataclasses import dataclass

from app.models import Agent
from app.simulation.colleagues.base_agent import AgentAction
from app.simulation.colleagues.registry import build_agents
from app.simulation.state.workplace_state import WorkplaceSnapshot

PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}


@dataclass
class CoordinatorResult:
    actions: list[AgentAction]
    messages: list[str]


class AgentCoordinator:
    """Each colleague takes at most one meaningful action per tick."""

    def __init__(self, agent_rows: list[Agent], seed: int | None = None) -> None:
        self.agents = build_agents(agent_rows)
        self.rng = random.Random(seed)

    def run(self, snapshot: WorkplaceSnapshot) -> CoordinatorResult:
        actions: list[AgentAction] = []
        messages: list[str] = []

        for project in snapshot.projects:
            if project.status == "completed":
                continue
            for agent in self.agents:
                overloaded = any(a.workload > a.capacity and a.slug in agent.slug for a in snapshot.agents)
                owned = [
                    task
                    for task in project.tasks
                    if task.assignee_kind == "agent"
                    and task.assignee_id == agent.agent_id
                    and task.status not in ("completed", "under_review")
                ]
                owned.sort(key=lambda t: PRIORITY_ORDER.get(t.priority, 3))
                for task in owned:
                    action = agent.decide(task, project, self.rng, overloaded=overloaded)
                    if action:
                        actions.append(action)
                        messages.append(f"{agent.name}: {action.detail}")
                    break
        return CoordinatorResult(actions=actions, messages=messages)
