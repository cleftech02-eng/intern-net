"""Deterministic assignment scoring for unowned tasks."""

from __future__ import annotations

from app.simulation.state.workplace_state import AgentSnapshot

# Which simulated roles can pick up work for each career track.
ROLE_FIT = {
    "frontend": {"frontend_engineer", "designer", "qa_engineer"},
    "backend": {"backend_engineer", "qa_engineer"},
    "product-design": {"designer", "frontend_engineer", "qa_engineer"},
    "data-analytics": {"backend_engineer", "designer", "qa_engineer"},
    "cybersecurity": {"backend_engineer", "qa_engineer"},
}


def score_agent(agent: AgentSnapshot, track_slug: str) -> float:
    fits = ROLE_FIT.get(track_slug, set())
    normalised = f"{agent.slug} {agent.role}".lower().replace(" ", "_")
    fit_bonus = 20 if any(role in normalised for role in fits) else 0
    spare = max(agent.capacity - agent.workload, 0)
    return fit_bonus + spare * 10 + agent.reliability * 5


def choose_agent(agents: tuple[AgentSnapshot, ...], track_slug: str) -> AgentSnapshot | None:
    """Pick the best agent with spare capacity, or None if everyone is full."""
    candidates = [a for a in agents if a.workload < a.capacity]
    if not candidates:
        return None
    return max(candidates, key=lambda a: score_agent(a, track_slug))
