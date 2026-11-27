"""Maps persisted agents to their role-specific behaviour classes."""

from __future__ import annotations

from app.models import Agent
from app.simulation.colleagues.backend_agent import BackendAgent
from app.simulation.colleagues.base_agent import ColleagueAgent
from app.simulation.colleagues.designer_agent import DesignerAgent
from app.simulation.colleagues.frontend_agent import FrontendAgent
from app.simulation.colleagues.qa_agent import QaAgent

ROLE_CLASSES: dict[str, type[ColleagueAgent]] = {
    "maya-frontend": FrontendAgent,
    "daniel-backend": BackendAgent,
    "sarah-designer": DesignerAgent,
    "rachel-qa": QaAgent,
}


def build_agents(rows: list[Agent]) -> list[ColleagueAgent]:
    agents: list[ColleagueAgent] = []
    for row in rows:
        if row.is_manager:
            continue
        cls = ROLE_CLASSES.get(row.slug, ColleagueAgent)
        agents.append(cls(row.id, reliability=row.reliability, capacity=row.capacity))
    return agents
