"""Selects at most one contextual event per tick."""

from __future__ import annotations

import random

from app.simulation.events import event_rules
from app.simulation.events.event_rules import EventProposal
from app.simulation.state.workplace_state import WorkplaceSnapshot


class EventEngine:
    def __init__(self, seed: int | None = None) -> None:
        self._rng = random.Random(seed)

    def evaluate(
        self,
        snapshot: WorkplaceSnapshot,
        open_events: set[str],
        *,
        allow_random: bool = True,
    ) -> list[EventProposal]:
        proposals: list[EventProposal] = []
        for rule in event_rules.RULES:
            proposals.extend(rule(snapshot))

        if allow_random:
            proposals.extend(event_rules.scope_change(snapshot, self._rng))

        # Do not repeat an event type that is already unresolved.
        filtered = [p for p in proposals if p.type not in open_events]
        severity_rank = {"high": 0, "medium": 1, "low": 2}
        filtered.sort(key=lambda p: severity_rank.get(p.severity, 3))
        return filtered[:1]
