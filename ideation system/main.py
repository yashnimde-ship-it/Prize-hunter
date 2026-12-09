"""
PrizeHunter — run the multi-agent team against a hackathon problem statement.

    python main.py -p "Build something that helps rural clinics triage patients"
    python main.py -f problem.txt -c "AI track, 36h, team of 3, $5k prize" -r 3
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime

from agents import write_scaffold
from config import OUTPUT_DIR
from graph import build_graph


def _slug(text: str, n: int = 40) -> str:
    keep = "".join(c if c.isalnum() or c.isspace() else " " for c in text.lower())
    return "-".join(keep.split())[:n] or "run"


def _is_concise_kw(arg: str) -> bool:
    """Recognise the /concise keyword, including Git-Bash path mangling.

    MSYS rewrites a leading-slash argument into a Windows path, so `/concise`
    reaches Python as `C:/…/Git/concise`. We accept anything whose basename is
    "concise" and which is not an actual file on disk, so a real path such as
    `-o runs/concise` is still treated as a directory.
    """
    a = str(arg).strip().replace("\\", "/")
    if a.lower() in ("/concise", "concise", "--concise"):
        return True
    return a.lower().endswith("/concise") and not os.path.exists(arg)


def _render_findings(findings: list[dict]) -> str:
    """Each agent's memo, its numbered sources, and any ungrounded claims.

    The sources were always collected; they used to be dropped on the floor here,
    which meant nothing in the report could be checked.
    """
    out = []
    for f in findings:
        block = [f"### {f['agent']}", "", f["summary"], ""]
        srcs = f.get("sources") or []
        if srcs:
            block.append("<details><summary>Sources</summary>\n")
            for s in srcs:
                meta = f" — {s['meta']}" if s.get("meta") else ""
                url = f" <{s['url']}>" if s.get("url") else ""
                block.append(f"- **[{s['label']}]** {s['title']}{meta}{url}")
            block.append("\n</details>")
        if f.get("uncited"):
            block.append(f"\n> ⚠ **{len(f['uncited'])} numeric claim(s) with no traceable "
                         f"source** — verify before quoting to judges:")
            block += [f"> - {c}" for c in f["uncited"][:5]]
        out.append("\n".join(block))
    return "\n\n".join(out)


def _render_scorecard(scores: list[dict]) -> str:
    """Build the markdown table from whatever criteria the judge extracted.

    Columns are per-run: the judge derives its axes from the brief, so they
    differ between problem statements.
    """
    if not scores:
        return ("| Candidate | Total | Rationale |\n|---|---|---|\n"
                "| (scoring unavailable) | | |")

    # Preserve first-seen order, then append any axes later candidates added.
    axes: list[str] = []
    for s in scores:
        for k in s.get("criteria", {}):
            if k not in axes:
                axes.append(k)

    head = ("| Candidate | " + " | ".join(a.replace("_", " ") for a in axes)
            + " | **Weighted** | Flat | Judge spread | Rationale |")
    sep = "|---" * (len(axes) + 5) + "|"
    rows = []
    for s in scores:
        crit = s.get("criteria", {})
        cells = " | ".join(str(crit.get(a, "–")) for a in axes)
        rows.append(f"| {s.get('name', '?')} | {cells} | **{s.get('total', 0)}/10** | "
                    f"{s.get('flat_total', 0)} | ±{s.get('spread', 0)} | "
                    f"{s.get('rationale', '')} |")
    return "\n".join([head, sep, *rows])


def _render_scaffold(scaffold: dict, written: list[str]) -> str:
    if not scaffold or not scaffold.get("files"):
        return "_No scaffold generated._"
    out = [f"**Layout:** {scaffold.get('tree', '')}", ""]
    if scaffold.get("setup"):
        out += ["**Setup**", "```bash", *scaffold["setup"], "```", ""]
    if scaffold.get("run"):
        out += ["**Run the demo**", "```bash", *scaffold["run"], "```", ""]
    if scaffold.get("first_hour"):
        out += [f"**Start here:** {scaffold['first_hour']}", ""]
    out.append(f"**{len(written)} file(s) written to disk:**")
    out += [f"- `{p}`" for p in written]
    out.append("")
    broken = [f for f in scaffold["files"] if f.get("problem")]
    if broken:
        out.append("> ⚠ **Generated files that failed validation — fix before running:**")
        out += [f"> - `{f['path']}` — {f['problem']}" for f in broken]
        out.append("")
    for f in scaffold["files"]:
        ext = f["path"].rsplit(".", 1)[-1] if "." in f["path"] else ""
        lang = {"py": "python", "go": "go", "js": "javascript", "ts": "typescript",
                "md": "markdown", "yml": "yaml", "yaml": "yaml", "c": "c",
                "sh": "bash", "json": "json", "txt": "text"}.get(ext, "")
        out += [f"<details><summary><code>{f['path']}</code></summary>", "",
                f"```{lang}", f["content"], "```", "", "</details>", ""]
    return "\n".join(out)


def run_pipeline(problem: str, context: str = "", rounds: int = 2,
                 out_dir: str = OUTPUT_DIR, concise: bool = False) -> dict:
    """Run the full agent pipeline and write its reports to disk.

    The single entry point shared by the CLI and the local web UI — progress is
    reported the same way in both (stdout), so the server can stream it without
    the two surfaces drifting apart.
    """
    t0 = time.time()
    final = build_graph().invoke(
        {"problem_statement": problem, "context": context,
         "max_rounds": rounds, "findings": [], "debate": [], "round": 0,
         "concise": concise},
        {"recursion_limit": 60},
    )

    os.makedirs(out_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(out_dir, f"{stamp}-{_slug(problem)}.md")

    scorecard = _render_scorecard(final.get("scores", []))
    weights = final.get("weights") or {}
    weights_line = ("`" + "`, `".join(f"{a.replace('_', ' ')} {w:.0%}"
                                      for a, w in weights.items()) + "`") \
        if weights else "_(equal weighting — the brief named no percentages)_"
    written = write_scaffold(final.get("scaffold") or {}, out_dir)

    doc = f"""# PrizeHunter run — {stamp}

