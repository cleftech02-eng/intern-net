"""Aggregates recorded evidence into explainable performance scores."""

from __future__ import annotations

from dataclasses import dataclass, field

DEFAULT_WEIGHTS = {
    "Technical Competence": 30,
    "Project Quality": 20,
    "Problem-Solving": 15,
    "Time Management": 10,
    "Communication": 10,
    "Collaboration": 10,
    "Professionalism": 5,
}


@dataclass
class WorkMetrics:
    completed_tasks: int = 0
    total_tasks: int = 0
    on_time_completions: int = 0
    late_completions: int = 0
    revisions: int = 0
    submissions: int = 0
    average_review_score: float = 0.0
    comments_written: int = 0
    team_projects: int = 0
    projects_completed: int = 0
    evidence: list[str] = field(default_factory=list)


def _clamp(value: float) -> float:
    return round(max(0.0, min(100.0, value)), 1)


def compute_scores(metrics: WorkMetrics, weights: dict[str, int] | None = None) -> dict:
    weights = weights or DEFAULT_WEIGHTS
    completion_ratio = metrics.completed_tasks / metrics.total_tasks if metrics.total_tasks else 0.0
    timeliness = (
        metrics.on_time_completions / metrics.completed_tasks if metrics.completed_tasks else 0.0
    )
    revision_penalty = min(20.0, metrics.revisions * 5.0)
    review_basis = metrics.average_review_score or (55 + completion_ratio * 35)

    scores = {
        "Technical Competence": _clamp(review_basis * 0.8 + completion_ratio * 20),
        "Project Quality": _clamp(review_basis - revision_penalty * 0.5),
        "Problem-Solving": _clamp(60 + metrics.projects_completed * 12 - revision_penalty * 0.3),
        "Time Management": _clamp(55 + timeliness * 45 - revision_penalty),
        "Communication": _clamp(60 + min(30, metrics.comments_written * 6) + min(10, metrics.submissions * 2)),
        "Collaboration": _clamp(60 + min(35, metrics.team_projects * 12)),
        "Professionalism": _clamp(72 + timeliness * 20 - revision_penalty * 0.5),
    }

    total_weight = sum(weights.values()) or 1
    overall = sum(scores.get(cat, 60) * weight for cat, weight in weights.items()) / total_weight

    strengths = [cat for cat, value in scores.items() if value >= 80][:3]
    improvements = sorted(scores.items(), key=lambda kv: kv[1])[:2]

    evidence = list(metrics.evidence)
    evidence.append(
        f"{metrics.completed_tasks}/{metrics.total_tasks} tasks completed · "
        f"{metrics.submissions} submission(s) · {metrics.revisions} revision(s)"
    )
    if metrics.average_review_score:
        evidence.append(f"Average review score: {metrics.average_review_score:.1f}/100")

    return {
        "overall_score": round(overall, 1),
        "category_scores": scores,
        "strengths": strengths or ["Consistency in delivery"],
        "improvements": [f"{cat}: {value:.0f}/100" for cat, value in improvements],
        "evidence": evidence,
    }
