"""Academic + news tools (arXiv, Semantic Scholar, NewsAPI)."""
from __future__ import annotations

import time

from ._base import clip, env, get, safe


@safe
def arxiv_search(query: str, max_results: int = 5) -> list[dict]:
    """Recent papers — grounds the solution in real technique, not vibes."""
    import arxiv

    client = arxiv.Client(page_size=max_results, delay_seconds=0.5, num_retries=2)
    search = arxiv.Search(query=query, max_results=max_results,
                          sort_by=arxiv.SortCriterion.Relevance)
    return [{"title": p.title,
             "url": p.entry_id,
             "snippet": clip(p.summary, 400),
             "meta": p.published.strftime("%Y-%m")}
            for p in client.results(search)]


@safe
def semantic_scholar(query: str, limit: int = 5) -> list[dict]:
    """Citation-weighted papers. Keyless, so it 429s readily — back off and move on."""
    for delay in (0, 3, 7):
        if delay:
            time.sleep(delay)
        r = get("https://api.semanticscholar.org/graph/v1/paper/search",
                params={"query": query, "limit": limit,
                        "fields": "title,abstract,year,citationCount,url"})
        if r.status_code == 200:
            break
        if r.status_code != 429:
            return []
    if r.status_code != 200:
        return []
    return [{"title": p.get("title"),
             "url": p.get("url"),
             "snippet": clip(p.get("abstract"), 400),
             "meta": f"{p.get('year')}, {p.get('citationCount', 0)} cites"}
            for p in r.json().get("data", [])]


@safe
def news_search(query: str, page_size: int = 5) -> list[dict]:
    """Current events context — useful for 'why now' framing in a pitch."""
    k = env("NEWSAPI_KEY")
    if not k:
        return []
    r = get("https://newsapi.org/v2/everything",
            params={"q": query, "pageSize": page_size, "sortBy": "relevancy",
                    "language": "en", "apiKey": k})
    if r.status_code != 200:
        return []
    return [{"title": a.get("title"), "url": a.get("url"),
             "snippet": clip(a.get("description"), 300),
             "meta": (a.get("publishedAt") or "")[:10]}
            for a in r.json().get("articles", [])]
