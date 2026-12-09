"""Idempotent seed data: career tracks, simulated organisations and agents."""

from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Agent, CareerTrack, Company, Opportunity, Organisation, User

logger = logging.getLogger("internnet.seed")

TRACKS = [
    {
        "slug": "frontend",
        "name": "Frontend Development",
        "tagline": "Build the interfaces people actually use.",
        "description": (
            "Frontend developers translate product intent into fast, accessible interfaces. On this "
            "track you will ship real interface work, defend design decisions in review and learn how "
            "quality is measured in a professional team."
        ),
        "icon": "layout",
        "color": "#22D3EE",
        "skills": ["HTML", "CSS", "JavaScript", "React", "Accessibility", "Testing"],
        "tools": ["VS Code", "Figma", "Chrome DevTools", "Git", "Vite"],
        "levels": [
            {"level": "beginner", "focus": "Semantic markup, layout and component basics"},
            {"level": "intermediate", "focus": "Design systems, state management and accessibility"},
            {"level": "advanced", "focus": "Performance, realtime UI and architecture decisions"},
        ],
        "objectives": [
            "Deliver responsive, accessible interfaces against a brief",
            "Work inside a component system with review standards",
            "Explain trade-offs to designers and backend engineers",
        ],
        "responsibilities": [
            "Implement interface requirements from approved designs",
            "Maintain component quality and accessibility",
            "Raise technical risks before they become blockers",
        ],
        "assessment_criteria": [
            {"category": "Technical Competence", "weight": 30},
            {"category": "Project Quality", "weight": 20},
            {"category": "Problem-Solving", "weight": 15},
            {"category": "Time Management", "weight": 10},
            {"category": "Communication", "weight": 10},
            {"category": "Collaboration", "weight": 10},
            {"category": "Professionalism", "weight": 5},
        ],
        "project_examples": ["Marketing site rebuild", "Design system extraction", "Realtime workspace client"],
    },
    {
        "slug": "backend",
        "name": "Backend Development",
        "tagline": "Design the systems everything else depends on.",
        "description": (
            "Backend engineers own data integrity, API contracts and reliability. This track gives you "
            "production-shaped problems: retries, migrations, performance and observability."
        ),
        "icon": "server",
        "color": "#7C5CFC",
        "skills": ["Python", "SQL", "API design", "Testing", "Observability"],
        "tools": ["FastAPI", "PostgreSQL", "Docker", "Git", "Sentry"],
        "levels": [
            {"level": "beginner", "focus": "CRUD APIs, validation and schema design"},
            {"level": "intermediate", "focus": "Transactions, idempotency and migrations"},
            {"level": "advanced", "focus": "Distributed reliability and operability"},
        ],
        "objectives": [
            "Design APIs that are safe to change",
            "Protect data integrity under failure",
            "Make systems observable and operable",
        ],
        "responsibilities": [
            "Own endpoint behaviour and data correctness",
            "Document failure modes and operational steps",
            "Review migrations before they reach production",
        ],
        "assessment_criteria": [
            {"category": "Technical Competence", "weight": 30},
            {"category": "Project Quality", "weight": 20},
            {"category": "Problem-Solving", "weight": 15},
            {"category": "Time Management", "weight": 10},
            {"category": "Communication", "weight": 10},
            {"category": "Collaboration", "weight": 10},
            {"category": "Professionalism", "weight": 5},
        ],
        "project_examples": ["Inventory API", "Payments hardening", "Event ingestion platform"],
    },
    {
        "slug": "product-design",
        "name": "Product Design",
        "tagline": "Turn ambiguity into something people can use.",
        "description": (
            "Product designers frame problems, design flows and validate decisions. You will work from "
            "research to prototype, defend the reasoning and hand off work engineers can build."
        ),
        "icon": "pen",
        "color": "#F59E0B",
        "skills": ["UX research", "Interaction design", "Design systems", "Prototyping", "Usability"],
        "tools": ["Figma", "FigJam", "Maze", "Notion"],
        "levels": [
            {"level": "beginner", "focus": "Flows, states and clear visual hierarchy"},
            {"level": "intermediate", "focus": "Progressive disclosure and measurable flows"},
            {"level": "advanced", "focus": "Design system governance and adoption"},
        ],
        "objectives": [
            "Frame the real user problem before designing",
            "Cover every state, not just the happy path",
            "Validate decisions with evidence",
        ],
        "responsibilities": [
            "Own the flow from research to handoff",
            "Document states and edge cases",
            "Respond to critique with evidence",
        ],
        "assessment_criteria": [
            {"category": "Technical Competence", "weight": 25},
            {"category": "Project Quality", "weight": 25},
            {"category": "Problem-Solving", "weight": 20},
            {"category": "Time Management", "weight": 10},
            {"category": "Communication", "weight": 10},
            {"category": "Collaboration", "weight": 5},
            {"category": "Professionalism", "weight": 5},
        ],
        "project_examples": ["Booking flow", "Mobile onboarding", "SaaS design system"],
    },
    {
        "slug": "data-analytics",
        "name": "Data Analytics",
        "tagline": "Make decisions defensible with evidence.",
        "description": (
            "Analysts turn messy data into decisions. This track covers cleaning, modelling, "
            "visualisation and the communication discipline that makes analysis trustworthy."
        ),
        "icon": "chart",
        "color": "#22C55E",
        "skills": ["SQL", "Python", "Statistics", "Visualisation", "Data quality"],
        "tools": ["PostgreSQL", "Python", "Pandas", "Metabase", "dbt"],
        "levels": [
            {"level": "beginner", "focus": "Cleaning, aggregation and clear charts"},
            {"level": "intermediate", "focus": "Funnel modelling and instrumentation"},
            {"level": "advanced", "focus": "Predictive modelling and monitoring"},
        ],
        "objectives": [
            "Produce numbers that survive scrutiny",
            "Separate signal from noise",
            "Recommend actions with stated confidence",
        ],
        "responsibilities": [
            "Document cleaning and modelling assumptions",
            "Reconcile numbers against source systems",
            "Present findings to non-technical stakeholders",
        ],
        "assessment_criteria": [
            {"category": "Technical Competence", "weight": 30},
            {"category": "Project Quality", "weight": 25},
            {"category": "Problem-Solving", "weight": 15},
            {"category": "Time Management", "weight": 10},
            {"category": "Communication", "weight": 10},
            {"category": "Collaboration", "weight": 5},
            {"category": "Professionalism", "weight": 5},
        ],
        "project_examples": ["Quarterly sales analysis", "Signup funnel instrumentation", "Churn risk model"],
    },
    {
        "slug": "cybersecurity",
        "name": "Cybersecurity",
        "tagline": "Reduce risk without breaking the business.",
        "description": (
            "Security work is prioritisation under uncertainty. You will assess exposure, demonstrate "
            "issues responsibly and design mitigations a team can actually operate."
        ),
        "icon": "shield",
        "color": "#EF4444",
        "skills": ["Threat modelling", "Risk assessment", "Incident response", "Secure design"],
        "tools": ["Burp Suite", "Wireshark", "Nmap", "Splunk"],
        "levels": [
            {"level": "beginner", "focus": "Email hygiene and awareness fundamentals"},
            {"level": "intermediate", "focus": "API threat modelling and access control"},
            {"level": "advanced", "focus": "Incident command and crisis simulation"},
        ],
        "objectives": [
            "Assess exposure with realistic threat models",
            "Demonstrate findings safely and reproducibly",
            "Recommend proportionate, operable controls",
        ],
        "responsibilities": [
            "Document findings with evidence and severity",
            "Test that fixes actually close the issue",
            "Escalate high-severity risk immediately",
        ],
        "assessment_criteria": [
            {"category": "Technical Competence", "weight": 30},
            {"category": "Project Quality", "weight": 20},
            {"category": "Problem-Solving", "weight": 20},
            {"category": "Time Management", "weight": 10},
            {"category": "Communication", "weight": 10},
            {"category": "Collaboration", "weight": 5},
            {"category": "Professionalism", "weight": 5},
        ],
        "project_examples": ["Phishing resilience review", "API hardening", "Ransomware tabletop"],
    },
]

