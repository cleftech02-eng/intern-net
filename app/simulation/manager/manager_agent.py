"""The Intern-Net AI Manager: a rule-based coordinating agent."""

from __future__ import annotations

from dataclasses import dataclass

from app.simulation.manager.decision_engine import (
    DecisionProposal,
    rule_assign,
    rule_blocked,
    rule_deadline_risk,
    rule_overdue,
    rule_project_complete,
    rule_review,
    rule_stalled,
    rule_workload,
)
from app.simulation.state.workplace_state import WorkplaceSnapshot


@dataclass(frozen=True)
class ManagerProfile:
    name: str = "Ada Okonkwo"
    role: str = "Delivery Manager"
    principles: tuple[str, ...] = (
        "Protect the deadline without hiding risk.",
        "Balance workload before it becomes burnout.",
        "Require evidence before calling work complete.",
        "Explain every decision with the facts behind it.",
    )


class ManagerAgent:
    """Applies the decision rules to a snapshot and returns proposals only."""

    def __init__(self, profile: ManagerProfile | None = None) -> None:
        self.profile = profile or ManagerProfile()

    def evaluate(self, snapshot: WorkplaceSnapshot) -> list[DecisionProposal]:
        proposals: list[DecisionProposal] = []

        for project in snapshot.projects:
            for task in project.tasks:
                candidates = (
                    rule_overdue(task, snapshot.today),
                    rule_deadline_risk(task, snapshot.today),
                    rule_review(task),
                    rule_blocked(task),
                    rule_stalled(task),
                    rule_assign(task),
                )
                for proposal in candidates:
                    if proposal is None:
                        continue
                    proposals.append(
                        DecisionProposal(
                            rule=proposal.rule,
                            kind=proposal.kind,
                            rationale=proposal.rationale,
                            severity=proposal.severity,
                            project_id=proposal.project_id or project.id,
                            task_id=proposal.task_id,
                            payload=proposal.payload,
                        )
                    )

            completion = rule_project_complete(project)
            if completion:
                proposals.append(completion)

        proposals.extend(rule_workload(snapshot))

        # One decision per rule/target per tick keeps the feed readable.
        seen: set[tuple[str, str | None]] = set()
        unique: list[DecisionProposal] = []
        for proposal in proposals:
            key = (proposal.rule, proposal.task_id or proposal.project_id)
            if key in seen:
                continue
            seen.add(key)
            unique.append(proposal)
        return unique

    def status_line(self, snapshot: WorkplaceSnapshot) -> str:
        open_tasks = sum(len(p.open_tasks) for p in snapshot.projects)
        return (
            f"{len(snapshot.projects)} project(s) active, {open_tasks} open task(s). "
            f"Manager {self.profile.name} is monitoring deadlines and workload."
        )
