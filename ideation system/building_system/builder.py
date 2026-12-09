"""Build Engineer — emits a runnable scaffold, not another description of one.

The battle plan says "write compressor.py"; at hour 0 the team still faces an
empty directory. This node turns the decided stack into real files on disk:
stubs with correct signatures and imports, the benchmark harness, the compose
file, and the exact commands to run the demo.
"""
from __future__ import annotations

import json
import os
import re

from config import ask
from graph.state import PrizeState

from agents._common import parse_json, topic_of

SYSTEM = """You are the build engineer. You write the skeleton a team clones and
runs in the first ten minutes of a hackathon.

Rules:
- Real, current, importable libraries only. If you are unsure a package exists,
  use the standard library instead.
- Stubs over implementations: correct signatures, imports, types and docstrings,
  with `TODO(hour N):` markers where the real logic goes. The team writes the
  clever part; you remove the setup tax.
- Every file must be syntactically valid and non-empty.
- Include the benchmark/measurement harness — the demo is scored on metrics, so
  the thing that produces the metrics is not optional.
Output valid JSON only."""

MAX_FILES = 9
MAX_BYTES = 8000


def _safe_path(p: str) -> str | None:
    """Reject absolute paths, traversal and junk — we are writing to disk."""
    p = str(p or "").strip().replace("\\", "/").lstrip("/")
    if not p or p.startswith(".") or ".." in p.split("/"):
        return None
    if not re.fullmatch(r"[\w./+-]{1,120}", p):
        return None
    return p


def _validate(path: str, content: str) -> tuple[str, str | None]:
    """Syntax-check what we can. Returns (possibly repaired content, problem).

    Models reliably emit `//` comments inside JSON — valid in JSONC, rejected by
    Grafana and every json parser. We strip those and re-check rather than
    shipping a config file that fails on first load.
    """
    ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
    if ext == "py":
        import ast
        try:
            ast.parse(content)
        except SyntaxError as e:
            return content, f"python syntax error line {e.lineno}: {e.msg}"
    elif ext == "json":
        try:
            json.loads(content)
        except json.JSONDecodeError:
            repaired = re.sub(r"^\s*//.*$", "", content, flags=re.M)
            repaired = re.sub(r",(\s*[}\]])", r"\1", repaired)   # trailing commas
            try:
                json.loads(repaired)
                return repaired, None                            # silently fixed
            except json.JSONDecodeError as e:
                return content, f"invalid JSON: {e.msg} (line {e.lineno})"
    return content, None


def _salvage_files(raw: str) -> list[dict]:
    """Recover complete {path, content} objects from a truncated JSON response.

    Long scaffolds get cut off mid-file by provider output caps; the whole
    payload then fails to parse and we silently produce nothing. Scanning for
    individually well-formed objects keeps the files that did finish.
    """
    dec = json.JSONDecoder()
    found: list[dict] = []
    consumed = 0
    # Models pretty-print, so the object may open as '{\n      "path": …'. Anchor
    # on the key and walk back to its enclosing brace rather than matching a
    # compact '{"path"' that mostly does not occur.
    for m in re.finditer(r'"path"\s*:', raw):
        start = raw.rfind("{", 0, m.start())
        if start == -1 or start < consumed:
            continue
        try:
            obj, end = dec.raw_decode(raw, start)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("path") and obj.get("content"):
            found.append(obj)
            consumed = end
    return found


def build_node(state: PrizeState) -> dict:
    winner = state.get("winner", {})
    if not winner:
        return {"scaffold": []}
    print("\n[8/8] Build Engineer — generating runnable scaffold…")

    raw = ask("builder", SYSTEM, f"""Problem: {topic_of(state)}

THE SOLUTION THE TEAM IS BUILDING:
{json.dumps(winner, ensure_ascii=False)[:2500]}

THE BUILD PLAN:
{(state.get('final_report') or '')[:6000]}

Produce the starter repository. At most {MAX_FILES} files, each under 60 lines.
Prioritise, in this order:
1. the entry point that runs the demo end to end
2. the core module where the real logic will go (stubbed, correct signatures)
3. the benchmark/metrics harness that produces the numbers judges will see
4. dependency manifest (requirements.txt / go.mod / package.json — match the stack)
5. README.md with setup + run commands
6. containerisation or config only if the stack genuinely needs it

Return ONLY a JSON object:
{{"tree":"one-line summary of the layout",
  "files":[{{"path":"src/main.py","content":"...full file text..."}}],
  "setup":["exact shell commands to install, in order"],
  "run":["exact shell commands to run the demo, in order"],
  "first_hour":"what the team should implement first, and in which file"}}""")

    payload = parse_json(raw, {})
    if not isinstance(payload, dict):
        payload = {}
    entries = payload.get("files") or []
    if not entries:
        entries = _salvage_files(raw)
        if entries:
            print(f"      [builder] payload incomplete — salvaged {len(entries)} file(s)")
        else:
            print(f"      [builder] no files in response ({len(raw)} chars) — none written")
            return {"scaffold": {}}

    files = []
    for f in entries[:MAX_FILES]:
        if not isinstance(f, dict):
            continue
        path = _safe_path(f.get("path"))
        content = f.get("content")
        if not path or not isinstance(content, str) or not content.strip():
            print(f"      [builder] skipped unsafe/empty file entry: {f.get('path')!r}")
            continue
        content, problem = _validate(path, content[:MAX_BYTES])
        if problem:
            print(f"      [builder] {path}: {problem}")
        files.append({"path": path, "content": content, "problem": problem})

    scaffold = {
        "tree": str(payload.get("tree", ""))[:300],
        "files": files,
        "setup": [str(c)[:300] for c in (payload.get("setup") or [])][:12],
        "run": [str(c)[:300] for c in (payload.get("run") or [])][:12],
        "first_hour": str(payload.get("first_hour", ""))[:600],
    }
    print(f"      → {len(files)} file(s): {', '.join(f['path'] for f in files) or 'none'}")
    return {"scaffold": scaffold}


def write_scaffold(scaffold: dict, out_dir: str) -> list[str]:
    """Write the generated files under out_dir/scaffold and return their paths."""
    if not scaffold or not scaffold.get("files"):
        return []
    root = os.path.join(out_dir, "scaffold")
    written = []
    for f in scaffold["files"]:
        dest = os.path.join(root, f["path"])
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(f["content"])
        written.append(dest)
    return written
