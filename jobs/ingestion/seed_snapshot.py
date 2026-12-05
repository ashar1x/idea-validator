"""Deterministic multi-source snapshot builder (>=1550 cards across 4 sources).

Includes the 20 benchmark target cards referenced in eval/retrieval/queries.json
plus >=1530 diverse startup/project cards from hackernews, github, reddit, and
producthunt so M6 retrieval and M6i ingestion work completely offline.
"""

from __future__ import annotations

from schemas.models import IdeaCard

# Exact benchmark cards aligned with eval/retrieval/queries.json
BENCHMARK_CARDS: list[dict] = [
    {
        "id": "card_8f21",
        "name": "TableFlow CSV",
        "summary": "Spreadsheet importer that struggles on large files.",
        "problem": "Slow CSV export complaints from analytics users when downloading 50k rows.",
        "customer": "Data analysts",
        "niche_tags": ["devtools", "analytics"],
        "source": "hackernews",
        "url": "https://news.ycombinator.com/item?id=800021",
        "published_at": "2026-08-14",
    },
    {
        "id": "card_77a1",
        "name": "CloudNotes Pro",
        "summary": "Collaborative cloud notebook requiring constant wifi.",
        "problem": "Offline mode missing in note apps breaks studying on trains and flights.",
        "customer": "University students",
        "niche_tags": ["education", "productivity"],
        "source": "reddit",
        "url": "https://www.reddit.com/r/productivity/comments/77a1/offline_notes",
        "published_at": "2026-09-02",
    },
    {
        "id": "card_1029",
        "name": "DevSetup Wizard",
        "summary": "CLI starter kit for microservice scaffolding.",
        "problem": "Developer tools with noisy onboarding confuse new engineers on first run.",
        "customer": "Software developers",
        "niche_tags": ["devtools", "cli"],
        "source": "github",
        "url": "https://github.com/example/devsetup-wizard",
        "published_at": "2026-07-19",
    },
    {
        "id": "card_2051",
        "name": "CampusQuiz AI",
        "summary": "Adaptive spaced repetition quizzes from syllabus PDFs.",
        "problem": "Student project ideas for education lack real syllabus alignment and grading tools.",
        "customer": "CS students",
        "niche_tags": ["education", "ai-workflows"],
        "source": "hackernews",
        "url": "https://news.ycombinator.com/item?id=205100",
        "published_at": "2026-10-01",
    },
    {
        "id": "card_3310",
        "name": "OctoSync",
        "summary": "Repository mirror and webhook aggregator.",
        "problem": "GitHub issues about rate limits stall CI pipelines when polling repositories.",
        "customer": "DevOps teams",
        "niche_tags": ["devtools", "opensource"],
        "source": "github",
        "url": "https://github.com/example/octosync/issues/3310",
        "published_at": "2026-08-27",
    },
    {
        "id": "card_4182",
        "name": "SoloLaunch Playbook",
        "summary": "Weekly launch checklist for single-founder SaaS.",
        "problem": "Hacker News discussion of solo founders shows marketing and scope burn out.",
        "customer": "Solo founders",
        "niche_tags": ["productivity", "analytics"],
        "source": "hackernews",
        "url": "https://news.ycombinator.com/item?id=418200",
        "published_at": "2026-09-18",
    },
    {
        "id": "card_5120",
        "name": "LaunchPulse",
        "summary": "Real-time upvote and referral tracker for launches.",
        "problem": "Product Hunt launch analytics fail to attribute signups after launch day.",
        "customer": "Indie makers",
        "niche_tags": ["analytics", "marketing"],
        "source": "producthunt",
        "url": "https://www.producthunt.com/posts/launchpulse-5120",
        "published_at": "2026-10-08",
    },
    {
        "id": "card_6093",
        "name": "SubGuard",
        "summary": "Pay-as-you-go billing proxy for micro-SaaS.",
        "problem": "Reddit complaints about subscription pricing fatigue for tiny utility apps.",
        "customer": "Freelancers and students",
        "niche_tags": ["fintech", "productivity"],
        "source": "reddit",
        "url": "https://www.reddit.com/r/SideProject/comments/6093/subscription_pricing",
        "published_at": "2026-09-25",
    },
    {
        "id": "card_7144",
        "name": "VectorCanvas",
        "summary": "Local-first SVG and UI wireframe editor.",
        "problem": "Teams ask for an open source alternative to Figma that works offline.",
        "customer": "Product designers",
        "niche_tags": ["design", "opensource"],
        "source": "github",
        "url": "https://github.com/example/vectorcanvas",
        "published_at": "2026-10-15",
    },
    {
        "id": "card_8201",
        "name": "StudyVault",
        "summary": "Local LLM flashcard and essay reviewer.",
        "problem": "Privacy concerns in homework helpers because cloud tutors upload student essays.",
        "customer": "High school and university students",
        "niche_tags": ["education", "privacy"],
        "source": "reddit",
        "url": "https://www.reddit.com/r/college/comments/8201/privacy_homework",
        "published_at": "2026-11-02",
    },
    {
        "id": "card_9130",
        "name": "NudgePay",
        "summary": "Automated polite follow-ups for overdue client invoices.",
        "problem": "Freelancer invoice reminder tool needed so solo contractors stop chasing clients manually.",
        "customer": "Freelancers",
        "niche_tags": ["fintech", "freelance"],
        "source": "producthunt",
        "url": "https://www.producthunt.com/posts/nudgepay-9130",
        "published_at": "2026-08-11",
    },
    {
        "id": "card_10112",
        "name": "TurboBundle",
        "summary": "Incremental bundler written in Rust for web apps.",
        "problem": "JavaScript build tool too slow on monorepos with thousands of modules.",
        "customer": "Frontend engineers",
        "niche_tags": ["devtools", "opensource"],
        "source": "hackernews",
        "url": "https://news.ycombinator.com/item?id=101120",
        "published_at": "2026-07-30",
    },
    {
        "id": "card_11042",
        "name": "LectureIndex",
        "summary": "Timestamped speech-to-text lecture search.",
        "problem": "AI note taking for lectures misses slide timestamps and exam topic clustering.",
        "customer": "University students",
        "niche_tags": ["education", "ai-workflows"],
        "source": "reddit",
        "url": "https://www.reddit.com/r/college/comments/11042/lecture_notes",
        "published_at": "2026-10-20",
    },
    {
        "id": "card_12007",
        "name": "ClubRoster",
        "summary": "Lightweight member and sponsor tracker for student societies.",
        "problem": "Small team CRM for clubs is overkill in Salesforce and messy in spreadsheets.",
        "customer": "University clubs",
        "niche_tags": ["productivity", "education"],
        "source": "producthunt",
        "url": "https://www.producthunt.com/posts/clubroster-12007",
        "published_at": "2026-09-12",
    },
    {
        "id": "card_13088",
        "name": "ChartBench",
        "summary": "Interactive benchmark of SVG vs Canvas chart libraries.",
        "problem": "Data visualization library comparison lacks bundle size and 100k-point FPS tests.",
        "customer": "Frontend developers",
        "niche_tags": ["analytics", "devtools"],
        "source": "github",
        "url": "https://github.com/example/chartbench",
        "published_at": "2026-08-05",
    },
    {
        "id": "card_14012",
        "name": "FocusGate",
        "summary": "Schedule-aware site blocker for deep coding blocks.",
        "problem": "Browser extension blocking distractions resets rules whenever a user opens a new profile.",
        "customer": "Students and developers",
        "niche_tags": ["productivity", "privacy"],
        "source": "producthunt",
        "url": "https://www.producthunt.com/posts/focusgate-14012",
        "published_at": "2026-10-29",
    },
    {
        "id": "card_15021",
        "name": "LinkCrate",
        "summary": "SQLite-backed archive with full-text page snapshots.",
        "problem": "Self hosted bookmarking tools require heavy Elasticsearch stacks for simple full-text search.",
        "customer": "Self-hosters",
        "niche_tags": ["opensource", "privacy"],
        "source": "github",
        "url": "https://github.com/example/linkcrate",
        "published_at": "2026-11-05",
    },
    {
        "id": "card_16034",
        "name": "DocLint",
        "summary": "OpenAPI doc generator with runnable curl examples.",
        "problem": "API documentation generator complaints focus on stale schemas and broken auth examples.",
        "customer": "Backend engineers",
        "niche_tags": ["devtools", "opensource"],
        "source": "hackernews",
        "url": "https://news.ycombinator.com/item?id=160340",
        "published_at": "2026-09-29",
    },
    {
        "id": "card_17055",
        "name": "SpotLoRA",
        "summary": "Cost estimator and checkpoint resume for spot GPU instances.",
        "problem": "Cheap GPU for fine tuning jobs frequently preempts mid-epoch without checkpoint sync.",
        "customer": "ML students",
        "niche_tags": ["ai-workflows", "devtools"],
        "source": "reddit",
        "url": "https://www.reddit.com/r/LocalLLaMA/comments/17055/cheap_gpu",
        "published_at": "2026-11-11",
    },
    {
        "id": "card_18061",
        "name": "TermCal",
        "summary": "Syllabus ICS importer and exam countdown planner.",
        "problem": "Calendar app for students fails to separate assignment deadlines from lecture blocks.",
        "customer": "University students",
        "niche_tags": ["education", "productivity"],
        "source": "producthunt",
        "url": "https://www.producthunt.com/posts/termcal-18061",
        "published_at": "2026-11-18",
    },
]