ORGANISATIONS = [
    {
        "slug": "meridian-labs",
        "name": "Meridian Labs",
        "track": "frontend",
        "tagline": "Analytics products for operating teams.",
        "description": "A 40-person product studio building analytics tools for operations teams across logistics and retail.",
        "industry": "Product Software",
        "size": "11-50",
        "accent": "#22D3EE",
        "departments": ["Product Engineering", "Design", "Quality"],
    },
    {
        "slug": "northwind-systems",
        "name": "Northwind Systems",
        "track": "backend",
        "tagline": "Boring infrastructure, done properly.",
        "description": "A platform company providing inventory and payments infrastructure to mid-market retailers.",
        "industry": "Infrastructure",
        "size": "51-200",
        "accent": "#7C5CFC",
        "departments": ["Platform Engineering", "Reliability", "Security"],
    },
    {
        "slug": "lumen-studio",
        "name": "Lumen Studio",
        "track": "product-design",
        "tagline": "Design that earns its place.",
        "description": "A product design studio partnering with early-stage teams on onboarding and activation.",
        "industry": "Design Services",
        "size": "11-50",
        "accent": "#F59E0B",
        "departments": ["Product Design", "Research"],
    },
    {
        "slug": "brightcart-analytics",
        "name": "Brightcart Analytics",
        "track": "data-analytics",
        "tagline": "Decisions backed by reconciled numbers.",
        "description": "A retail analytics team turning transaction data into category and retention strategy.",
        "industry": "Retail Data",
        "size": "51-200",
        "accent": "#22C55E",
        "departments": ["Data", "Commercial Insight"],
    },
    {
        "slug": "cobalt-security",
        "name": "Cobalt Security",
        "track": "cybersecurity",
        "tagline": "Resilience you have actually tested.",
        "description": "A security consultancy supporting mid-market firms with assessments and incident readiness.",
        "industry": "Security",
        "size": "11-50",
        "accent": "#EF4444",
        "departments": ["Offensive Security", "Advisory"],
    },
]

