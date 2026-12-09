"""Deep-read pass — the only agent that reads a source in full.

Everyone else reasons over 320-character snippets, which is how a benchmark
figure ends up paraphrased instead of quoted. This node picks the highest-value
URLs the team already found, scrapes them to full text, and uses that to answer
the five "Research questions" the supervisor writes and nobody was answering.
"""
from __future__ import annotations

import re

from config import ask
from graph.state import PrizeState
from tools import firecrawl_scrape, tavily_search

from ._common import CITE_RULE, gather_parallel, make_finding, topic_of

SYSTEM = """You are the deep-research agent. You have full page text, not
snippets, so you are the team's last line of defence against a number that was
half-remembered. Quote figures exactly as they appear in the source. If the text
does not answer a question, say so plainly — a documented unknown is a finding,
and the team can plan around it. A confident guess cannot be planned around."""

MAX_SCRAPES = 3


def _research_questions(brief: str) -> list[str]:
    m = re.search(r"^#{1,4}\s*Research questions\s*$(.*?)(?=^#{1,4}\s|\Z)",
                  brief or "", re.S | re.M | re.I)
    if not m:
        return []
    qs = [re.sub(r"^[\d\.\)\-\*\s]+", "", ln).strip()
          for ln in m.group(1).splitlines() if ln.strip()]
    return [q for q in qs if len(q) > 15][:5]


def _pick_urls(state: PrizeState) -> list[str]:
    """Prefer sources the research/architect agents surfaced, skip dead ends."""
    seen: list[str] = []
    ranked: list[str] = []
    for agent in ("research", "architect", "competitors", "trends", "innovation"):
        for f in state.get("findings", []):
            if f["agent"] != agent:
                continue
            for s in f.get("sources", []):
                url = (s.get("url") or "").strip()
                if not url or url in seen:
                    continue
                seen.append(url)
                # PDFs and bare arXiv abstracts scrape poorly; prefer real pages.
                if url.endswith(".pdf"):
                    continue
                ranked.append(url)
    return ranked[:MAX_SCRAPES]


def deep_dive_node(state: PrizeState) -> dict:
    print("\n[3/7] Deep Read — full-text pass on top sources…")
    questions = _research_questions(state.get("brief", ""))
    urls = _pick_urls(state)
    print(f"      → {len(questions)} research question(s), scraping {len(urls)} source(s)")

    calls = [(firecrawl_scrape, u) for u in urls]
    if questions:
        # One targeted search per unanswered question, in the same parallel batch.
        calls += [(tavily_search, q[:120]) for q in questions[:2]]
    evidence, sources = gather_parallel(calls)

    qblock = "\n".join(f"{i}. {q}" for i, q in enumerate(questions, 1)) or \
        "(the brief listed none — extract the 3 decisions this build hinges on instead)"

    summary = ask("deepdive", SYSTEM, f"""Problem: {topic_of(state)}

THE QUESTIONS THE TEAM MUST ANSWER TO WIN:
{qblock}

FULL-TEXT EVIDENCE:
{evidence[:14000]}

Answer each question above, in order, under its own heading. For each:
- **Answer**: the direct answer, with exact figures quoted from the source
- **Confidence**: high / medium / low, and what would raise it
- If the evidence does not answer it: write "UNRESOLVED" and say precisely what
  the team must test or measure themselves in the first two hours.

Then close with:
- **Decisions this settles**: what the team no longer has to argue about
- **Still open**: what remains genuinely unknown
{CITE_RULE}""")
    return {"findings": [make_finding("deep_read", summary, sources)]}