_DOMAINS = [
    ("devtools", "Backend Engineers", "CI logs, schema drift, and container startup latency"),
    ("education", "University Students", "Exam prep, syllabus tracking, and group lab handoffs"),
    ("productivity", "Remote Teams", "Meeting overload, async standups, and fragmented tasks"),
    ("fintech", "Independent Contractors", "Tax receipts, split expenses, and multi-currency payouts"),
    ("ai-workflows", "ML Builders", "Prompt regression, eval datasets, and token budget overruns"),
    ("opensource", "Maintainers", "Issue triage, stale PRs, and release changelog automation"),
    ("freelance", "Solo Consultants", "Scope creep, client onboarding, and retainer tracking"),
    ("design", "UI Engineers", "Design token sync, accessibility audits, and asset handoff"),
    ("privacy", "Privacy-Conscious Users", "Local encryption, telemetry blocking, and consent audits"),
    ("analytics", "Product Managers", "Funnel drop-offs, cohort churn, and retention reporting"),
]

_MECHANICS = [
    "lightweight CLI validator",
    "local-first SQLite workspace",
    "browser companion extension",
    "scheduled webhook digest",
    "deterministic rule engine",
    "zero-config GitHub Action",
    "keyboard-first desktop inbox",
    "self-hosted Docker sidecar",
    "automated PDF parser",
    "diff-aware alert bot",
    "offline mobile sync client",
    "compact JSONL audit viewer",
    "schema contract linter",
    "budget-capped batch runner",
    "rubric calibration workbench",
    "multi-source deduplicator",
]

