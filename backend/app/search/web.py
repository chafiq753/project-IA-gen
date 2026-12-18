import json
import logging
from collections import Counter
from urllib.parse import urlsplit

import httpx

from app.config import SEARXNG_URL

logger = logging.getLogger("app.search")

# Listes indicatives, à compléter : elles orientent le juge sans décider à sa place.
FACT_CHECKERS = {
    "misbar.com", "fatabyyano.net", "factuel.afp.com", "factcheck.afp.com",
    "factcheckarabic.afp.com", "verify-sy.com", "snopes.com", "politifact.com",
    "fullfact.org", "factcheck.org",
}
OFFICIAL = {"who.int", "un.org", "worldbank.org", "hcp.ma", "gov.ma", "gov", "gouv.fr"}
SOCIAL = {
    "facebook.com", "x.com", "twitter.com", "instagram.com", "tiktok.com",
    "youtube.com", "reddit.com", "t.me", "threads.net",
}


class SearchError(RuntimeError):
    """Le métamoteur est injoignable."""


def matches_domain(host: str, domains: set[str] | frozenset[str]) -> bool:
    return any(host == d or host.endswith("." + d) for d in domains)


def source_type(url: str) -> str:
    host = urlsplit(url).hostname or ""
    if matches_domain(host, FACT_CHECKERS):
        return "fact_checker"
    if matches_domain(host, OFFICIAL):
        return "official"
    if matches_domain(host, {"wikipedia.org"}):
        return "encyclopedia"
    if matches_domain(host, SOCIAL):
        return "social"
    return "other"


def search(
    query: str, language: str, excluded: frozenset[str] = frozenset()
) -> list[dict]:
    """Interroge SearXNG ; résultats triés par pertinence, sans les domaines exclus."""
    try:
        response = httpx.get(
            f"{SEARXNG_URL}/search",
            params={"q": query, "language": language, "format": "json"},
            timeout=40,
        )
        response.raise_for_status()
        data = response.json()
        results = data["results"]
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise SearchError(f"{type(exc).__name__} pour « {query} »") from exc
    engines = Counter(name for r in results for name in r.get("engines", []))
    logger.info(
        json.dumps(
            {
                "query": query,
                "language": language,
                "results": len(results),
                "engines": engines,
                "unresponsive": data.get("unresponsive_engines", []),
            },
            ensure_ascii=False,
        )
    )
    return [
        {
            "url": r["url"],
            "title": r.get("title") or "",
            "snippet": r.get("content") or "",
            "published": r.get("publishedDate"),
            "engines": r.get("engines", []),
        }
        for r in results
        if urlsplit(r["url"]).scheme in ("http", "https")
        and (host := urlsplit(r["url"]).hostname)
        and not matches_domain(host, excluded)
    ]
