"""Shared LangGraph state.

`findings` and `debate` use additive reducers so the parallel research fan-out
and the multi-round debate can append concurrently without clobbering.
"""
from __future__ import annotations

import operator
from typing import Annotated, TypedDict


class Finding(TypedDict):
    agent: str                 # which agent produced it
    summary: str               # the agent's analysis, with [S#] citations
    sources: list[dict]        # {label, title, url, meta, tool} per [S#] tag
    uncited: list[str]         # numeric claims with no traceable source


class Candidate(TypedDict):
    id: str
    name: str
    pitch: str
    why_wins: str
    stack: str
    risks: str


class Critique(TypedDict):
    round: int
    role: str         # critic | innovation
    content: str


class Score(TypedDict):
    candidate_id: str
    name: str
    criteria: dict[str, float]  # axes from the brief, averaged across the panel
    total: float                # weighted by the brief's own percentages, 0-10
    flat_total: float           # unweighted, for comparison
    spread: float               # max-min across judges = disagreement
    rationale: str


class PrizeState(TypedDict, total=False):
    # inputs
    problem_statement: str
    context: str                 # track, prize, duration, team, constraints
    max_rounds: int
    concise: bool                # /concise — also emit the plain-language rewrite

    # pipeline
    brief: str                   # supervisor's structured decomposition
    findings: Annotated[list[Finding], operator.add]
    candidates: list[Candidate]
    debate: Annotated[list[Critique], operator.add]
    round: int
    flaw_resolved: bool           # did the last rebuttal structurally fix the flaw?
    scores: list[Score]
    judge_panel: list[dict]       # per-judge raw rows, before averaging
    weights: dict[str, float]     # normalised rubric weights actually applied
    winner: Candidate
    final_report: str
    scaffold: dict                # {tree, files[], setup[], run[], first_hour}
    concise_report: str           # plain-language rewrite, only when concise=True
