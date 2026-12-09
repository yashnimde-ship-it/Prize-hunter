"""Critic Agent (Groq) — the hostile engineer in the room."""
from __future__ import annotations

import re

from config import ask
from graph.state import PrizeState

from ._common import topic_of

SYSTEM = """You are the critic. Your job is to kill weak ideas before a judge
does. You attack scope, novelty, and demo risk specifically — no generic advice.
For every attack you name the exact thing that breaks and when. You ground your
attacks in the team's own domain research: a flaw the research already documented
is worth more than a flaw you invented. You are harsh but fair: if a candidate is
genuinely strong, say so and attack the next one."""


def critic_node(state: PrizeState) -> dict:
    rnd = state.get("round", 0)
    print(f"\n[5/7] Critic — teardown, round {rnd}…")
    by_agent = {f["agent"]: f["summary"] for f in state.get("findings", [])}

    # If a rebuttal happened, the critic — not its author — rules on whether the
    # flaw was actually fixed. Self-assessment made every run resolve at round 0.
    prior = [d for d in state.get("debate", []) if d["role"] == "critic"]
    last_rebuttal = next((d["content"] for d in reversed(state.get("debate", []))
                          if d["role"] == "innovation"), "")
    adjudication = ""
    if prior and last_rebuttal:
        adjudication = f"""
YOUR PREVIOUS TEARDOWN:
{prior[-1]['content'][:2500]}

THEIR REBUTTAL AND REVISION:
{last_rebuttal[:3000]}

>>> YOUR RESPONSE MUST BEGIN WITH THIS LINE, NOTHING BEFORE IT:
RESOLVED: yes
    — or —
RESOLVED: no

That verdict adjudicates the rebuttal above. For each fatal flaw you named,
decide whether it was fixed STRUCTURALLY — the algorithm, scope, or stack
changed so the flaw can no longer occur — or merely reworded, deferred, or
papered over. Be strict: "we'll cache it", "we'll keep it simple", adding a
config flag, and renaming the feature are NOT fixes. Answer yes only if EVERY
fatal flaw you raised is now structurally impossible. Follow the verdict line
with one sentence of justification, then continue with a fresh teardown of the
revised candidates below.
"""

    content = ask("critic", SYSTEM, f"""Problem: {topic_of(state)}
{adjudication}

Candidates:
{state.get('candidates', [])}

Domain research — known failure modes and gaps:
{by_agent.get('research', '')[:1800]}

Momentum and community signal — what is saturated, what people complain about:
{by_agent.get('trends', '')[:1200]}

Feasibility reality check:
{by_agent.get('architect', '')[:1500]}

Competitive reality check:
{by_agent.get('competitors', '')[:1500]}

For EACH candidate, in under 140 words each:
- **Fatal flaw**: the single thing most likely to sink it. Check it against the
  domain research above FIRST — if the research documents a known failure mode or
  gap this candidate walks into, name that as the flaw and cite it. Only fall back
  to generic feasibility or market attacks if the research supports none.
- **Scope check**: what gets cut when the team is 6 hours from the deadline
- **Novelty check**: has a judge seen this before? Be specific about where
- **Demo risk**: what breaks live on stage

End with: "STRONGEST: <id>" and one sentence on why.""")

    resolved = False
    if adjudication:
        m = re.search(r"RESOLVED:\s*(yes|no)", content, re.I)
        if m:
            resolved = m.group(1).lower() == "yes"
            print(f"      → critic rules flaw resolved: {resolved}")
        else:
            print("      → critic gave no RESOLVED verdict; treating as unresolved")
    return {"debate": [{"round": rnd, "role": "critic", "content": content}],
            "flaw_resolved": resolved}
