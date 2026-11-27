"""Event proposals derived from project conditions, not blind randomness."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date

from app.simulation.state.workplace_state import WorkplaceSnapshot


@dataclass(frozen=True)
class EventProposal:
    type: str
    title: str
    description: str
    severity: str
    required_response: str
    trigger_condition: str
    effects: dict = field(default_factory=dict)
    project_id: str | None = None


def deadline_pressure(snapshot: WorkplaceSnapshot) -> list[EventProposal]:
    proposals = []
    for project in snapshot.projects:
        if not project.due_date or project.status == "completed":
            continue
        left = (project.due_date - snapshot.today).days
        if 0 <= left <= 5 and project.progress < 50 and project.open_tasks:
            proposals.append(
                EventProposal(
                    type="client_deadline_change",
                    title="Client brings the deadline forward",
                    description=(
                        f"The client for '{project.title}' has moved the review forward. With "
                        f"{len(project.open_tasks)} task(s) still open and {project.progress:.0f}% complete, "
                        "the team must re-sequence the remaining work."
                    ),
                    severity="high",
                    required_response="Reprioritise the critical tasks and confirm what can realistically ship.",
                    trigger_condition=f"{left} day(s) to deadline with {project.progress:.0f}% progress",
                    effects={"deadline_shift_days": -2, "raise_priority": True},
                    project_id=project.id,
                )
            )
    return proposals


def scope_change(snapshot: WorkplaceSnapshot, rng: random.Random) -> list[EventProposal]:
    proposals = []
    for project in snapshot.projects:
        if project.status == "completed" or not (25 <= project.progress <= 85):
            continue
        if rng.random() < 0.25:
            proposals.append(
                EventProposal(
                    type="requirement_change",
                    title="Stakeholder adds a requirement",
                    description=(
                        f"Following a mid-project review of '{project.title}', the stakeholder asked for "
                        "one additional requirement to be folded into the existing scope."
                    ),
                    severity="medium",
                    required_response="Assess the impact on the current plan and acknowledge the change.",
                    trigger_condition=f"Project at {project.progress:.0f}% progress and in review window",
                    effects={"add_requirement": "Document how the added requirement was handled"},
                    project_id=project.id,
                )
            )
    return proposals


def dependency_delay(snapshot: WorkplaceSnapshot) -> list[EventProposal]:
    proposals = []
    for project in snapshot.projects:
        blocked = [t for t in project.tasks if t.status == "blocked"]
        if blocked:
            proposals.append(
                EventProposal(
                    type="dependency_delay",
                    title="A dependency is holding up delivery",
                    description=(
                        f"'{blocked[0].title}' is blocked. Dependent work in '{project.title}' cannot "
                        "start until the blocker is resolved."
                    ),
                    severity="high",
                    required_response="Resolve the blocker or agree a workaround with the manager.",
                    trigger_condition=f"{len(blocked)} blocked task(s) on the project",
                    effects={"notify_assignee": True},
                    project_id=project.id,
                )
            )
    return proposals


def resource_shortage(snapshot: WorkplaceSnapshot) -> list[EventProposal]:
    for agent in snapshot.agents:
        if agent.workload >= agent.capacity + 1:
            return [
                EventProposal(
                    type="resource_shortage",
                    title="Team capacity is stretched",
                    description=(
                        f"{agent.name} is at {agent.workload} active tasks against a capacity of "
                        f"{agent.capacity}. Quality risk increases if nothing changes."
                    ),
                    severity="medium",
                    required_response="Rebalance the queue before reassigning new work.",
                    trigger_condition="Agent workload exceeds capacity",
                    effects={"agent_id": agent.id},
                )
            ]
    return []


def quality_concern(snapshot: WorkplaceSnapshot) -> list[EventProposal]:
    for project in snapshot.projects:
        revisions = [t for t in project.tasks if t.status == "revision_required"]
        if revisions:
            return [
                EventProposal(
                    type="client_feedback",
                    title="Client feedback requires a revision",
                    description=(
                        f"'{revisions[0].title}' came back for revision. The client wants the gap "
                        "closed before the next review."
                    ),
                    severity="medium",
                    required_response="Address the review feedback and resubmit the deliverable.",
                    trigger_condition="A task is in revision_required state",
                    effects={},
                    project_id=project.id,
                )
            ]
    return []


RULES = (deadline_pressure, dependency_delay, resource_shortage, quality_concern)
