"""Helpers shared by every agent node."""
from __future__ import annotations

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable

from config import ask
from tools._base import clip


def queries_for(role: str, topic: str, angle: str, n: int = 3) -> list[str]:
    """Let the agent write its own search queries — this is the 'agentic' bit."""
    raw = ask(
        role,
        "You write precise web-search queries. Output ONLY the queries, one per line, no numbering.",
        f"Topic:\n{topic}\n\nYou are researching this angle: {angle}\n"
        f"Write {n} short, high-signal search queries (max 12 words each).",
    )
    qs = [re.sub(r'^[\d\.\-\*\)\s"]+', "", ln).strip().strip('"')
          for ln in raw.splitlines() if ln.strip()]
    qs = [q for q in qs if 3 < len(q) < 160][:n]
    return qs or [topic[:120]]


CITE_RULE = """
GROUNDING RULES — these override any instinct to sound impressive:
- Every number (star count, benchmark figure, percentage, price, date) and every
  named product, repo or paper MUST carry its source tag in the exact form [S4].
  Copy figures verbatim from the evidence — do not round, adjust or recall them
  from memory; a star count that is close but wrong is still a fabrication.
- If a fact is not in the evidence above, DO NOT state it. Write "no evidence
  found" instead. An honest gap is worth more than a confident guess — a judge
  who checks one fabricated number discards the whole submission.
- Never cite a source tag that does not appear in the evidence block.
"""


def gather_parallel(tool_calls: list[tuple[Callable, str]],
                    sources: list[dict] | None = None) -> tuple[str, list[dict]]:
    """Same contract as gather(), but runs the tools concurrently.

    Tool calls are pure network I/O, so this is most of the wall-clock win —
    it matters most for the deep-read pass, where each scrape can take 45s.
    Results are re-ordered to match the input so [S#] numbering stays stable.
    """
    if not tool_calls:
        return "(no evidence gathered)", []
    out: list[list[dict] | None] = [None] * len(tool_calls)
    with ThreadPoolExecutor(max_workers=min(6, len(tool_calls))) as pool:
        futures = {pool.submit(fn, q): i for i, (fn, q) in enumerate(tool_calls)}
        for fut in as_completed(futures):
            i = futures[fut]
            try:
                out[i] = fut.result()
            except Exception as e:
                print(f"  [tool] parallel call {i} failed: {str(e)[:70]}")
                out[i] = []
    return _assemble([(tool_calls[i][0], tool_calls[i][1], out[i] or [])
                      for i in range(len(tool_calls))], sources)


def _assemble(runs: list[tuple[Callable, str, list[dict]]],
              sources: list[dict] | None = None) -> tuple[str, list[dict]]:
    """Turn tool results into an [S#]-tagged block.

    Passing an existing `sources` list continues its numbering instead of
    restarting at S1, so an agent can gather twice — propose, then verify what
    it proposed — and still cite one unbroken set of tags.
    """
    blocks: list[str] = []
    sources = sources if sources is not None else []
    for fn, q, results in runs:
        if not results:
            continue
        lines = []
        for r in results[:8]:
            label = f"S{len(sources) + 1}"
            title = r.get("title") or r.get("name") or "untitled"
            meta = f" ({r['meta']})" if r.get("meta") else ""
            body = clip(r.get("snippet") or r.get("summary") or r.get("body"), 320)
            url = r.get("url") or ""
            sources.append({"label": label, "title": str(title)[:160],
                            "url": url, "meta": str(r.get("meta") or ""),
                            "tool": fn.__name__})
            lines.append(f"[{label}] {title}{meta}\n      {body}\n      {url}")
        blocks.append(f"### {fn.__name__}('{q}')\n" + "\n".join(lines))
    return ("\n\n".join(blocks) or "(no evidence gathered)"), sources


def gather(tool_calls: list[tuple[Callable, str]]) -> tuple[str, list[dict]]:
    """Run (tool, query) pairs -> (evidence block tagged [S1]…, source records).

    Each result gets a stable [S#] tag so the agent can cite it and we can check
    afterwards whether its claims trace back to anything real.
    """
    blocks: list[str] = []
    sources: list[dict] = []
    for fn, q in tool_calls:
        results = fn(q)
        if not results:
            continue
        lines = []
        for r in results[:8]:
            label = f"S{len(sources) + 1}"
            title = r.get("title") or r.get("name") or "untitled"
            meta = f" ({r['meta']})" if r.get("meta") else ""
            body = clip(r.get("snippet") or r.get("summary") or r.get("body"), 320)
            url = r.get("url") or ""
            sources.append({"label": label, "title": str(title)[:160],
                            "url": url, "meta": str(r.get("meta") or ""),
                            "tool": fn.__name__})
            lines.append(f"[{label}] {title}{meta}\n      {body}\n      {url}")
        blocks.append(f"### {fn.__name__}('{q}')\n" + "\n".join(lines))
    return ("\n\n".join(blocks) or "(no evidence gathered)"), sources


