"""Judge panel — three independent judges, weighted by the brief's own rubric.

Two things were wrong with the single judge: it extracted the rubric weights and
then summed the axes flat (so a 40% axis counted the same as a 10% one), and one
model scoring once implies a precision it does not have.
"""
from __future__ import annotations

import re
import statistics

from config import ask
from graph.state import PrizeState

from ._common import parse_json, topic_of

DEFAULT_CRITERIA = ("innovation", "feasibility", "impact", "wow")

PANEL = {
    "judge_eng": ("the engineering judge", """You are the engineering judge. You
have built systems like this and you can smell a demo that only works on the
presenter's laptop. You reward provable mechanism over ambition and you discount
any claim the team cannot show running."""),
    "judge_prod": ("the product judge", """You are the product judge. You care who
actually has this problem, whether the demo makes the value obvious in 60
seconds, and whether anyone would use it on Monday. You discount clever
internals that no user ever perceives."""),
    "judge_res": ("the research judge", """You are the research judge. You have
read the literature and you know which ideas are genuinely new versus repackaged.
You reward a real insight and you are unmoved by engineering polish applied to a
solved problem."""),
}

SYSTEM_TAIL = """
Candidates must end up with genuinely different scores: if two look equal, find
the axis that separates them and score it honestly. Output valid JSON only."""


def _slug(name: str) -> str:
    s = re.sub(r"\(.*?\)", "", str(name)).strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s or "criterion"


def _fmt_candidates(cands: list[dict]) -> str:
    out = []
    for c in cands:
        out.append(
            f"### {c.get('id')}. {c.get('name')}\n"
            f"- Pitch: {c.get('pitch')}\n"
            f"- Why it wins: {c.get('why_wins')}\n"
            f"- Stack: {c.get('stack')}\n"
            f"- Risks: {c.get('risks')}")
    return "\n\n".join(out) or "(no candidates)"


def _critic_verdict(state: PrizeState) -> str:
    for d in reversed(state.get("debate", [])):
        if d["role"] != "critic":
            continue
        m = re.search(r"STRONGEST:\s*\**([A-Z])", d["content"])
        if m:
            return (f"\nThe team's critic, after tearing all of them apart, rated "
                    f"candidate {m.group(1)} the strongest. Weigh that as one "
                    f"informed opinion; if you disagree, say why in your rationale.")
    return ""


def _score_one(role: str, persona: str, state: PrizeState, cands: list[dict],
               debate: str) -> list[dict]:
    raw = ask(role, persona + SYSTEM_TAIL, f"""Problem: {topic_of(state)}

Team research brief (contains this track's judging criteria and their weights):
{state.get('brief', '')[:3000]}

Candidates:
{_fmt_candidates(cands)}

Team debate transcript:
{debate[:7000]}
{_critic_verdict(state)}

STEP 1 — Extract the rubric from the brief's "## Judging criteria" section: the
axes AND the percentage weight attached to each. Use those exact axes. ONLY if
the brief names none, fall back to innovation/feasibility/impact/wow at 25% each.

STEP 2 — Score every candidate 1-10 on each axis, judging from your own
perspective as {persona.strip().splitlines()[0][:60]}

Report the weights you extracted so the team can check the arithmetic.
Use short snake_case criterion keys. Return ONLY a JSON object:
{{"weights":{{"<criterion>":40,"<criterion>":30}},
  "scores":[{{"candidate_id":"A","name":"...",
              "criteria":{{"<criterion>":8}},
              "rationale":"what you actually think, 2 sentences"}}]}}""")

    payload = parse_json(raw, {})
    weights, rows = {}, []
    if isinstance(payload, dict):
        weights = payload.get("weights") if isinstance(payload.get("weights"), dict) else {}
        rows = payload.get("scores") if isinstance(payload.get("scores"), list) else []
    elif isinstance(payload, list):
        rows = payload

    clean = []
    for s in rows:
        if not isinstance(s, dict):
            continue
        crit = s.get("criteria")
        if not isinstance(crit, dict) or not crit:
            skip = {"total", "candidate_id", "id", "score"}
            crit = {k: v for k, v in s.items()
                    if k not in skip and isinstance(v, (int, float))
                    and not isinstance(v, bool)}
        crit = {_slug(k): float(v) for k, v in crit.items()
                if isinstance(v, (int, float)) and not isinstance(v, bool)}
        if not crit:
            continue
        clean.append({"candidate_id": s.get("candidate_id") or s.get("id"),
                      "name": s.get("name", ""), "criteria": crit,
                      "rationale": str(s.get("rationale", ""))[:400], "judge": role})
    return [{"weights": {_slug(k): float(v) for k, v in weights.items()
                         if isinstance(v, (int, float))}}, *clean]


