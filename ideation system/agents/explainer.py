"""Explainer — the same solution, rewritten so a non-technical reader gets it.

Runs only when the user passes /concise. It does not re-decide anything: the
winner, stack, architecture and research findings are already settled. Its whole
job is translation — same concepts, same workflow, one page, plain words, with an
analogy per idea that a teammate, a sponsor or a parent could follow.

The pitch is deliberately omitted here: the detailed report already carries it,
and this document is for understanding, not persuading.
"""
from __future__ import annotations

from config import ask
from graph.state import PrizeState

from ._common import topic_of

SYSTEM = """You explain technical work to smart people who are not engineers.

How you write:
- Short sentences. Everyday words. If a technical term is unavoidable, define it
  the first time in five words or fewer, inline.
- One analogy per major concept, drawn from ordinary life — post offices, kitchens,
  libraries, traffic, luggage. The analogy must map STRUCTURALLY to the mechanism,
  not just sound friendly. If an analogy would mislead, drop it and say the plain
  fact instead.
- No marketing voice. No "revolutionary", "cutting-edge", "seamless", "unlock".
  No exclamation marks. You are explaining, not selling.
- Never introduce a fact, number or component that is not in the source material.
  If something is genuinely unknown, say "not decided yet".
- Keep the whole document under 800 words. Brevity is the point — a reader should
  finish it, not survive it."""


def _digest(state: PrizeState, limit: int = 900) -> str:
    return "\n\n".join(f"[{f['agent']}]\n{f['summary'][:limit]}"
                       for f in state.get("findings", []))


def explain_node(state: PrizeState) -> dict:
    print("\n[9/9] Explainer — plain-language rewrite…")
    winner = state.get("winner", {})
    scaffold = state.get("scaffold") or {}
    tree = scaffold.get("tree", "")
    files = ", ".join(f["path"] for f in scaffold.get("files", [])) or "none yet"

    report = ask("explainer", SYSTEM, f"""Rewrite the following solution for a
non-technical reader. Same concepts, same workflow, far fewer words.

THE PROBLEM STATEMENT:
{topic_of(state)}

THE CHOSEN SOLUTION:
{winner}

THE FULL TECHNICAL PLAN (your source of truth — do not add to it):
{(state.get('final_report') or '')[:7000]}

WHAT THE RESEARCH FOUND:
{_digest(state)[:4000]}

STARTER CODE ALREADY GENERATED: {tree}
Files: {files}

Produce EXACTLY these sections, in this order, and nothing else:

# <Solution name> — in plain English

## The problem
What is broken today, and who it hurts. 3 sentences maximum, zero jargon.
Then one line starting with "**Think of it like:**" giving the analogy.

## What we are building
What the thing actually is and what it does. 3-4 sentences.
Then one line starting with "**Think of it like:**".

## How it works, step by step
4 to 6 numbered steps following one request or one piece of data through the
system, start to finish. One plain sentence each — a reader should be able to
retell this from memory afterwards.

## The moving parts
A markdown table with exactly these columns:
| Part | What it does | Everyday equivalent |
One row per major component. Keep each cell under 12 words.

## Why we built it this way
The 3 biggest design decisions. For each, one line:
**Chose X over Y** — because <plain reason>. Trade-off: <what we gave up>.

## What the research told us
3-4 bullets. Findings that changed the design, in plain words. Keep any figure
and its [S#] tag exactly as written in the source; drop the bullet entirely if it
has no figure worth repeating.

## What could go wrong
The 2-3 real risks, each with the backup plan, one line each.

## Words you might not know
Only terms actually used above. Format: **term** — one short line. Maximum 6.""")
    return {"concise_report": report}