AGENTS = [
    {
        "slug": "ada-manager",
        "name": "Ada Okonkwo",
        "role": "Delivery Manager",
        "track": None,
        "bio": "Coordinates delivery, balances workload and reviews work against the brief. Explains every decision with the facts behind it.",
        "skills": ["Delivery management", "Risk", "Feedback", "Planning"],
        "personality": {"directness": 0.8, "supportiveness": 0.7, "risk_tolerance": 0.3},
        "capacity": 99,
        "reliability": 0.95,
        "is_manager": True,
    },
    {
        "slug": "maya-frontend",
        "name": "Maya Chen",
        "role": "Frontend Engineer",
        "track": "frontend",
        "bio": "Ships accessible interfaces and cares about component quality. Flags layout risk early.",
        "skills": ["React", "CSS architecture", "Accessibility", "Design systems"],
        "personality": {"directness": 0.6, "supportiveness": 0.7, "risk_tolerance": 0.4},
        "capacity": 3,
        "reliability": 0.86,
        "is_manager": False,
    },
    {
        "slug": "daniel-backend",
        "name": "Daniel Okafor",
        "role": "Backend Engineer",
        "track": "backend",
        "bio": "Pragmatic backend engineer who documents contracts and dislikes unowned dependencies.",
        "skills": ["Python", "PostgreSQL", "API design", "Observability"],
        "personality": {"directness": 0.7, "supportiveness": 0.5, "risk_tolerance": 0.35},
        "capacity": 3,
        "reliability": 0.84,
        "is_manager": False,
    },
    {
        "slug": "sarah-designer",
        "name": "Sarah Lindqvist",
        "role": "Product Designer",
        "track": "product-design",
        "bio": "Designs flows with every state covered and expects critique to be evidence-based.",
        "skills": ["Interaction design", "Design systems", "Figma", "Usability"],
        "personality": {"directness": 0.55, "supportiveness": 0.75, "risk_tolerance": 0.5},
        "capacity": 3,
        "reliability": 0.9,
        "is_manager": False,
    },
    {
        "slug": "rachel-qa",
        "name": "Rachel Mensah",
        "role": "QA Engineer",
        "track": None,
        "bio": "Reviews work against acceptance criteria and reports issues with reproduction steps.",
        "skills": ["Test planning", "Regression", "Accessibility", "Bug reporting"],
        "personality": {"directness": 0.8, "supportiveness": 0.6, "risk_tolerance": 0.2},
        "capacity": 4,
        "reliability": 0.88,
        "is_manager": False,
    },
]

COMPANIES = [
    (
        "Meridian Labs",
        "meridian-labs-co",
        "Product studio building analytics tools for operating teams.",
        "Product Software",
        "Lagos, Nigeria",
        "https://example.com/meridian",
    ),
    (
        "Northwind Systems",
        "northwind-systems-co",
        "Inventory and payments infrastructure for mid-market retail.",
        "Infrastructure",
        "Remote",
        "https://example.com/northwind",
    ),
    (
        "Lumen Studio",
        "lumen-studio-co",
        "Product design studio focused on activation and onboarding.",
        "Design Services",
        "Nairobi, Kenya",
        "https://example.com/lumen",
    ),
    (
        "Helix Data",
        "helix-data-co",
        "Event infrastructure and analytics for high-volume products.",
        "Data Infrastructure",
        "Remote",
        "https://example.com/helix",
    ),
]

OPPORTUNITIES = [
    ("meridian-labs-co", "Junior Frontend Engineer", "frontend", "Junior", ["JavaScript", "CSS", "Accessibility"]),
    ("meridian-labs-co", "Frontend Engineer (Design Systems)", "frontend", "Mid", ["React", "Design systems", "Testing"]),
    ("northwind-systems-co", "Backend Engineer, Payments", "backend", "Mid", ["Python", "SQL", "Transactions"]),
    ("northwind-systems-co", "Platform Engineer", "backend", "Senior", ["Python", "Queues", "Observability"]),
    ("lumen-studio-co", "Product Designer", "product-design", "Junior", ["Figma", "Interaction design", "Research"]),
    ("helix-data-co", "Data Analyst", "data-analytics", "Junior", ["SQL", "Visualisation", "Data quality"]),
    ("helix-data-co", "Analytics Engineer", "data-analytics", "Mid", ["SQL", "dbt", "Modelling"]),
    ("northwind-systems-co", "Security Analyst", "cybersecurity", "Junior", ["Threat modelling", "Reporting"]),
]


