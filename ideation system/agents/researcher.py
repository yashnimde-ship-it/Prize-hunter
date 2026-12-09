"""Research Agent (Cohere) — deep domain + academic grounding."""
from __future__ import annotations

from config import ask
from graph.state import PrizeState
from tools import arxiv_search, semantic_scholar, tavily_search

from ._common import CITE_RULE, gather, make_finding, queries_for, topic_of

SYSTEM = """You are the research agent. You ground the team in what is already
known: established techniques, published results, and hard numbers. You cite
what you actually found and you say plainly when the evidence is thin."""


def research_node(state: PrizeState) -> dict:
    print("[2/7] Research Agent — papers + domain evidence…")
    topic = topic_of(state)
    qs = queries_for("research", topic, "core techniques and published evidence", 3)
    evidence, sources = gather(
        [(tavily_search, qs[0])]
        + [(arxiv_search, q) for q in qs[:2]]
        + [(semantic_scholar, qs[-1])]
    )
    summary = ask("research", SYSTEM, f"""Problem:
{topic}

Team brief:
{state.get('brief', '')[:2000]}

Evidence gathered:
{evidence[:9000]}

Write a research findings memo (max 400 words):
- **Known-good approaches**: techniques with real published backing
- **Hard numbers**: any benchmark, accuracy, cost or latency figure worth quoting to judges
- **Gaps**: what nobody has solved yet — this is where the prize lives
- **Evidence quality**: rate it weak/medium/strong and say why
{CITE_RULE}""")
    return {"findings": [make_finding("research", summary, sources)]}
