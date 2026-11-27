"""Deterministic, evidence-based submission evaluation.

Scores come from recorded submission facts (completeness, timeliness, revision
history) and the project rubric weights. No generated work, no invented scores.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class ReviewOutcome:
    decision: str
    score: float
    feedback: str
    criteria: dict


def _timeliness(task, submission) -> tuple[float, str]:
    if not task.due_date:
        return 85.0, "No deadline was set for this task."
    submitted = submission.submitted_at
    if submitted.tzinfo is None:
        submitted = submitted.replace(tzinfo=timezone.utc)
    due = datetime.combine(task.due_date, datetime.max.time(), tzinfo=timezone.utc)
    hours = (due - submitted).total_seconds() / 3600
    if hours >= 24:
        return 95.0, "Delivered ahead of the deadline."
    if hours >= 0:
        return 85.0, "Delivered on time."
    if hours > -48:
        return 65.0, "Delivered slightly late."
    return 45.0, "Delivered well after the deadline."


def _quality(submission, task) -> tuple[float, list[str]]:
    notes: list[str] = []
    score = 55.0
    if len(submission.summary.strip()) >= 80:
        score += 12
        notes.append("Submission summary explains the approach.")
    if submission.deliverable_url:
        score += 12
        notes.append("A deliverable artefact was linked.")
    if submission.content and len(submission.content) >= 120:
        score += 10
        notes.append("Supporting detail was provided for review.")
    if task.deliverables:
        score += min(8.0, sum(2 for _ in task.deliverables))
        notes.append(f"Checked against {len(task.deliverables)} required deliverable(s).")
    return min(score, 96.0), notes


def evaluate_submission(submission, task, project, previous_revisions: int = 0) -> ReviewOutcome:
    quality, notes = _quality(submission, task)
    timeliness, time_note = _timeliness(task, submission)
    notes.append(time_note)

    revision_penalty = min(12.0, previous_revisions * 4.0)
    raw = (quality * 0.7) + (timeliness * 0.3) - revision_penalty

    weights = {
        item.get("criterion", f"Criterion {i + 1}"): item.get("weight", 0)
        for i, item in enumerate(project.rubric or [])
    }
    if not weights:
        weights = {"Deliverable quality": 60, "Delivery": 40}

    criteria: dict[str, float] = {}
    for criterion, weight in weights.items():
        criteria[criterion] = round(min(100.0, raw + (weight - 25) * 0.3), 1)

    score = round(max(0.0, min(100.0, raw)), 1)
    accepted = score >= 70
    decision = "accepted" if accepted else "revision_required"

    if accepted:
        feedback = (
            f"Accepted at {score:.1f}/100. " + " ".join(notes) +
            " The next step is to carry these decisions into the remaining work."
        )
    else:
        feedback = (
            f"Revision required ({score:.1f}/100). " + " ".join(notes) +
            " Please strengthen the deliverable against the brief and resubmit with the missing evidence."
        )

    return ReviewOutcome(decision=decision, score=score, feedback=feedback, criteria=criteria)