def _normalise_weights(weights: dict, axes: list[str]) -> dict:
    """Fall back to equal weighting, and always normalise to sum 1.0."""
    w = {a: float(weights.get(a, 0) or 0) for a in axes}
    total = sum(w.values())
    if total <= 0:
        return {a: 1 / len(axes) for a in axes} if axes else {}
    return {a: v / total for a, v in w.items()}


def judge_node(state: PrizeState) -> dict:
    print("\n[6/7] Judge Panel — three independent judges scoring…")
    debate = "\n\n".join(f"[round {d['round']} · {d['role']}]\n{d['content'][:1000]}"
                         for d in state.get("debate", []))
    cands = state.get("candidates", [])

    panel_rows, weight_votes = [], []
    for role, (label, persona) in PANEL.items():
        result = _score_one(role, persona, state, cands, debate)
        weight_votes.append(result[0].get("weights", {}))
        rows = result[1:]
        print(f"      · {label:22} scored {len(rows)} candidate(s)")
        panel_rows += rows

    if not panel_rows:
        print("      → panel produced no parsable scores; defaulting to first candidate")
        return {"scores": [], "judge_panel": [], "winner": cands[0] if cands else {}}

    # Axes: keep first-seen order across the panel.
    axes: list[str] = []
    for r in panel_rows:
        for k in r["criteria"]:
            if k not in axes:
                axes.append(k)

    merged: dict[str, float] = {}
    for votes in weight_votes:
        for k, v in (votes or {}).items():
            if k in axes:
                merged[k] = merged.get(k, 0.0) + v
    weights = _normalise_weights(merged, axes)

    # Aggregate per candidate across judges.
    by_cand: dict[str, list[dict]] = {}
    for r in panel_rows:
        by_cand.setdefault(str(r["candidate_id"]), []).append(r)

    scores = []
    for cid, rows in by_cand.items():
        mean_crit = {}
        for a in axes:
            vals = [r["criteria"][a] for r in rows if a in r["criteria"]]
            if vals:
                mean_crit[a] = round(statistics.mean(vals), 2)
        weighted = round(sum(mean_crit.get(a, 0) * weights.get(a, 0) for a in axes), 2)
        totals = [sum(r["criteria"].get(a, 0) * weights.get(a, 0) for a in axes)
                  for r in rows]
        spread = round(max(totals) - min(totals), 2) if len(totals) > 1 else 0.0
        scores.append({
            "candidate_id": cid,
            "name": rows[0]["name"] or next((c.get("name") for c in cands
                                             if c.get("id") == cid), cid),
            "criteria": mean_crit,
            "total": weighted,                      # weighted, 0-10
            "flat_total": round(sum(mean_crit.values()), 2),
            "spread": spread,                       # judge disagreement
            "rationale": " | ".join(f"{r['judge'].replace('judge_', '')}: {r['rationale']}"
                                    for r in rows)[:900],
        })

    scores.sort(key=lambda s: -s["total"])
    best = scores[0]
    winner = next((c for c in cands if c.get("id") == best["candidate_id"]), None)
    if winner is None:
        winner = next((c for c in cands
                       if str(c.get("name", "")).strip().lower()
                       == str(best.get("name", "")).strip().lower()), None)
        print(f"      [judge] scored id {best['candidate_id']!r} matches no candidate "
              f"({[c.get('id') for c in cands]}) — "
              f"{'matched by name' if winner else 'defaulting to first'}")
        winner = winner or (cands[0] if cands else {})

    print("      → weights: " + ", ".join(f"{a} {weights[a]:.0%}" for a in axes))
    print(f"      → winner: {winner.get('name', '?')} "
          f"({best['total']}/10 weighted, flat rank would be "
          f"{sorted(scores, key=lambda s: -s['flat_total'])[0]['name'][:28]})")
    if len(scores) > 1 and scores[0]["total"] - scores[1]["total"] < best["spread"]:
        print(f"      [panel] WARNING: top two within judge disagreement "
              f"({scores[0]['total']} vs {scores[1]['total']}, spread {best['spread']}) "
              f"— treat as a tie")
    return {"scores": scores, "judge_panel": panel_rows, "weights": weights,
            "winner": winner}