**Problem statement**

> {problem}

{f'**Context:** {context}' if context else ''}

---

{final.get('final_report', '(no report generated)')}

---

## Starter scaffold

{_render_scaffold(final.get('scaffold') or {}, written)}

---

## Judge scorecard

Three independent judges (engineering / product / research), scored against the
criteria and **weights** extracted from this problem's brief:
{weights_line}

"Judge spread" is the gap between the highest and lowest judge on that candidate
— a spread wider than the gap to the next candidate means the ranking is noise.

{scorecard}

## Candidates considered

{chr(10).join(f"**{c.get('id')}. {c.get('name')}** — {c.get('pitch')}" for c in final.get('candidates', []))}

## Research brief

{final.get('brief', '')}

## Agent findings

{_render_findings(final.get('findings', []))}

## Debate transcript

{chr(10).join(f"### Round {d['round']} — {d['role']}{chr(10)}{d['content']}{chr(10)}" for d in final.get('debate', []))}
"""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(doc)

    concise_path = None
    if concise and final.get("concise_report"):
        concise_path = os.path.join(out_dir, f"{stamp}-{_slug(problem)}-concise.md")
        run_cmds = "\n".join((final.get("scaffold") or {}).get("run") or [])
        with open(concise_path, "w", encoding="utf-8") as fh:
            fh.write(f"""> Plain-language summary. The full technical report is in
> `{os.path.basename(path)}` — same solution, all the detail.

---

{final['concise_report']}

---

## Try it yourself

{f'```bash{chr(10)}{run_cmds}{chr(10)}```' if run_cmds else '_Starter code was not generated for this run._'}
""")

    return {
        "final": final,
        "report_path": path,
        "concise_path": concise_path,
        "scaffold_files": written,
        "winner": (final.get("winner") or {}).get("name", "?"),
        "uncited": sum(len(f.get("uncited") or []) for f in final.get("findings", [])),
        "elapsed": round(time.time() - t0),
        "stamp": stamp,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="PrizeHunter multi-agent hackathon system")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("-p", "--problem", help="problem statement text")
    src.add_argument("-f", "--file", help="file containing the problem statement")
    ap.add_argument("-c", "--context", default="",
                    help="track, prize, duration, team size, constraints")
    ap.add_argument("-r", "--rounds", type=int, default=2, help="debate rounds (default 2)")
    ap.add_argument("-o", "--out", default=OUTPUT_DIR, help="output directory")
    ap.add_argument("--concise", action="store_true",
                    help="also write a short plain-language version for non-technical readers")

    argv = sys.argv[1:]
    keep, concise_kw = [], False
    for a in argv:
        if _is_concise_kw(a):
            concise_kw = True
        else:
            keep.append(a)
    args = ap.parse_args(keep)
    args.concise = args.concise or concise_kw

    problem = args.problem or open(args.file, encoding="utf-8").read().strip()
    if not problem:
        print("Empty problem statement.")
        return 1

    print("=" * 70)
    print("PRIZEHUNTER — multi-agent hackathon system")
    print("=" * 70)
    print(f"Problem: {problem[:200]}{'…' if len(problem) > 200 else ''}")
    if args.context:
        print(f"Context: {args.context}")
    print(f"Debate rounds: {args.rounds}")

    r = run_pipeline(problem, args.context, args.rounds, args.out, args.concise)

    print("\n" + "=" * 70)
    print(f"Done in {r['elapsed']}s")
    print(f"Winner: {r['winner']}")
    print(f"Report: {r['report_path']}")
    if r["concise_path"]:
        print(f"Plain-language: {r['concise_path']}")
    elif args.concise:
        print("Plain-language: requested but the explainer returned nothing")
    if r["scaffold_files"]:
        print(f"Scaffold: {len(r['scaffold_files'])} file(s) under "
              f"{os.path.join(args.out, 'scaffold')}")
    if r["uncited"]:
        print(f"Verify before pitching: {r['uncited']} uncited numeric claim(s) — see report")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())
