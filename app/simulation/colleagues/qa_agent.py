"""Rachel — QA engineer, also performs structured reviews."""

from __future__ import annotations

from app.simulation.colleagues.base_agent import ColleagueAgent
from app.simulation.state.workplace_state import ProjectSnapshot, TaskSnapshot


class QaAgent(ColleagueAgent):
    slug = "rachel-qa"
    name = "Rachel Mensah"
    role = "QA Engineer"
    skills = ("Test planning", "Regression testing", "Accessibility", "Bug reporting")

    def deliverable_for(self, task: TaskSnapshot, project: ProjectSnapshot) -> str:
        return (
            f"QA report for '{task.title}': checklist results, reproduction steps and severity "
            f"ratings for {project.title}."
        )
