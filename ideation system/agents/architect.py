"""Tech Architect — the system design and the stack that can actually ship it.

Runs in three passes rather than one, because the failure mode of a one-shot
stack memo is always the same: the model names a plausible library at a version
it half-remembers, and the number is wrong. So the agent proposes a stack from
research evidence, looks every component up in its own registry, and only then
writes the memo — with the registry's version, release date and licence in hand.

A pinned version the team can `pip install` is the whole point. A version that
merely looks right costs them the Saturday night they can least afford.
"""
from __future__ import annotations

from config import ask
from graph.state import PrizeState
from tools import (github_code, github_release, github_repos, hackernews,
                   npm_package, pypi_package, stackexchange)

from ._common import (CITE_RULE, gather, gather_parallel, make_finding,
                      parse_json, queries_for, topic_of)

SYSTEM = """You are the tech architect, fifteen years in. You have shipped
systems that survived contact with real load, and you have watched teams lose a
weekend to an auth flow nobody read the docs for.

You think in components, boundaries and data flow before you think in libraries.
You never name a tool without saying what it replaced and why. You know the
difference between a dependency that saves a day and one that costs two. You are
specific about versions, quotas, cold starts and failure modes, because that is
where builds actually die. You do not write architecture astronomy, and you do
not pad."""

# The registry a component is looked up in. Anything else is prose-only.
_LOOKUP = {"pypi": pypi_package, "npm": npm_package, "github": github_release}

PROPOSE = """Problem:
{topic}

Constraints: {constraints}

Research evidence:
{evidence}

Propose the concrete components you would build this on. Cover every layer the
system actually needs — ingestion, storage, processing/model, API, frontend,
auth, deployment, observability — but only the layers THIS problem needs.

For each component give the exact installable identifier:
  - ecosystem "pypi"   -> id is the PyPI distribution name, e.g. "fastapi"
  - ecosystem "npm"    -> id is the npm package name, e.g. "react"
  - ecosystem "github" -> id is "owner/repo", for tools with no language registry
  - ecosystem "none"   -> a hosted service or API with nothing to install

Return ONLY a JSON array, 8-14 entries, no prose:
[{{"layer": "API", "choice": "FastAPI", "ecosystem": "pypi", "id": "fastapi",
   "alternative": "Flask", "why": "one line: why this over the alternative"}}]"""

MEMO = """Problem:
{topic}

Constraints: {constraints}

Research evidence:
{evidence}

VERIFIED REGISTRY DATA — these versions were just read from PyPI, npm and
GitHub. Use these exact version strings. Do not adjust or round them, and do not
supply a version for anything absent from this block:
{versions}

Write the architecture memo. Markdown, roughly 700-900 words, in this order:

## System architecture

A plain-ASCII diagram of the components and how data moves between them. Use
only - | + > characters and box outlines so it survives a PDF export. Label each
arrow with what actually crosses it (the payload, not "data").

Then one paragraph on the request path end to end: what happens from the user's
action to the response they see, naming the component that does each step.

## Components

A markdown table: | Component | Responsibility | Talks to | Failure mode |
One row per box in the diagram. "Failure mode" is what the user sees when that
component is down, not the exception class.

## Stack

A markdown table: | Layer | Choice | Version | Why this over the alternative | Watch out for |
- Version comes from the VERIFIED REGISTRY DATA block, verbatim, with its [S#]
  tag. Write "n/a" for hosted services and "unverified" for anything you name
  that is not in that block.
- "Why this over the alternative" must name the alternative you rejected.
- "Watch out for" is the concrete operational catch: a quota, a cold start, a
  breaking change, a licence, a platform gap.

## Data model

The 3-6 core entities and their key fields, and where each is persisted. A
sketch, not a full schema.

## Integration traps

The things that will eat hours: auth flows, rate limits, cold starts, model
latency, CORS, native build steps. Each with the hour cost you would budget and
how you would sidestep it.

## Build order

The dependency order the components must be built in, and the earliest point a
demo path runs end to end.

## Hard no

What sounds strong in a pitch but cannot ship in this window, and the cheaper
substitute that demos the same idea.
{cite_rule}"""


def _verify(components: list[dict], sources: list[dict]) -> tuple[str, list[dict]]:
    """Look every proposed component up in its own registry.

    Only the lookups matter here, and they are pure network I/O, so they run
    concurrently — a dozen registry calls cost about as long as the slowest one.
    """
    calls = []
    for c in components:
        eco, ident = str(c.get("ecosystem", "")).lower(), str(c.get("id", "")).strip()
        if ident and eco in _LOOKUP:
            calls.append((_LOOKUP[eco], ident))
    if not calls:
        return "(no components were verifiable against a registry)", sources
    block, sources = gather_parallel(calls, sources)
    return block, sources


def architect_node(state: PrizeState) -> dict:
    print("[2/7] Tech Architect — system design + verified stack…")
    topic = topic_of(state)
    constraints = state.get("context") or "standard hackathon (assume 24-48h, small team)"

    qs = queries_for("architect", topic,
                     "implementation stack, system architecture, known integration problems", 3)
    calls = [(github_repos, qs[0]), (stackexchange, qs[0]), (github_code, qs[-1])]
    if len(qs) > 1:
        calls.extend([(stackexchange, qs[1]), (hackernews, qs[1])])
    evidence, sources = gather_parallel(calls)

    # Pass 1 — propose a stack from the evidence.
    proposal = ask("architect", SYSTEM, PROPOSE.format(
        topic=topic, constraints=constraints, evidence=evidence[:9000]))
    components = [c for c in parse_json(proposal, []) if isinstance(c, dict)][:14]
    print(f"  [architect] proposed {len(components)} components — verifying against registries")

    # Pass 2 — replace remembered versions with registry facts.
    versions, sources = _verify(components, sources)
    verified = versions.count("[S")
    print(f"  [architect] {verified} component version(s) confirmed")

    # Pass 3 — write the memo against verified data.
    summary = ask("architect", SYSTEM, MEMO.format(
        topic=topic, constraints=constraints, evidence=evidence[:6000],
        versions=versions[:3500], cite_rule=CITE_RULE))
    return {"findings": [make_finding("architect", summary, sources)]}
