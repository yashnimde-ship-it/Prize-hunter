"""Supervisor (OpenRouter/DeepSeek) — decomposes the problem statement before anyone researches."""
from __future__ import annotations

from config import ask
from graph.state import PrizeState

from ._common import topic_of

SYSTEM = """You are the supervisor of a hackathon-winning team.
You decompose a problem statement into a research brief. You are precise and
sceptical: you name the unstated assumptions and the real judging criteria.
Never propose solutions at this stage — the team hasn't researched yet."""


def brief_node(state: PrizeState) -> dict:
    print("\n[1/7] Supervisor — decomposing the problem statement…")
    brief = ask("supervisor", SYSTEM, f"""Problem statement:
{topic_of(state)}

Produce a research brief with these sections (markdown, tight, no padding):

## Real problem
What is actually being asked, beneath the buzzwords? Who hurts and how much?

## Hidden constraints
What does the statement assume or forbid without saying so?

## Judging criteria
What will judges most likely reward for this track? Weight them.

## Research questions
5 specific questions the team must answer to win.

## Failure modes
The 3 most likely ways a team loses this track.""")
    return {"brief": brief, "round": 0}
