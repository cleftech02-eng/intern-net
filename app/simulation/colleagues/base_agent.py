"""Base behaviour for simulated colleagues.

Agents act only on real, persisted tasks. Their decisions depend on workload,
reliability and the task state, and every action becomes a workplace event.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from app.simulation.state.workplace_state import ProjectSnapshot, TaskSnapshot


@dataclass(frozen=True)
class AgentAction:
    agent_id: str
    kind: str  # submit_work | report_blocker | request_clarification | qa_review
    task_id: str
    detail: str
    deliverable: str = ""
    score: float | None = None


class ColleagueAgent:
    slug = "colleague"
    name = "Colleague"
    role = "Contributor"
    skills: tuple[str, ...] = ()

    def __init__(self, agent_id: str, *, reliability: float = 0.8, capacity: int = 3) -> None:
        self.agent_id = agent_id
        self.reliability = reliability
        self.capacity = capacity

    def deliverable_for(self, task: TaskSnapshot, project: ProjectSnapshot) -> str:
        return (
            f"{self.role} deliverable for '{task.title}': completed against the project brief "
            f"for {project.title}."
        )

    def decide(
        self,
        task: TaskSnapshot,
        project: ProjectSnapshot,
        rng: random.Random,
        overloaded: bool = False,
    ) -> AgentAction | None:
        if task.assignee_kind != "agent" or task.assignee_id != self.agent_id:
            return None
        if task.status in ("completed", "under_review"):
            return None

        # A blocked agent asks for a decision instead of silently stalling.
        if task.status == "blocked":
            return AgentAction(
                agent_id=self.agent_id,
                kind="request_clarification",
                task_id=task.id,
                detail=f"I am blocked on '{task.title}' and need a decision to continue.",
            )

        if overloaded:
            return AgentAction(
                agent_id=self.agent_id,
                kind="report_blocker",
                task_id=task.id,
                detail=f"My workload is above capacity, so '{task.title}' is at risk of slipping.",
            )

        # Controlled probability: reliable agents deliver more often.
        roll = rng.random()
        if roll < self.reliability:
            return AgentAction(
                agent_id=self.agent_id,
                kind="submit_work",
                task_id=task.id,
                detail=f"Submitted my work for '{task.title}' for review.",
                deliverable=self.deliverable_for(task, project),
            )
        if roll < self.reliability + 0.1:
            return AgentAction(
                agent_id=self.agent_id,
                kind="report_blocker",
                task_id=task.id,
                detail=f"An unexpected dependency is slowing '{task.title}'; I have flagged it.",
            )
        return None
