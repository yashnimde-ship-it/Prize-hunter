"""Web search + scraping tools (Tavily, Serper, Exa, Firecrawl)."""
from __future__ import annotations

from ._base import clip, env, get, post, safe


@safe
def tavily_search(query: str, max_results: int = 5) -> list[dict]:
    """Research-grade search with LLM-ready snippets."""
    k = env("TAVILY_API_KEY")
    if not k:
        return []
    r = post("https://api.tavily.com/search",
             json={"api_key": k, "query": query, "max_results": max_results,
                   "search_depth": "advanced", "include_answer": True})
    r.raise_for_status()
    data = r.json()
    out = [{"title": x.get("title"), "url": x.get("url"), "snippet": x.get("content")}
           for x in data.get("results", [])]
    if data.get("answer"):
        out.insert(0, {"title": "Tavily synthesis", "url": "", "snippet": data["answer"]})
    return out


@safe
def serper_search(query: str, num: int = 8) -> list[dict]:
    """Google SERP — best for 'what already exists' checks."""
    k = env("SERPER_API_KEY")
    if not k:
        return []
    r = post("https://google.serper.dev/search",
             headers={"X-API-KEY": k, "Content-Type": "application/json"},
             json={"q": query, "num": num})
    r.raise_for_status()
    j = r.json()
    out = [{"title": x.get("title"), "url": x.get("link"), "snippet": x.get("snippet")}
           for x in j.get("organic", [])]
    if j.get("knowledgeGraph", {}).get("description"):
        out.insert(0, {"title": j["knowledgeGraph"].get("title", "Knowledge graph"),
                       "url": "", "snippet": j["knowledgeGraph"]["description"]})
    return out


@safe
def exa_search(query: str, num: int = 6) -> list[dict]:
    """Semantic/neural search — surfaces non-obvious adjacent work."""
    k = env("EXA_API_KEY")
    if not k:
        return []
    r = post("https://api.exa.ai/search",
             headers={"x-api-key": k, "Content-Type": "application/json"},
             json={"query": query, "numResults": num, "type": "auto",
                   "contents": {"text": {"maxCharacters": 600}}})
    r.raise_for_status()
    return [{"title": x.get("title"), "url": x.get("url"),
             "snippet": clip(x.get("text"), 500)} for x in r.json().get("results", [])]


@safe
def firecrawl_scrape(url: str) -> list[dict]:
    """Clean markdown for one page (used sparingly — it's the slowest tool)."""
    k = env("FIRECRAWL_API_KEY")
    if not k:
        return []
    r = post("https://api.firecrawl.dev/v1/scrape",
             headers={"Authorization": f"Bearer {k}", "Content-Type": "application/json"},
             json={"url": url, "formats": ["markdown"], "onlyMainContent": True},
             timeout=45)
    r.raise_for_status()
    md = r.json().get("data", {}).get("markdown", "")
    return [{"title": url, "url": url, "snippet": clip(md, 3000)}] if md else []
