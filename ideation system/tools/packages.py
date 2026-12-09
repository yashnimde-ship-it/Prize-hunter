"""Package-registry lookups — the difference between a researched stack and a
plausible-sounding one.

Every other tool here returns prose about a library. These return the registry's
own record: the version that actually exists today, when it shipped, what
licence it carries and which Python it needs. An architect memo that pins
`fastapi 0.115.0` because PyPI said so is checkable; one that pins it from
memory is a guess that a judge can falsify in ten seconds.

Same contract as the other tools: list[dict], never raises, empty on failure.
"""
from __future__ import annotations

from ._base import clip, get, safe

_UA = {"User-Agent": "prizehunter/0.1"}


def _fmt_date(iso: str | None) -> str:
    return (iso or "")[:10]


@safe
def pypi_package(name: str, limit: int = 1) -> list[dict]:
    """Real current version + metadata for one PyPI distribution."""
    pkg = name.strip().split()[0].strip("`'\",()[]")
    if not pkg:
        return []
    r = get(f"https://pypi.org/pypi/{pkg}/json", headers=_UA)
    if r.status_code != 200:
        return []
    d = r.json()
    info = d.get("info", {})
    version = info.get("version") or "?"

    # The upload time lives on the release files, not on `info`.
    released = ""
    for f in d.get("urls", []) or []:
        released = _fmt_date(f.get("upload_time_iso_8601") or f.get("upload_time"))
        if released:
            break

    lic = info.get("license") or ""
    if not lic or len(lic) > 40:                    # some projects paste the whole licence
        lic = next((c.rsplit("::", 1)[-1].strip()
                    for c in info.get("classifiers", []) if c.startswith("License ::")), "")

    meta = " | ".join(p for p in (
        f"pypi {version}",
        f"released {released}" if released else "",
        f"requires python {info['requires_python']}" if info.get("requires_python") else "",
        f"licence {lic}" if lic else "",
    ) if p)

    return [{"title": f"{info.get('name') or pkg} {version}",
             "url": info.get("project_url") or f"https://pypi.org/project/{pkg}/",
             "snippet": clip(info.get("summary"), 220),
             "meta": meta}]


@safe
def npm_package(name: str, limit: int = 1) -> list[dict]:
    """Real current version + metadata for one npm package."""
    pkg = name.strip().split()[0].strip("`'\",()[]")
    if not pkg:
        return []
    r = get(f"https://registry.npmjs.org/{pkg}", headers=_UA)
    if r.status_code != 200:
        return []
    d = r.json()
    version = (d.get("dist-tags") or {}).get("latest") or "?"
    released = _fmt_date((d.get("time") or {}).get(version))
    latest = (d.get("versions") or {}).get(version, {})

    deps = latest.get("dependencies") or {}
    meta = " | ".join(p for p in (
        f"npm {version}",
        f"released {released}" if released else "",
        f"licence {d.get('license')}" if d.get("license") else "",
        f"{len(deps)} runtime deps",
    ) if p)

    return [{"title": f"{d.get('name') or pkg} {version}",
             "url": f"https://www.npmjs.com/package/{pkg}",
             "snippet": clip(d.get("description"), 220),
             "meta": meta}]


@safe
def github_release(repo: str, limit: int = 1) -> list[dict]:
    """Latest tagged release of `owner/name` — for tools that ship outside a
    language registry (databases, CLIs, model servers)."""
    slug = repo.strip().strip("`'\",()[]")
    if slug.count("/") != 1:
        return []
    r = get(f"https://api.github.com/repos/{slug}/releases/latest",
            headers=dict(_UA, Accept="application/vnd.github+json"))
    if r.status_code != 200:
        return []
    d = r.json()
    tag = d.get("tag_name") or "?"
    return [{"title": f"{slug} {tag}",
             "url": d.get("html_url") or f"https://github.com/{slug}",
             "snippet": clip(d.get("name") or d.get("body"), 220),
             "meta": f"release {tag} | published {_fmt_date(d.get('published_at'))}"}]