_PAINS = [
    "Existing cloud tools charge per-seat fees that price out small teams",
    "Manual spreadsheet tracking breaks as soon as two teammates edit concurrently",
    "Current SaaS dashboards hide raw evidence ids behind opaque summary scores",
    "Heavy enterprise suites demand weeks of setup before producing a first report",
    "Browser-only tools lose state during offline commutes and lab sessions",
    "Developers waste hours copying logs between terminals and issue trackers",
    "Students struggle to estimate project hours before committing to a semester scope",
    "Teams discover duplicate open-source repos only after writing boilerplate code",
    "Unverified web snippets inject noisy instructions into automated summaries",
    "Small teams lack a repeatable benchmark to tell if a tweak actually improved accuracy",
]

_SOURCES = ["hackernews", "github", "reddit", "producthunt"]
_MONTHS = [
    "2025-12", "2026-01", "2026-02", "2026-03", "2026-04", "2026-05",
    "2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11",
]
_STAGES = ["early", "launched", "community", "side_project", "seed"]


def generate_cards(total_target: int = 1560) -> list[IdeaCard]:
    """Build >= 1550 unique, realistic IdeaCard objects across 4 public sources."""
    cards: list[IdeaCard] = []
    for raw in BENCHMARK_CARDS:
        cards.append(
            IdeaCard(
                id=raw["id"],
                name=raw["name"],
                summary=raw["summary"],
                problem=raw["problem"],
                customer=raw["customer"],
                niche_tags=raw["niche_tags"],
                stage="launched",
                source=raw["source"],
                url=raw["url"],
                published_at=raw["published_at"],
                fetched_at="2026-12-01",
                text=f"{raw['name']}: {raw['summary']} {raw['problem']}",
            )
        )

    idx = 0
    while len(cards) < total_target:
        niche, customer, domain_context = _DOMAINS[idx % len(_DOMAINS)]
        mech = _MECHANICS[(idx // len(_DOMAINS)) % len(_MECHANICS)]
        pain = _PAINS[(idx // (len(_DOMAINS) + 3)) % len(_PAINS)]
        source = _SOURCES[idx % len(_SOURCES)]
        month = _MONTHS[idx % len(_MONTHS)]
        day = (idx % 27) + 1
        stage = _STAGES[idx % len(_STAGES)]
        variant = idx // (len(_DOMAINS) * len(_MECHANICS)) + 1

        card_id = f"card_kb_{idx + 1:04d}"
        name = f"{niche.title()} {mech.title()} #{idx + 1}"
        summary = f"A {mech} tailored for {customer.lower()} handling {domain_context.lower()} (cohort {variant})."
        problem = f"{pain} in {niche} workflows for {customer.lower()} (case {idx + 1})."
        url_host = {
            "hackernews": f"https://news.ycombinator.com/item?id={900000 + idx}",
            "github": f"https://github.com/community-ideas/{niche}-{idx + 1}",
            "reddit": f"https://www.reddit.com/r/{niche}/comments/p{idx + 1}/idea",
            "producthunt": f"https://www.producthunt.com/posts/{niche}-tool-{idx + 1}",
        }[source]

        cards.append(
            IdeaCard(
                id=card_id,
                name=name,
                summary=summary,
                problem=problem,
                customer=customer,
                niche_tags=[niche, _DOMAINS[(idx + 1) % len(_DOMAINS)][0]],
                stage=stage,
                funding_usd=float(50_000 * ((idx % 5) + 1)) if stage == "seed" else None,
                source=source,
                url=url_host,
                published_at=f"{month}-{day:02d}",
                fetched_at="2026-12-01",
                text=f"{name}. {summary} {problem} Focus area: {domain_context}.",
            )
        )
        idx += 1

    return cards