def seed_reference_data(db: Session) -> None:
    if db.scalar(select(func.count(CareerTrack.id))):
        return

    tracks = {}
    for item in TRACKS:
        track = CareerTrack(
            slug=item["slug"],
            name=item["name"],
            tagline=item["tagline"],
            description=item["description"],
            icon=item["icon"],
            color=item["color"],
            skills=item["skills"],
            tools=item["tools"],
            levels=item["levels"],
            objectives=item["objectives"],
            responsibilities=item["responsibilities"],
            assessment_criteria=item["assessment_criteria"],
            project_examples=item["project_examples"],
        )
        db.add(track)
        tracks[item["slug"]] = track
    db.flush()

    for org in ORGANISATIONS:
        organisation = Organisation(
            name=org["name"],
            slug=org["slug"],
            tagline=org["tagline"],
            description=org["description"],
            industry=org["industry"],
            size=org["size"],
            career_track_slug=org["track"],
            accent_color=org["accent"],
        )
        db.add(organisation)
        db.flush()
        from app.models import Department

        for department_name in org["departments"]:
            db.add(
                Department(
                    organisation_id=organisation.id,
                    name=department_name,
                    description=f"{department_name} at {org['name']}.",
                    lead_name="Ada Okonkwo" if department_name == "Product Engineering" else None,
                )
            )

    for agent in AGENTS:
        db.add(
            Agent(
                slug=agent["slug"],
                name=agent["name"],
                role_title=agent["role"],
                career_track_slug=agent["track"],
                bio=agent["bio"],
                skills=agent["skills"],
                personality=agent["personality"],
                capacity=agent["capacity"],
                reliability=agent["reliability"],
                is_manager=agent["is_manager"],
            )
        )

    companies = []
    for name, slug, description, industry, location, website in COMPANIES:
        company = Company(
            name=name,
            slug=slug,
            description=description,
            industry=industry,
            location=location,
            website=website,
        )
        db.add(company)
        companies.append(company)
    db.flush()

    by_slug = {company.slug: company for company in companies}
    for company_slug, title, track_slug, seniority, skills in OPPORTUNITIES:
        db.add(
            Opportunity(
                company_id=by_slug[company_slug].id,
                title=title,
                description=(
                    f"{title} at {by_slug[company_slug].name}. You will work with a small team, own "
                    "your scope and be assessed on evidence from real work."
                ),
                career_track_slug=track_slug,
                seniority=seniority,
                location=by_slug[company_slug].location,
                required_skills=skills,
                requirements=[
                    "A verified portfolio from practical project work",
                    "Comfortable explaining your decisions",
                    "Authorised to work in the listed location or remotely",
                ],
                status="open",
            )
        )
    db.commit()


def seed_demo_user(db: Session) -> None:
    """A local demo account so the workplace is explorable immediately.

    Refuses to run in production or when demo data is not explicitly enabled,
    even if a caller ignores ``init_db``. The demo password is published, so a
    production copy of this account is a standing security hole.
    """
    if not settings.demo_seeding_enabled:
        logger.info(
            "Demo seeding skipped (SEED_DEMO_DATA=%s, environment=%s).",
            settings.seed_demo_data,
            settings.environment,
        )
        return
    if db.scalar(select(User).where(User.email == "demo@internnet.dev")):
        return

    from app.core.security import hash_password
    from app.services.programme_service import create_programme

    track = db.scalar(select(CareerTrack).where(CareerTrack.slug == "frontend"))
    user = User(
        full_name="Amara Bello",
        email="demo@internnet.dev",
        password_hash=hash_password("InternNet123"),
        role="candidate",
        headline="Aspiring frontend engineer",
        location="Lagos, Nigeria",
        career_track_id=track.id,
        experience_level="beginner",
        professional_interests=["Frontend", "Accessibility"],
        skills=["HTML", "CSS", "JavaScript"],
        learning_objectives="Ship professional interface work and build a verified portfolio.",
        preferred_duration_months=6,
        onboarding_completed=True,
        email_verified=True,
    )
    db.add(user)
    db.flush()
    create_programme(
        db,
        user,
        career_track=track,
        duration_months=6,
        collaboration_mode="hybrid",
        start_first_project=True,
    )
    db.commit()
