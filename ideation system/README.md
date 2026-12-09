# 🏆 PrizeHunter — Multi-Agent Hackathon System

A LangGraph-orchestrated team of specialised AI agents that research, debate,
and synthesise a winning hackathon solution.

## Quick start

```bash
cd "ideation system"
python -m venv .venv
.venv/Scripts/activate            # Windows (git-bash)
pip install -r requirements.txt

cp .env.example .env
# open .env and fill in at least the 5 [MVP] keys:
#   GOOGLE_API_KEY, GROQ_API_KEY, TAVILY_API_KEY,
#   SERPER_API_KEY, GITHUB_TOKEN

python check_keys.py --only mvp   # validate MVP keys
python check_keys.py              # validate everything you added
```

## Run it — local web UI

```bash
cd web/frontend && npm install && npm run build && cd ../..
python -m web.server        # then open http://127.0.0.1:8000
```

The UI is React + Vite + Tailwind v4, with Radix primitives, lucide icons,
react-markdown and Framer Motion. FastAPI serves the built bundle from
`web/frontend/dist`; rebuild after changing anything under `web/frontend/src`.

For hot reload while working on the UI, run the API and Vite side by side —
Vite proxies `/api` to port 8000:

```bash
python -m web.server                 # terminal 1
cd web/frontend && npm run dev       # terminal 2 → http://localhost:5173
```

Paste or upload a problem statement, watch the eight stages stream live, read
both reports in the browser, and download the scaffold as a zip.

Each report tab carries a **Download PDF** button. The PDF is the whole report
exactly as the tab shows it — same sections in the same order, with headings,
tables, fenced code and lists intact; nothing is summarised or trimmed. It is
rendered server-side (`markdown` + `xhtml2pdf`), so it needs no browser print
dialog. If those two packages are missing the button returns a 503 explaining
how to install them and the rest of the UI is unaffected.

**It binds to 127.0.0.1 deliberately.** The pipeline reads API keys from `.env`,
writes a scaffold to this disk, and — once the Claude Code builder lands — will
use this machine's Claude credentials. None of that survives a move to a shared
host: hosting for a team means Workload Identity Federation plus a sandbox for
running generated code, which is separate work.

One run at a time (stdout capture is process-global), and runs land in
`web_runs/<job-id>/`.

## Run it — CLI

```bash
python main.py -p "Your hackathon problem statement"

# with context and 3 debate rounds
python main.py -f problem.txt \
  -c "AI for Social Good track, 36h, team of 3" -r 3
```

A full run takes ~5 minutes and writes a timestamped markdown battle plan to
`output/` containing the pitch, build timeline, scope discipline, demo script,
judge scorecard, every agent's findings, and the full debate transcript.

## How it works

```
brief ──┬─ research ────┐
        ├─ trends ──────┤
        ├─ competitors ─┤ 5 agents research in parallel
        ├─ architect ───┤
        └─ innovation ──┘
                        └─ ideate → critic ⇄ rebut (N rounds) → judge → synthesize
```

The debate is real: the critic attacks each candidate, innovation revises or
replaces the ones that can't be defended, then a separate judge model scores the
survivors on innovation / feasibility / impact / wow.

## Agent → API assignment

| Agent               | LLM                        | Tools                                |
|---------------------|----------------------------|--------------------------------------|
| Supervisor          | OpenRouter (DeepSeek)      | —                                    |
| Research Agent      | Cohere Command A           | Tavily + arXiv + Semantic Scholar    |
| Trend Scout         | Groq Llama 3.3 70B         | GitHub + HN Algolia + NewsAPI        |
| Competitor Analyst  | Mistral Small              | Serper + GitHub                      |
| Tech Architect      | Groq gpt-oss-120b          | StackExchange + GitHub code search   |
| Innovation Agent    | Mistral Large              | Exa (semantic)                       |
| Critic Agent        | Groq Llama 3.3 70B         | —                                    |
| Judge Simulator     | OpenRouter (DeepSeek)      | —                                    |
| Synthesizer         | Groq gpt-oss-120b          | —                                    |

Every tool degrades to empty results rather than killing the run, and every LLM
call walks a **cross-provider fallback chain** — Groq → OpenRouter → Mistral →
Cohere → Google → NVIDIA NIM, each a different service. NVIDIA is optional and
sits last: set `NVIDIA_API_KEY` in `.env` to arm it, and while it is blank the
chain skips it without spending a request. A provider that returns 429 is put on
a 60-second cooldown that later agents skip without spending a request, so one
service being busy costs a few seconds rather than an agent's output.

Load is spread deliberately: pointing five of twelve calls at one provider is
what triggered the rate limits in the first place, and it cost the judge panel
its third judge.

**Not wired up:** Google Gemini (free-tier quota exhausted — see `GEMINI_ROSTER`
note in `config.py` to restore), Cerebras (needs billing), GitHub Models
(retired by GitHub), Brave / You.com / Reddit (keys invalid — Hacker News covers
community signal instead).

## Grounding

Research agents receive evidence tagged `[S1]`, `[S2]`… and must cite a tag for
every external number or named product, or write "no evidence found". After each
memo a heuristic flags numeric claims with no traceable source; those appear in
the console and as a ⚠ block in the report. Every source is listed under the
finding that used it, so a judge's spot-check has somewhere to land.

Treat the ⚠ blocks as a to-verify list, not a guarantee — the check catches
uncited numbers, not numbers cited to the wrong source.

## Repo layout

```
ideation system/
├── main.py             # CLI entry point + run_pipeline() shared with the UI
├── config.py           # LLM roster + fallback logic
├── check_keys.py       # validates every key with a real API call
├── agents/             # one file per agent (research → debate → judge → explain)
├── building_system/    # turns the winning solution into real code
│   └── builder.py      # one-shot scaffold generator (Claude Code builder next)
├── tools/              # search / papers / code-intel helpers
├── graph/              # LangGraph state + wiring
├── web/                # local UI: server.py (FastAPI + SSE) + index.html
└── web_runs/           # one folder per UI run: reports + scaffold/
```

`building_system` is where the build stage lives so a second implementation can
sit beside the current one behind the same `build_node` contract. Note the
underscore — a directory named `building system` cannot be imported by Python
(`import building system` is a syntax error), so the package name uses `_`.
