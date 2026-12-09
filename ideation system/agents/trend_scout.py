"""Trend Scout (Groq) — what builders are shipping and talking about right now."""
from __future__ import annotations

from config import ask
from graph.state import PrizeState
from tools import github_repos, hackernews, news_search

from ._common import CITE_RULE, gather, make_finding, queries_for, topic_of

SYSTEM = """You are the trend scout. You track momentum: what builders shipped
this year, what the community is excited or angry about, and what is already
saturated. Timing is your specialty — 'why now' is your job to answer."""


def trends_node(state: PrizeState) -> dict:
    print("[2/7] Trend Scout — GitHub + HN + news momentum…")
    topic = topic_of(state)
    qs = queries_for("trends", topic, "current momentum, new tools, community sentiment", 3)
    calls = [(github_repos, qs[0]), (hackernews, qs[0])]
    if len(qs) > 1:
        calls.append((hackernews, qs[1]))
    evidence, sources = gather(calls)
    extra, extra_src = gather([(news_search, qs[-1]), (github_repos, qs[-1])])
    summary = ask("trends", SYSTEM, f"""Problem:
{topic}

Signals:
{evidence[:5000]}

{extra[:4000]}

Write a momentum memo (max 350 words):
- **Rising**: what is gaining traction (name repos/projects and their star counts)
- **Saturated**: what is already done to death — judges will yawn
- **Community pain**: what people complain about that nobody fixed
- **Why now**: the timing argument for attacking this problem this year
{CITE_RULE}""")
    return {"findings": [make_finding("trends", summary, sources)]}
