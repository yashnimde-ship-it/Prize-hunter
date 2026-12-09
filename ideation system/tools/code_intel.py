"""Builder-signal tools (GitHub, StackExchange, Hacker News)."""
from __future__ import annotations

from ._base import clip, env, get, safe

_UA = {"User-Agent": "prizehunter/0.1"}


def _gh_headers() -> dict:
    h = dict(_UA, Accept="application/vnd.github+json")
    if (k := env("GITHUB_TOKEN")):
        h["Authorization"] = f"Bearer {k}"
    return h


@safe
def github_repos(query: str, limit: int = 6) -> list[dict]:
    """What people are actually building — stars = validated demand."""
    r = get("https://api.github.com/search/repositories",
            headers=_gh_headers(),
            params={"q": query, "sort": "stars", "order": "desc", "per_page": limit})
    if r.status_code != 200:
        return []
    return [{"title": x["full_name"], "url": x["html_url"],
             "snippet": clip(x.get("description"), 250),
             "meta": f"★{x['stargazers_count']}, {x.get('language') or 'n/a'}"}
            for x in r.json().get("items", [])]


@safe
def github_code(query: str, limit: int = 5) -> list[dict]:
    """Code search — proves whether an API/pattern is real before we design on it."""
    r = get("https://api.github.com/search/code",
            headers=dict(_gh_headers(), Accept="application/vnd.github.text-match+json"),
            params={"q": query, "per_page": limit})
    if r.status_code != 200:
        return []
    return [{"title": f"{x['repository']['full_name']}/{x['name']}",
             "url": x["html_url"], "snippet": x.get("path", ""),
             "meta": "code"}
            for x in r.json().get("items", [])]


@safe
def stackexchange(query: str, limit: int = 5) -> list[dict]:
    """Real implementation pain points — where the build will actually hurt."""
    r = get("https://api.stackexchange.com/2.3/search/advanced",
            params={"order": "desc", "sort": "relevance", "q": query,
                    "site": "stackoverflow", "pagesize": limit, "filter": "withbody"})
    if r.status_code != 200:
        return []
    return [{"title": q.get("title"), "url": q.get("link"),
             "snippet": clip(q.get("body", "").replace("<p>", " "), 300),
             "meta": f"score {q.get('score')}, {'answered' if q.get('is_answered') else 'open'}"}
            for q in r.json().get("items", [])]


@safe
def hackernews(query: str, limit: int = 6) -> list[dict]:
    """Community sentiment + timing signal (replaces the unconfigured Reddit key)."""
    r = get("https://hn.algolia.com/api/v1/search",
            params={"query": query, "tags": "story", "hitsPerPage": limit})
    if r.status_code != 200:
        return []
    return [{"title": h.get("title"),
             "url": h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}",
             "snippet": clip(h.get("story_text"), 250),
             "meta": f"{h.get('points', 0)} pts, {h.get('num_comments', 0)} comments, {(h.get('created_at') or '')[:10]}"}
            for h in r.json().get("hits", [])]