# Only numbers that assert an EXTERNAL fact — a star count, benchmark, price or
# version. An agent's own estimate ("3 h", "step 2") is its judgement to make and
# needs no citation, so bare small integers are deliberately excluded.
_CLAIM = re.compile(
    r"(?<![\w.])\d[\d,.]*\s*(?:k|m|bn?)?\s*"
    r"(?:stars?|%|percent|x\b|×|req/s|rps|qps|ms\b|µs|sec(?:onds)?\b|"
    r"gb\b|mb\b|kb\b|tokens?|cites?|citations?)"
    r"|\$\s?\d[\d,.]*"
    r"|(?<![\w.])\d{4,}(?![\w.])", re.I)

_SKIP_LINE = re.compile(
    r"^\s*(?:#{1,6}\s|\|?\s*[-:]+\s*\|"          # headings, table separators
    r"|\*?\(?\s*word count"                        # "(Word count: 200)"
    r"|>+\s*$)", re.I)


def uncited_numbers(summary: str, sources: list[dict]) -> list[str]:
    """Lines asserting an external fact without a traceable source tag.

    A heuristic, not a proof — it exists so a fabricated benchmark shows up in
    the console instead of sailing into the final report unchallenged. Accepts
    both [S4] and bare [4]: models drop the S about half the time and the intent
    is unambiguous either way.
    """
    valid = {s["label"].lower() for s in sources}
    valid |= {lbl.lstrip("s") for lbl in valid}      # "s4" -> "4"
    bad = []
    for line in summary.splitlines():
        stripped = line.strip()
        if not stripped or _SKIP_LINE.match(stripped):
            continue
        if "no evidence" in stripped.lower():        # the honest answer we asked for
            continue
        if not _CLAIM.search(stripped):
            continue
        tags = {t.lower().lstrip("s") for t in re.findall(r"\[\s*(S?\d+)", stripped)}
        if not tags or not (tags & valid):
            bad.append(stripped[:110])
    return bad


def parse_json(text: str, fallback: Any) -> Any:
    """LLMs wrap JSON in prose/fences more often than not — dig it out.

    Returns the OUTERMOST JSON value, which is whichever of the two patterns
    starts earliest. Order matters more than it looks: both patterns are greedy,
    so on {"candidates":[...], "resolved":true} an array-first search matches the
    inner list and the wrapper is silently lost, while on a bare [{...}] an
    object-first search matches the first element. Earliest-start gets both right.
    """
    if not text:
        return fallback
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fenced:
        text = fenced.group(1)
    best: tuple[int, Any] | None = None
    for pattern in (r"\[.*\]", r"\{.*\}"):
        m = re.search(pattern, text, re.S)
        if not m:
            continue
        try:
            value = json.loads(m.group(0))
        except json.JSONDecodeError:
            continue
        if best is None or m.start() < best[0]:
            best = (m.start(), value)
    return best[1] if best else fallback


def console_safe(text: str) -> str:
    """Make model text printable on whatever encoding this console uses.

    Windows terminals default to cp1252, and models freely emit narrow no-break
    spaces, curly quotes and arrows. Printing one of those raised
    UnicodeEncodeError from inside make_finding and killed the whole run at the
    grounding-report step - a cosmetic line taking down five agents' work.
    """
    enc = (getattr(sys.stdout, "encoding", None) or "utf-8")
    try:
        text.encode(enc)
        return text
    except (UnicodeEncodeError, LookupError):
        return text.encode(enc, "replace").decode(enc, "replace")


def make_finding(agent: str, summary: str, sources: list[dict]) -> dict:
    """Package an agent's output and surface any ungrounded numeric claims."""
    bad = uncited_numbers(summary, sources)
    if bad:
        print(f"  [grounding] {agent}: {len(bad)} uncited numeric claim(s)")
        for b in bad[:3]:
            print(console_safe(f"      ? {b}"))
    return {"agent": agent, "summary": summary, "sources": sources, "uncited": bad}


def topic_of(state: dict) -> str:
    ps = state["problem_statement"]
    ctx = state.get("context") or ""
    return f"{ps}\n\nContext: {ctx}" if ctx else ps
