"""Competitor Analyst (Mistral Small) — what already exists, and how to beat it."""
from __future__ import annotations

from config import ask
from graph.state import PrizeState
from tools import github_repos, serper_search

from ._common import CITE_RULE, gather, make_finding, queries_for, topic_of

SYSTEM = """You are the competitor analyst. You find what already exists —
products, startups, and previous hackathon winners — and you are blunt about
whether an idea is already taken. Your value is preventing the team from
building something a judge has seen five times today."""


def competitors_node(state: PrizeState) -> dict:
    print("[2/7] Competitor Analyst — existing products + prior winners…")
    topic = topic_of(state)
    qs = queries_for("competitors", topic, "existing products, startups, past hackathon winners", 3)
    calls = [(serper_search, q) for q in qs]
    calls.append((github_repos, qs[0]))
    evidence, sources = gather(calls)
    summary = ask("competitors", SYSTEM, f"""Problem:
{topic}

Market scan:
{evidence[:9000]}

Write a competitive memo (max 350 words):
- **Already exists**: name the real products/projects and what each does well
- **Their weakness**: the specific gap each one leaves open
- **Overdone angles**: submissions judges are sick of for this problem
- **Open lane**: the positioning still available to a hackathon team, stated in one sentence
{CITE_RULE}""")
    return {"findings": [make_finding("competitors", summary, sources)]}
