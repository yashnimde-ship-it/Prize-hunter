"""
check_keys.py — Validate every API key in .env with a real minimal call.

Usage:
    pip install -r requirements.txt
    cp .env.example .env      # fill in what you have
    python check_keys.py                 # check everything
    python check_keys.py --only mvp      # only the 5 MVP keys
    python check_keys.py --only llm      # only LLM providers
    python check_keys.py --only search   # only search providers

Exit code = number of failed checks. 0 = all good.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from dataclasses import dataclass
from typing import Callable

import requests
from dotenv import load_dotenv

load_dotenv()

# Windows terminals default to cp1252, which cannot encode the symbols or
# emoji below and would crash the whole report mid-print.
try:
    sys.stdout.reconfigure(encoding="utf-8")
    _UNICODE = True
except Exception:
    _UNICODE = False

# ---------- pretty output ----------
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"

OK = f"{GREEN}{'✔' if _UNICODE else 'OK'}{RESET}"
FAIL = f"{RED}{'✘' if _UNICODE else 'XX'}{RESET}"
SKIP = f"{YELLOW}{'○' if _UNICODE else '--'}{RESET}"


@dataclass
class Check:
    name: str            # display name
    env_var: str         # primary env var (or comma-list for multi)
    category: str        # llm | search | data | scrape | memory
    is_mvp: bool
    fn: Callable[[], tuple[bool, str]]  # returns (ok, detail)


def _env(name: str) -> str | None:
    v = os.getenv(name)
    return v.strip() if v and v.strip() else None


# ============================================================
# LLM CHECKS
# ============================================================
def check_gemini():
    k = _env("GOOGLE_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent?key={k}",
            json={"contents": [{"parts": [{"text": "ping"}]}]},
            timeout=15,
        )
        if r.status_code == 200:
            return True, "gemini-flash-latest responded"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_groq():
    k = _env("GROQ_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {k}"},
            json={"model": "openai/gpt-oss-120b",
                  "messages": [{"role": "user", "content": "ping"}], "max_tokens": 5},
            timeout=15,
        )
        if r.status_code == 200:
            return True, "openai/gpt-oss-120b responded"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_nvidia():
    k = _env("NVIDIA_API_KEY")
    if not k:
        return None, "not set"
    base = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1")
    try:
        r = requests.post(
            f"{base}/chat/completions",
            headers={"Authorization": f"Bearer {k}"},
            json={"model": "mistralai/mistral-nemotron",
                  "messages": [{"role": "user", "content": "ping"}], "max_tokens": 5},
            timeout=20,
        )
        if r.status_code == 200:
            return True, "mistral-nemotron responded"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_cohere():
    k = _env("COHERE_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.post(
            "https://api.cohere.com/v2/chat",
            headers={"Authorization": f"Bearer {k}", "Content-Type": "application/json"},
            json={"model": "command-a-03-2025",
                  "messages": [{"role": "user", "content": "ping"}]},
            timeout=20,
        )
        if r.status_code == 200:
            return True, "command-a-03-2025 responded"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_openrouter():
    k = _env("OPENROUTER_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {k}"},
            json={"model": "deepseek/deepseek-chat",
                  "messages": [{"role": "user", "content": "ping"}], "max_tokens": 5},
            timeout=20,
        )
        if r.status_code == 200:
            return True, "deepseek/deepseek-chat responded"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_cerebras():
    k = _env("CEREBRAS_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.post(
            "https://api.cerebras.ai/v1/chat/completions",
            headers={"Authorization": f"Bearer {k}"},
            json={"model": "gpt-oss-120b",
                  "messages": [{"role": "user", "content": "ping"}], "max_tokens": 5},
            timeout=15,
        )
        if r.status_code == 200:
            return True, "gpt-oss-120b responded"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_mistral():
    k = _env("MISTRAL_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.post(
            "https://api.mistral.ai/v1/chat/completions",
            headers={"Authorization": f"Bearer {k}"},
            json={"model": "mistral-small-latest",
                  "messages": [{"role": "user", "content": "ping"}], "max_tokens": 5},
            timeout=15,
        )
        if r.status_code == 200:
            return True, "mistral-small responded"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_github_models():
    """GitHub Models is being retired; the old Azure endpoint 404s outright."""
    k = _env("GITHUB_TOKEN")
    if not k:
        return None, "not set"
    try:
        r = requests.post(
            "https://models.github.ai/inference/chat/completions",
            headers={"Authorization": f"Bearer {k}"},
            json={"model": "openai/gpt-4o-mini",
                  "messages": [{"role": "user", "content": "ping"}], "max_tokens": 5},
            timeout=20,
        )
        if r.status_code == 200:
            return True, "gpt-4o-mini via GitHub Models"
        if r.status_code == 410 or "retirement" in r.text.lower():
            return None, "service retired by GitHub — not used by PrizeHunter"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_huggingface():
    k = _env("HUGGINGFACE_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.get(
            "https://huggingface.co/api/whoami-v2",
            headers={"Authorization": f"Bearer {k}"},
            timeout=15,
        )
        if r.status_code == 200:
            return True, f"user: {r.json().get('name','?')}"
        return False, f"HTTP {r.status_code}"
    except Exception as e:
        return False, str(e)[:120]


# ============================================================
# SEARCH CHECKS
# ============================================================
def check_tavily():
    k = _env("TAVILY_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.post(
            "https://api.tavily.com/search",
            json={"api_key": k, "query": "hello", "max_results": 1},
            timeout=15,
        )
        if r.status_code == 200:
            return True, f"{len(r.json().get('results',[]))} result"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_serper():
    k = _env("SERPER_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": k, "Content-Type": "application/json"},
            json={"q": "hello", "num": 1},
            timeout=15,
        )
        if r.status_code == 200:
            return True, "google SERP OK"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_brave():
    k = _env("BRAVE_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.get(
            "https://api.search.brave.com/res/v1/web/search",
            headers={"X-Subscription-Token": k, "Accept": "application/json"},
            params={"q": "hello", "count": 1},
            timeout=15,
        )
        if r.status_code == 200:
            return True, "brave search OK"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_exa():
    k = _env("EXA_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.post(
            "https://api.exa.ai/search",
            headers={"x-api-key": k, "Content-Type": "application/json"},
            json={"query": "hello", "numResults": 1},
            timeout=15,
        )
        if r.status_code == 200:
            return True, "exa OK"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_you():
    k = _env("YOU_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.get(
            "https://api.ydc-index.io/search",
            headers={"X-API-Key": k},
            params={"query": "hello"},
            timeout=15,
        )
        if r.status_code == 200:
            return True, "you.com OK"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_serpapi():
    k = _env("SERPAPI_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.get(
            "https://serpapi.com/search.json",
            params={"api_key": k, "q": "hello", "engine": "google", "num": 1},
            timeout=15,
        )
        if r.status_code == 200:
            return True, "serpapi OK"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


# ============================================================
# DATA / SCRAPE / MEMORY
# ============================================================
def check_newsapi():
    k = _env("NEWSAPI_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.get(
            "https://newsapi.org/v2/top-headlines",
            params={"country": "us", "pageSize": 1, "apiKey": k},
            timeout=15,
        )
        if r.status_code == 200:
            return True, "newsapi OK"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_reddit():
    cid = _env("REDDIT_CLIENT_ID")
    sec = _env("REDDIT_CLIENT_SECRET")
    if not (cid and sec):
        return None, "not set"
    try:
        r = requests.post(
            "https://www.reddit.com/api/v1/access_token",
            auth=(cid, sec),
            data={"grant_type": "client_credentials"},
            headers={"User-Agent": os.getenv("REDDIT_USER_AGENT", "prizehunter/0.1")},
            timeout=15,
        )
        if r.status_code == 200 and "access_token" in r.json():
            return True, "reddit oauth OK"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_producthunt():
    k = _env("PRODUCTHUNT_TOKEN")
    if not k:
        return None, "not set"
    try:
        r = requests.post(
            "https://api.producthunt.com/v2/api/graphql",
            headers={"Authorization": f"Bearer {k}", "Content-Type": "application/json"},
            json={"query": "{ viewer { user { id } } }"},
            timeout=15,
        )
        if r.status_code == 200:
            return True, "producthunt OK"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_github():
    k = _env("GITHUB_TOKEN")
    if not k:
        return None, "not set"
    try:
        r = requests.get(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {k}"},
            timeout=15,
        )
        if r.status_code == 200:
            return True, f"user: {r.json().get('login','?')}"
        return False, f"HTTP {r.status_code}"
    except Exception as e:
        return False, str(e)[:120]


def check_firecrawl():
    k = _env("FIRECRAWL_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.post(
            "https://api.firecrawl.dev/v1/scrape",
            headers={"Authorization": f"Bearer {k}", "Content-Type": "application/json"},
            json={"url": "https://example.com", "formats": ["markdown"]},
            timeout=30,
        )
        if r.status_code == 200:
            return True, "firecrawl OK"
        return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)[:120]


def check_scraperapi():
    k = _env("SCRAPERAPI_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.get(
            "https://api.scraperapi.com",
            params={"api_key": k, "url": "https://example.com"},
            timeout=30,
        )
        if r.status_code == 200:
            return True, "scraperapi OK"
        return False, f"HTTP {r.status_code}"
    except Exception as e:
        return False, str(e)[:120]


def check_upstash():
    url = _env("UPSTASH_REDIS_REST_URL")
    tok = _env("UPSTASH_REDIS_REST_TOKEN")
    if not (url and tok):
        return None, "not set"
    try:
        r = requests.get(f"{url}/ping", headers={"Authorization": f"Bearer {tok}"}, timeout=10)
        if r.status_code == 200:
            return True, "upstash PONG"
        return False, f"HTTP {r.status_code}"
    except Exception as e:
        return False, str(e)[:120]


def check_pinecone():
    k = _env("PINECONE_API_KEY")
    if not k:
        return None, "not set"
    try:
        r = requests.get(
            "https://api.pinecone.io/indexes",
            headers={"Api-Key": k},
            timeout=15,
        )
        if r.status_code == 200:
            return True, "pinecone OK"
        return False, f"HTTP {r.status_code}"
    except Exception as e:
        return False, str(e)[:120]


# ============================================================
# KEYLESS DEPENDENCIES
# These need no key but the pipeline relies on them, and they fail in ways a
# key check would never surface (rate limits, endpoint changes).
# ============================================================
def check_semantic_scholar():
    try:
        r = requests.get("https://api.semanticscholar.org/graph/v1/paper/search",
                         params={"query": "retrieval", "limit": 1, "fields": "title"},
                         timeout=20)
        if r.status_code == 200:
            return True, "keyless OK"
        if r.status_code == 429:
            return False, "429 rate-limited (keyless tier) — request a free key"
        return False, f"HTTP {r.status_code}"
    except Exception as e:
        return False, str(e)[:120]


def check_hackernews():
    try:
        r = requests.get("https://hn.algolia.com/api/v1/search",
                         params={"query": "rag", "tags": "story", "hitsPerPage": 1}, timeout=15)
        return (True, "keyless OK") if r.status_code == 200 else (False, f"HTTP {r.status_code}")
    except Exception as e:
        return False, str(e)[:120]


def check_stackexchange():
    try:
        r = requests.get("https://api.stackexchange.com/2.3/search/advanced",
                         params={"order": "desc", "sort": "relevance", "q": "grpc",
                                 "site": "stackoverflow", "pagesize": 1}, timeout=15)
        if r.status_code != 200:
            return False, f"HTTP {r.status_code}"
        quota = r.json().get("quota_remaining")
        return True, f"keyless OK (quota left: {quota})"
    except Exception as e:
        return False, str(e)[:120]


def check_arxiv():
    try:
        r = requests.get("http://export.arxiv.org/api/query",
                         params={"search_query": "all:retrieval", "max_results": 1}, timeout=20)
        return (True, "keyless OK") if r.status_code == 200 else (False, f"HTTP {r.status_code}")
    except Exception as e:
        return False, str(e)[:120]


# ============================================================
# REGISTRY
# ============================================================
CHECKS: list[Check] = [
    # LLM
    Check("Google Gemini",     "GOOGLE_API_KEY",      "llm",    True,  check_gemini),
    Check("Groq",              "GROQ_API_KEY",        "llm",    True,  check_groq),
    Check("NVIDIA NIM",        "NVIDIA_API_KEY",      "llm",    False, check_nvidia),
    Check("Cohere",            "COHERE_API_KEY",      "llm",    False, check_cohere),
    Check("OpenRouter",        "OPENROUTER_API_KEY",  "llm",    False, check_openrouter),
    Check("Cerebras",          "CEREBRAS_API_KEY",    "llm",    False, check_cerebras),
    Check("Mistral",           "MISTRAL_API_KEY",     "llm",    False, check_mistral),
    Check("GitHub Models",     "GITHUB_TOKEN",        "llm",    False, check_github_models),
    Check("HuggingFace",       "HUGGINGFACE_API_KEY", "llm",    False, check_huggingface),
    # Search
    Check("Tavily",            "TAVILY_API_KEY",      "search", True,  check_tavily),
    Check("Serper",            "SERPER_API_KEY",      "search", True,  check_serper),
    Check("Brave Search",      "BRAVE_API_KEY",       "search", False, check_brave),
    Check("Exa",               "EXA_API_KEY",         "search", False, check_exa),
    Check("You.com",           "YOU_API_KEY",         "search", False, check_you),
    Check("SerpAPI",           "SERPAPI_API_KEY",     "search", False, check_serpapi),
    # Data
    Check("GitHub API",        "GITHUB_TOKEN",        "data",   True,  check_github),
    Check("NewsAPI",           "NEWSAPI_KEY",         "data",   False, check_newsapi),
    Check("Reddit",            "REDDIT_CLIENT_ID",    "data",   False, check_reddit),
    Check("Product Hunt",      "PRODUCTHUNT_TOKEN",   "data",   False, check_producthunt),
    # Keyless dependencies the pipeline actually calls
    Check("arXiv",             "(keyless)",           "data",   False, check_arxiv),
    Check("Semantic Scholar",  "(keyless)",           "data",   False, check_semantic_scholar),
    Check("Hacker News",       "(keyless)",           "data",   False, check_hackernews),
    Check("StackExchange",     "(keyless)",           "data",   False, check_stackexchange),
    # Scrape
    Check("Firecrawl",         "FIRECRAWL_API_KEY",   "scrape", False, check_firecrawl),
    Check("ScraperAPI",        "SCRAPERAPI_KEY",      "scrape", False, check_scraperapi),
    # Memory
    Check("Upstash Redis",     "UPSTASH_REDIS_REST_URL", "memory", False, check_upstash),
    Check("Pinecone",          "PINECONE_API_KEY",    "memory", False, check_pinecone),
]

CATEGORY_LABEL = {
    "llm": "🧠 LLM Providers",
    "search": "🔍 Web Search",
    "data": "📚 Specialized Data",
    "scrape": "🕷️  Scraping",
    "memory": "💾 Memory / State",
}


def run(only: str | None):
    filtered = CHECKS
    if only == "mvp":
        filtered = [c for c in CHECKS if c.is_mvp]
    elif only:
        filtered = [c for c in CHECKS if c.category == only]

    print(f"\n{BOLD}{CYAN}PrizeHunter — API Key Validator{RESET}")
    print(f"{DIM}Checking {len(filtered)} provider(s)…{RESET}\n")

    passed = failed = skipped = 0
    by_cat: dict[str, list] = {}
    for c in filtered:
        by_cat.setdefault(c.category, []).append(c)

    for cat, items in by_cat.items():
        print(f"{BOLD}{CATEGORY_LABEL.get(cat, cat)}{RESET}")
        for c in items:
            t0 = time.time()
            try:
                result = c.fn()
            except Exception as e:
                result = (False, f"exception: {e}")
            dt = f"{DIM}({int((time.time()-t0)*1000)}ms){RESET}"
            ok, detail = result if isinstance(result, tuple) else (result, "")
            mvp_tag = f"{YELLOW}[MVP]{RESET} " if c.is_mvp else "      "
            if ok is None:
                print(f"  {SKIP} {mvp_tag}{c.name:<20} {DIM}{detail}{RESET}")
                skipped += 1
            elif ok:
                print(f"  {OK} {mvp_tag}{c.name:<20} {detail} {dt}")
                passed += 1
            else:
                print(f"  {FAIL} {mvp_tag}{c.name:<20} {RED}{detail}{RESET} {dt}")
                failed += 1
        print()

    total = passed + failed + skipped
    print(f"{BOLD}Summary:{RESET} "
          f"{GREEN}{passed} passed{RESET} · "
          f"{RED}{failed} failed{RESET} · "
          f"{YELLOW}{skipped} not configured{RESET} "
          f"({total} total)\n")

    if failed:
        print(f"{RED}{failed} key(s) are invalid — check the errors above.{RESET}")
    if skipped and only != "mvp":
        print(f"{DIM}Tip: run `python check_keys.py --only mvp` to check only required keys.{RESET}")
    return failed


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["mvp", "llm", "search", "data", "scrape", "memory"],
                    help="Restrict to a subset of checks")
    args = ap.parse_args()
    sys.exit(run(args.only))
