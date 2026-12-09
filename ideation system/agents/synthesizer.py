"""Synthesizer (Groq gpt-oss-120b) — turns the winner into an executable build plan."""
from __future__ import annotations

from config import ask
from graph.state import PrizeState

from ._common import topic_of

SYSTEM = """You are the synthesizer. You write the final battle plan the team
executes at 2am. Concrete over clever: real file names, real APIs, real hours.
Every claim you make must trace back to the team's research."""


def synthesize_node(state: PrizeState) -> dict:
    print("\n[7/7] Synthesizer — writing the final battle plan…")
    # The architect's memo is the source for the architecture and stack
    # sections, tables and all. Clipping it to the same 1200 chars as every
    # other finding is what used to reduce "## Stack" to a guessed bullet list.
    all_findings = state.get("findings", [])
    architecture = "\n\n".join(f["summary"] for f in all_findings
                                if f["agent"] == "architect")
    findings = "\n\n".join(f"### {f['agent']}\n{f['summary'][:1200]}"
                            for f in all_findings if f["agent"] != "architect")
    critiques = "\n\n".join(f"[{d['role']} r{d['round']}]\n{d['content'][:900]}"
                            for d in state.get("debate", []))
    report = ask("synthesizer", SYSTEM, f"""Problem statement:
{topic_of(state)}

WINNING SOLUTION:
{state.get('winner', {})}

Judge scores:
{state.get('scores', [])}

Team research:
{findings[:7000]}

ARCHITECT'S MEMO - the verified system design. Its versions were read from PyPI,
npm and GitHub, so carry them across verbatim with their [S#] tags rather than
restating them from memory:
{architecture[:9000]}

Debate highlights:
{critiques[:4000]}

Write the final battle plan in markdown:

# <Solution name>

## The pitch
The 30-second version a judge repeats to another judge.

## Why this wins
3 bullets tied to specific research findings and the judging criteria.

## What we build
The demo path, end to end. Be concrete about what the user sees.

## System architecture
Carry the architect's ASCII component diagram across intact, then the paragraph
walking the request path end to end. Do not redraw it from your own idea of the
system - the diagram is the design that was researched.

## Components
The architect's component table: | Component | Responsibility | Talks to | Failure mode |

## Stack
The architect's stack table, verbatim, including the verified versions and their
[S#] tags: | Layer | Choice | Version | Why this over the alternative | Watch out for |
Never invent a version. If the memo says "unverified", keep it that way.

## Data model
The core entities, their key fields and where each is persisted.

## Build timeline
Hour-by-hour blocks for the hackathon window, with the demo-ready checkpoint marked.

## Scope discipline
MUST HAVE / NICE TO HAVE / EXPLICITLY NOT DOING.

## Known risks
Each risk with its mitigation and a fallback if it fails on stage.

## Demo script
The 3-minute run of show, beat by beat, ending on the wow moment.""")
    return {"final_report": report}
