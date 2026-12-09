# 🏆 PrizeHunter

**A multi-agent AI system for hackathon ideation.** Give it a problem statement and a team of specialised AI agents researches it, brainstorms candidate solutions, debates them, and has independent judges score the survivors. You get back a complete battle plan: the winning idea, the pitch, a build timeline, a demo script and a starter code scaffold.

Built with **LangGraph**, **FastAPI** and a **React + Vite** web UI.

---

## What it does

1. **Research in parallel:** five agents study the problem at the same time:
   - **Researcher:** papers and articles (Tavily, arXiv, Semantic Scholar)
   - **Trend Scout:** what's hot right now (GitHub, Hacker News, NewsAPI)
   - **Competitor Analyst:** what already exists (Serper, GitHub)
   - **Tech Architect:** how to build it (StackExchange, GitHub code search)
   - **Innovation Agent:** novel angles (Exa semantic search)
2. **Ideate:** the findings are turned into candidate solutions.
3. **Debate:** a Critic attacks every idea; the Innovation agent defends, revises or replaces it. This repeats for N rounds.
4. **Judge:** a separate judge model scores the survivors on innovation, feasibility, impact and wow factor.
5. **Synthesise:** the winner becomes a full report: pitch, timeline, scope, demo script, judge scorecard and the full debate transcript.
6. **Build:** a starter code scaffold for the winning solution is generated, ready to download as a zip.

```
brief ──┬─ research ────┐
        ├─ trends ──────┤
        ├─ competitors ─┤  5 agents research in parallel
        ├─ architect ───┤
        └─ innovation ──┘
                        └─ ideate → critic ⇄ rebut (N rounds) → judge → synthesize → build
```

### Why you can trust the output more

- **Grounded claims:** research agents must cite a source tag (`[S1]`, `[S2]`…) for every number or named product. Uncited numbers are flagged with a ⚠ in the report.
- **Multiple providers:** different agents use different LLMs (Groq, Mistral, Cohere, OpenRouter, and others), so no single model's bias decides the outcome.
- **Fallback chain:** if one provider is rate-limited or down, the call automatically falls back to the next one. A failing search tool returns empty results instead of crashing the run.

---

## Getting started

### Requirements

- Python 3.11+
- Node.js 18+ (for the web UI)
- Free API keys for the services you want to use (see below)

### 1. Install

```bash
git clone https://github.com/yashnimde-ship-it/Prize-hunter.git
cd "Prize-hunter/ideation system"

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Add your API keys

```bash
cp .env.example .env
```

Open `.env` and fill in the keys you have. Each key in `.env.example` has a link to where you get it. The minimum set is marked **[MVP]**:

| Key | Used for |
|---|---|
| `GROQ_API_KEY` | Fast LLM inference (critic, trend scout, architect, synthesiser) |
| `TAVILY_API_KEY` | Primary research search |
| `SERPER_API_KEY` | Google search results for competitor and trend research |
| `GITHUB_TOKEN` | GitHub repo and code search |
| `GOOGLE_API_KEY` | Gemini (optional fallback) |

Adding `OPENROUTER_API_KEY`, `MISTRAL_API_KEY` and `COHERE_API_KEY` is strongly recommended: they power the judge, the innovation agent and the researcher, and spread the load so you hit fewer rate limits.

Check that your keys work (each one is tested with a real API call):

```bash
python check_keys.py --only mvp   # just the essentials
python check_keys.py              # everything you've added
```

> ⚠️ Never commit your `.env` file. It's already in `.gitignore`.

---

## Usage

### Option A: Web UI (recommended)

Build the frontend once, then start the server:

```bash
cd web/frontend
npm install
npm run build
cd ../..

python -m web.server
```

Open **http://127.0.0.1:8000** and:

1. Paste or upload your hackathon problem statement.
2. Watch the stages stream live as the agents work.
3. Read the full and concise reports in the browser, or click **Download PDF**.
4. Download the generated code scaffold as a zip.

Each run is saved under `web_runs/<job-id>/`. The server runs one job at a time and only listens on localhost, because it uses your local API keys and writes files to your disk.

**Frontend development (hot reload):** run the API and Vite side by side. Vite proxies `/api` to port 8000.

```bash
python -m web.server              # terminal 1
cd web/frontend && npm run dev    # terminal 2 → http://localhost:5173
```

### Option B: Command line

```bash
# Problem statement inline
python main.py -p "Build a tool that helps students find scholarships"

# From a file, with extra context and 3 debate rounds
python main.py -f problem.txt -c "AI for Social Good track, 36h, team of 3" -r 3
```

| Flag | Meaning |
|---|---|
| `-p`, `--problem` | Problem statement text |
| `-f`, `--file` | File containing the problem statement |
| `-c`, `--context` | Extra context: track, duration, team size, rules |
| `-r`, `--rounds` | Number of critic ⇄ rebuttal debate rounds (default 2) |
| `-o`, `--out` | Output directory |
| `--concise` | Also write a short version of the report |

A full run takes about 5 minutes and writes a timestamped Markdown report to the output folder.

See [`ideation system/problem2.txt`](ideation%20system/problem2.txt) for a sample problem statement and [`ideation system/result2.md`](ideation%20system/result2.md) for the report it produced.

---

## Project structure

```
ideation system/
├── main.py             # CLI entry point + run_pipeline() shared with the web UI
├── config.py           # LLM roster per agent + cross-provider fallback logic
├── check_keys.py       # validates every API key with a real call
├── agents/             # one file per agent (researcher, critic, judge, synthesizer, …)
├── graph/              # LangGraph state and pipeline wiring
├── tools/              # web search, papers, GitHub/code-intel helpers
├── building_system/    # turns the winning solution into a code scaffold
├── web/
│   ├── server.py       # FastAPI server with live streaming (SSE)
│   ├── pdf.py          # server-side PDF export of reports
│   └── frontend/       # React + Vite + Tailwind UI
├── .env.example        # template for your API keys
└── requirements.txt
```

For more detail on agent-to-model assignments and the fallback chain, see [`ideation system/README.md`](ideation%20system/README.md).

---

## Tech stack

**Backend:** Python, LangGraph, LangChain, FastAPI, Uvicorn
**LLMs:** Groq (Llama 3.3 70B, gpt-oss-120b), Mistral, Cohere Command A, OpenRouter (DeepSeek), NVIDIA NIM (optional)
**Search:** Tavily, Serper, Exa, arXiv, Semantic Scholar, GitHub, Hacker News
**Frontend:** React, Vite, Tailwind CSS v4, Radix UI, Framer Motion
