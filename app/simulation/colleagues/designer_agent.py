"""Sarah — product designer."""

from __future__ import annotations

from app.simulation.colleagues.base_agent import ColleagueAgent
from app.simulation.state.workplace_state import ProjectSnapshot, TaskSnapshot


class DesignerAgent(ColleagueAgent):
    slug = "sarah-designer"
    name = "Sarah Lindqvist"
    role = "Product Designer"
    skills = ("Interaction design", "Design systems", "Figma", "Usability testing")

    def deliverable_for(self, task: TaskSnapshot, project: ProjectSnapshot) -> str:
        return (
            f"Design specification for '{task.title}': annotated screens, states and spacing rules "
            f"ready for engineering in {project.title}."
        )
