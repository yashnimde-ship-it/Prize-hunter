"""Innovation Agent (Mistral Large) — semantic exploration, then candidate ideas.

Runs twice in the graph: once in the research fan-out (`innovation_node`) to
find non-obvious adjacent work, and once after (`ideate_node`) to turn the whole
team's findings into concrete competing candidates. It also owns the rebuttal
turn in the debate loop.
"""
from __future__ import annotations

import json
import re

from config import ask
from graph.state import PrizeState
from tools import exa_search

from ._common import (CITE_RULE, gather, make_finding, parse_json, queries_for,
                      topic_of)

SYSTEM = """You are the innovation agent. You find the angle nobody else sees by
importing ideas from adjacent fields. You are creative but not delusional —
every idea you propose must survive a hostile engineer's questions."""

IDEATE_SYSTEM = """You are the innovation agent turning team research into
concrete, competing hackathon candidates. Each candidate must be specific enough
to build, and different enough from the others to be a real choice — not three
flavours of the same idea. Output valid JSON only."""


def innovation_node(state: PrizeState) -> dict:
    print("[2/7] Innovation Agent — adjacent-field exploration…")
    topic = topic_of(state)
    qs = queries_for("innovation", topic, "unexpected analogous solutions from other domains", 3)
    evidence, sources = gather([(exa_search, q) for q in qs])
    summary = ask("innovation", SYSTEM, f"""Problem:
{topic}

Semantic scan of adjacent work:
{evidence[:8000]}

Write an angles memo (max 350 words):
- **Cross-domain transfers**: 3 mechanisms from unrelated fields that apply here
- **Reframes**: 2 ways to restate the problem that make it easier or more impressive
- **Unfair advantages**: what a small team can do that an incumbent structurally cannot
{CITE_RULE}""")
    return {"findings": [make_finding("innovation", summary, sources)]}


def _findings_digest(state: PrizeState, per: int = 1400) -> str:
    return "\n\n".join(f"### {f['agent']}\n{f['summary'][:per]}"
                       for f in state.get("findings", []))


def _brief_excerpt(state: PrizeState, sections: tuple[str, ...]) -> str:
    """Pull named '## <section>' blocks out of the brief.

    Blind truncation used to cut the brief off mid-way, and the sections that
    matter most here — Hidden constraints, Failure modes — are the LAST ones the
    supervisor writes, so they were the first to be dropped.
    """
    brief = state.get("brief", "") or ""
    if not brief:
        return "(no brief available)"
    out = []
    for want in sections:
        m = re.search(rf"^#{{1,4}}\s*{re.escape(want)}\s*$(.*?)(?=^#{{1,4}}\s|\Z)",
                      brief, re.S | re.M | re.I)
        if m and m.group(1).strip():
            out.append(f"## {want}\n{m.group(1).strip()}")
    return "\n\n".join(out) if out else brief[:1500]


def ideate_node(state: PrizeState) -> dict:
    print("\n[4/7] Innovation Agent — generating candidate solutions…")
    constraints = _brief_excerpt(state, ("Hidden constraints", "Failure modes", "Judging criteria"))
    raw = ask("innovation", IDEATE_SYSTEM, f"""Problem:
{topic_of(state)}

What the team must design around (from the brief):
{constraints}

Team research:
{_findings_digest(state)}

Generate exactly 3 genuinely different candidate solutions.

Every candidate must be designed against the constraints and failure modes named
above. In each candidate's "risks" field, name the specific failure mode(s) from
the brief it avoids and say HOW it avoids them — not a generic risk statement.

Return ONLY a JSON array:
[{{"id":"A","name":"short memorable name",
   "pitch":"2-3 sentences a judge would repeat to another judge",
   "why_wins":"the specific reason this beats the field, tied to the research",
   "stack":"concrete tools/APIs/models",
   "risks":"named failure mode(s) from the brief + how this design avoids them"}}]""")
    fallback = [{"id": "A", "name": "Baseline solution",
                 "pitch": raw[:400] or "Model output could not be parsed.",
                 "why_wins": "n/a", "stack": "n/a", "risks": "idea generation failed to parse"}]
    cands = parse_json(raw, fallback)
    if isinstance(cands, dict):
        cands = cands.get("candidates", cands) if "candidates" in cands else [cands]
    if not isinstance(cands, list) or not cands:
        cands = fallback
    cands = [c for c in cands if isinstance(c, dict)] or fallback
    # No previous round, so ids are assigned fresh as A/B/C and fields flattened.
    cands = _stabilise_ids(cands, [])
    print(f"      → {len(cands)} candidates: {', '.join(str(c['name']) for c in cands)}")
    return {"candidates": cands[:3]}


