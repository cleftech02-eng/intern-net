"""Daniel — backend engineer."""

from __future__ import annotations

from app.simulation.colleagues.base_agent import ColleagueAgent
from app.simulation.state.workplace_state import ProjectSnapshot, TaskSnapshot


class BackendAgent(ColleagueAgent):
    slug = "daniel-backend"
    name = "Daniel Okafor"
    role = "Backend Engineer"
    skills = ("Python", "PostgreSQL", "API design", "Observability")

    def deliverable_for(self, task: TaskSnapshot, project: ProjectSnapshot) -> str:
        return (
            f"Backend notes for '{task.title}': endpoint contract, migration plan and test coverage "
            f"for the {project.title} service."
        )
