"""Maya — frontend engineer."""

from __future__ import annotations

from app.simulation.colleagues.base_agent import ColleagueAgent
from app.simulation.state.workplace_state import ProjectSnapshot, TaskSnapshot


class FrontendAgent(ColleagueAgent):
    slug = "maya-frontend"
    name = "Maya Chen"
    role = "Frontend Engineer"
    skills = ("React", "CSS architecture", "Accessibility", "Design systems")

    def deliverable_for(self, task: TaskSnapshot, project: ProjectSnapshot) -> str:
        return (
            f"Frontend handover for '{task.title}': implemented components with responsive styling "
            f"and documented props/interactions in the {project.title} repository."
        )