def _stabilise_ids(revised: list[dict], previous: list[dict]) -> list[dict]:
    """Force revised candidates back onto the previous id set, in order.

    Models drift here badly — observed A,B,C turning into A,B,D and A,D,E between
    rounds. The judge matches its scores to candidates by id, so a drifted id
    silently resolves to the wrong winner.
    """
    prior_ids = [c.get("id") for c in previous if c.get("id")] or \
                [chr(65 + i) for i in range(len(revised))]
    out = []
    for i, c in enumerate(revised):
        want = prior_ids[i] if i < len(prior_ids) else chr(65 + i)
        if c.get("id") != want:
            print(f"      [ids] {c.get('id')!r} → {want!r} ({str(c.get('name'))[:40]})")
            c["id"] = want
        for k in ("name", "pitch", "why_wins", "stack", "risks"):
            c.setdefault(k, "")
            if isinstance(c[k], (dict, list)):     # models nest these as objects
                c[k] = json.dumps(c[k], ensure_ascii=False)
        out.append(c)
    return out


def rebut_node(state: PrizeState) -> dict:
    """Innovation defends and *revises* the candidates against the critic's attack."""
    rnd = state.get("round", 0)
    print(f"[5/7] Innovation Agent — rebuttal, round {rnd}…")
    last_critique = next((d["content"] for d in reversed(state.get("debate", []))
                          if d["role"] == "critic"), "")
    cands = state.get("candidates", [])
    constraints = _brief_excerpt(state, ("Hidden constraints", "Failure modes"))
    raw = ask("innovation", IDEATE_SYSTEM, f"""Problem: {topic_of(state)}

Constraints and failure modes from the brief:
{constraints}

Current candidates:
{cands}

The critic attacked them:
{last_critique[:4000]}

Where the critic is RIGHT, you must make a STRUCTURAL fix — change the algorithm,
the scope, or the stack so the flaw no longer exists. Rewording the pitch around a
flaw, or adding a caching/optimisation note that leaves the underlying logic
untouched, does NOT count as fixing it. Where the critic is wrong, defend with a
reason. Kill any candidate that cannot be saved and replace it with a better one.

KEEP THE IDS STABLE: the candidate you return as "A" must be the revision of the
candidate that came in as "A". Never renumber or introduce new letters — if you
replace a candidate outright, it keeps the id of the one it replaced. The critic
and judge refer to candidates by id, and drifting ids break that chain.

The critic — not you — decides whether your fix counts, so make the change real
rather than persuasive.

Return ONLY a JSON object:
{{"candidates":[{{"id":"A","name":"...","pitch":"...","why_wins":"...",
                "stack":"...","risks":"..."}}],
  "resolution_note":"which flaw you fixed and the structural change that fixed it"}}""")

    # parse_json returns the outermost value, so the wrapper object wins over its
    # own inner "candidates" list. A model that ignores the wrapper still yields
    # a bare list, handled below.
    payload = parse_json(raw, {})

    note = ""
    if isinstance(payload, dict) and "candidates" in payload:
        revised = payload.get("candidates")
        note = str(payload.get("resolution_note", ""))[:500]
    else:
        # Model ignored the wrapper and returned a bare array (or parsing failed).
        revised = payload if isinstance(payload, list) else parse_json(raw, cands)

    if isinstance(revised, dict):
        revised = [revised]
    if not revised or not isinstance(revised, list):
        revised = cands
    revised = [c for c in revised if isinstance(c, dict)] or cands
    revised = _stabilise_ids(revised, cands)

    if note:
        print(f"      → claimed fix: {note[:90]}")
    return {
        "candidates": revised[:3],
        "debate": [{"round": rnd, "role": "innovation", "content": raw[:4000]}],
        "round": rnd + 1,
    }
