"""Idempotent internship seed: invite codes, tools and weeks 1-5 of tasks.

Weeks 1-5 are the authored content from the guide. Weeks 6-13 follow the same
shape and the star ladder in ``app.rules`` when that content is written.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import InternshipTask, InviteCode, Tool
from app.rules import stars_for_week

INVITE_CODES = (
    ("DILP123", "Cohort invite code (guide)", 100),
    ("INTERN26", "Intern-Net pilot cohort", 50),
)

TOOLS: dict[str, list[tuple[str, str, str]]] = {
    "frontend": [
        ("VS Code", "Editor with the extensions the team standardises on", "https://code.visualstudio.com/download"),
        ("Chrome DevTools", "Inspect layout, network and accessibility", "https://developer.chrome.com/docs/devtools"),
        ("Git and GitHub", "Version control and pull requests", "https://git-scm.com/downloads"),
        ("Figma", "Read the frozen designs you build from", "https://www.figma.com/downloads/"),
    ],
    "backend": [
        ("Python 3.12", "The language every endpoint is written in", "https://www.python.org/downloads/"),
        ("PostgreSQL", "The real database, run locally", "https://www.postgresql.org/download/"),
        ("Docker Desktop", "Run Postgres without installing it by hand", "https://www.docker.com/products/docker-desktop/"),
        ("Git and GitHub", "Version control and pull requests", "https://git-scm.com/downloads"),
    ],
    "product-design": [
        ("Figma", "Flows, wireframes and the component kit", "https://www.figma.com/downloads/"),
        ("FigJam", "Journey maps and workshop boards", "https://www.figma.com/figjam/"),
        ("Notion", "Written decisions and handoff notes", "https://www.notion.com/desktop"),
        ("Maze", "Quick unmoderated usability checks", "https://maze.co/"),
    ],
    "data-analytics": [
        ("Excel or Google Sheets", "Cleaning sheets and trackers", "https://www.google.com/sheets/about/"),
        ("PostgreSQL", "Query the warehouse copy", "https://www.postgresql.org/download/"),
        ("Metabase", "Dashboards for non-technical readers", "https://www.metabase.com/start/"),
        ("Git and GitHub", "Version control for queries", "https://git-scm.com/downloads"),
    ],
    "cybersecurity": [
        ("VS Code", "Read and write the code you review", "https://code.visualstudio.com/download"),
        ("Burp Suite Community", "Inspect requests and responses", "https://portswigger.net/burp/communitydownload"),
        ("Wireshark", "Look at traffic on your own machine", "https://www.wireshark.org/download.html"),
        ("Git and GitHub", "Version control and pull requests", "https://git-scm.com/downloads"),
    ],
}

UNDERSTAND = {
    "week_no": 1,
    "title": "Understand the programme",
    "brief": (
        "Write a one-page summary of what this programme does, who it serves and how your "
        "track fits. List the people you will work with and the tools you must install."
    ),
    "deliverables": [
        {"name": "Programme overview one-pager", "type": "file"},
        {"name": "Tool installation checklist", "type": "tool"},
    ],
    "rubric": "Accurate summary in your own words; every tool from the Tools page is installed or planned.",
}

TASKS: dict[str, list[dict]] = {
    "frontend": [
        UNDERSTAND,
        {
            "week_no": 2,
            "title": "Audit a landing page for accessibility",
            "brief": (
                "Audit the programme landing page with a keyboard and a screen reader. "
                "Record every issue with a severity and the fix you recommend."
            ),
            "deliverables": [
                {"name": "Accessibility audit notes", "type": "file"},
                {"name": "Prioritised issue list", "type": "tool"},
            ],
            "rubric": "Issues are reproducible, severities are justified, fixes are specific.",
        },
        {
            "week_no": 3,
            "title": "Build a responsive pricing section",
            "brief": (
                "Build the pricing section from the frozen wireframe. It must work at 360px, "
                "768px and 1280px with no horizontal scrolling."
            ),
            "deliverables": [
                {"name": "Pricing section pull request", "type": "link"},
                {"name": "Screenshots at three widths", "type": "file"},
            ],
            "rubric": "Matches the frozen wireframe, behaves at all three widths, no console errors.",
        },
        {
            "week_no": 4,
            "title": "Extract a component into the design system",
            "brief": (
                "Take the repeated card markup from two pages and extract one reusable Card "
                "component with documented props."
            ),
            "deliverables": [
                {"name": "Component pull request", "type": "link"},
                {"name": "Usage and props notes", "type": "tool"},
            ],
            "rubric": "One component replaces both copies, props are documented, no visual regressions.",
        },
        {
            "week_no": 5,
            "title": "Fix a state bug in a multi-step form",
            "brief": (
                "The sign-up form loses answers when the student steps back. Find the cause, "
                "fix it and write down how you proved the fix."
            ),
            "deliverables": [
                {"name": "Bug fix pull request", "type": "link"},
                {"name": "Root cause and test notes", "type": "tool"},
            ],
            "rubric": "Root cause explained, fix is minimal, the reproduction no longer fails.",
        },
    ],
    "backend": [
        UNDERSTAND,
        {
            "week_no": 2,
            "title": "Model a bookings schema",
            "brief": (
                "Design the tables for a simple bookings feature. Include the constraints that "
                "stop double bookings."
            ),
            "deliverables": [
                {"name": "Schema SQL or diagram", "type": "file"},
                {"name": "Constraint checklist", "type": "tool"},
            ],
            "rubric": "Keys and constraints are correct, double booking is impossible, naming is consistent.",
        },
        {
            "week_no": 3,
            "title": "Add validation and error handling to an endpoint",
            "brief": (
                "Take the bookings endpoint and make every failure a clear, safe response. "
                "Never leak a stack trace."
            ),
            "deliverables": [
                {"name": "Endpoint pull request", "type": "link"},
                {"name": "Test cases written", "type": "tool"},
            ],
            "rubric": "Invalid input returns 4xx with a message, tests cover each case, no internal detail leaks.",
        },
        {
            "week_no": 4,
            "title": "Write a safe database migration",
            "brief": (
                "Add a nullable column and a backfill without locking the table. Write the "
                "rollback plan before you run it."
            ),
            "deliverables": [
                {"name": "Migration file", "type": "file"},
                {"name": "Rollback plan", "type": "tool"},
            ],
            "rubric": "Migration is reversible, backfill is batched, rollback steps are exact.",
        },
        {
            "week_no": 5,
            "title": "Diagnose a slow query",
            "brief": (
                "A list endpoint takes four seconds. Read the query plan, add the right index "
                "and show the before and after."
            ),
            "deliverables": [
                {"name": "Query plan and fix", "type": "file"},
                {"name": "Before and after timings", "type": "tool"},
            ],
            "rubric": "Bottleneck identified from the plan, index justified, timings are measured not guessed.",
        },
    ],
    "product-design": [
        UNDERSTAND,
        {
            "week_no": 2,
            "title": "Map the onboarding journey",
            "brief": (
                "Map the four sign-up steps as a journey. Mark where a student could get stuck "
                "and what they would need to continue."
            ),
            "deliverables": [
                {"name": "Journey map link", "type": "link"},
                {"name": "Assumptions and open questions", "type": "tool"},
            ],
            "rubric": "Steps match the built flow, risks are specific, assumptions are stated.",
        },
        {
            "week_no": 3,
            "title": "Wireframe the empty and error states",
            "brief": (
                "Design the dashboard for a student with no tasks yet and for a failed code "
                "entry. Do not design only the happy path."
            ),
            "deliverables": [
                {"name": "Wireframe link", "type": "link"},
                {"name": "State coverage checklist", "type": "tool"},
            ],
            "rubric": "Every state is covered, the next action is obvious, copy is plain language.",
        },
        {
            "week_no": 4,
            "title": "Run a five-person usability test",
            "brief": (
                "Test the task list with five people. Give them one goal, stay quiet, and write "
                "down what actually happened."
            ),
            "deliverables": [
                {"name": "Session notes", "type": "file"},
                {"name": "Findings summary", "type": "tool"},
            ],
            "rubric": "Five sessions recorded, findings separated from opinions, one change prioritised.",
        },
        {
            "week_no": 5,
            "title": "Hand off a component with states and tokens",
            "brief": (
                "Hand off one component an engineer can build without asking you a question: "
                "states, spacing, tokens and edge cases."
            ),
            "deliverables": [
                {"name": "Figma component link", "type": "link"},
                {"name": "Handoff notes", "type": "tool"},
            ],
            "rubric": "All states shown, tokens named from the token table, no undocumented spacing.",
        },
    ],
    "data-analytics": [
        UNDERSTAND,
        {
            "week_no": 2,
            "title": "Clean the attendance sheet and log every fix",
            "brief": (
                "Fix the errors in the attendance sheet and log every change: what was wrong, "
                "what you changed, and why."
            ),
            "deliverables": [
                {"name": "Cleaned attendance sheet", "type": "file"},
                {"name": "Cleaning log", "type": "tool"},
            ],
            "rubric": "No silent edits, every fix logged, totals reconcile with the source.",
        },
        {
            "week_no": 3,
            "title": "Write a weekly KPI query",
            "brief": (
                "Write the query that returns active students, submissions and pass rate per "
                "week. Explain each filter."
            ),
            "deliverables": [
                {"name": "SQL query", "type": "file"},
                {"name": "Result link or screenshot", "type": "link"},
            ],
            "rubric": "Query is readable, filters explained, numbers reconcile with the dashboard.",
        },
        {
            "week_no": 4,
            "title": "Build a small dashboard",
            "brief": (
                "Build one screen with three metrics a programme manager would act on. Define "
                "each metric in writing."
            ),
            "deliverables": [
                {"name": "Dashboard link", "type": "link"},
                {"name": "Metric definitions", "type": "tool"},
            ],
            "rubric": "Three decision-useful metrics, definitions match the query, no chart without a purpose.",
        },
        {
            "week_no": 5,
            "title": "Explain a drop in the numbers",
            "brief": (
                "Submissions fell by a fifth last week. Find out why, separate cause from noise, "
                "and write the paragraph you would send the programme manager."
            ),
            "deliverables": [
                {"name": "Written explanation", "type": "file"},
                {"name": "Supporting chart link", "type": "link"},
            ],
            "rubric": "Cause is evidenced, alternatives are ruled out, the recommendation is specific.",
        },
    ],
    "cybersecurity": [
        UNDERSTAND,
        {
            "week_no": 2,
            "title": "Write a threat model for a login flow",
            "brief": (
                "List the assets, the threats and the controls for the login flow. One row per "
                "threat, with an owner."
            ),
            "deliverables": [
                {"name": "Threat model table", "type": "file"},
                {"name": "Control checklist", "type": "tool"},
            ],
            "rubric": "Threats are concrete, controls map to threats, owners are named.",
        },
        {
            "week_no": 3,
            "title": "Harden an upload endpoint",
            "brief": (
                "The upload endpoint accepts anything. Add a type allow-list, a size limit and "
                "safe storage, then show how you tested each control."
            ),
            "deliverables": [
                {"name": "Hardened endpoint pull request", "type": "link"},
                {"name": "Controls applied and tests", "type": "tool"},
            ],
            "rubric": "Allow-list and limits enforced on the server, files are never executed, tests shown.",
        },
        {
            "week_no": 4,
            "title": "Review dependencies for known issues",
            "brief": (
                "Scan the project dependencies, triage what matters and write the upgrade plan "
                "you would defend in review."
            ),
            "deliverables": [
                {"name": "Dependency report", "type": "file"},
                {"name": "Triage notes", "type": "tool"},
            ],
            "rubric": "Findings are real and referenced, triage explains reachability, the plan is ordered.",
        },
        {
            "week_no": 5,
            "title": "Draft an incident response runbook",
            "brief": (
                "Write the first hour of an incident: who is called, what is checked, what is "
                "written down and when the student body is told."
            ),
            "deliverables": [
                {"name": "Incident runbook", "type": "file"},
                {"name": "Contact and escalation list", "type": "tool"},
            ],
            "rubric": "Roles are clear, steps are ordered and verifiable, communication timing is defined.",
        },
    ],
}


def _seed_invite_codes(db: Session) -> None:
    for code, note, max_uses in INVITE_CODES:
        if db.get(InviteCode, code) is None:
            db.add(InviteCode(code=code, note=note, max_uses=max_uses, uses=0))


def _seed_tools(db: Session) -> None:
    for track, tools in TOOLS.items():
        existing = db.scalar(select(Tool).where(Tool.track == track).limit(1))
        if existing is not None:
            continue
        for name, why, url in tools:
            db.add(Tool(track=track, name=name, why=why, url=url))


def _seed_tasks(db: Session) -> None:
    for track, tasks in TASKS.items():
        for task in tasks:
            existing = db.scalar(
                select(InternshipTask).where(
                    InternshipTask.track == track,
                    InternshipTask.week_no == task["week_no"],
                )
            )
            if existing is not None:
                continue
            db.add(
                InternshipTask(
                    track=track,
                    week_no=task["week_no"],
                    title=task["title"],
                    brief=task["brief"],
                    stars=stars_for_week(task["week_no"]),
                    deliverables=task["deliverables"],
                    rubric=task["rubric"],
                )
            )


def seed_internship(db: Session) -> None:
    _seed_invite_codes(db)
    _seed_tools(db)
    _seed_tasks(db)
    db.commit()
