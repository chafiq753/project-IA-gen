import ipaddress
import re
import socket

import httpx
import trafilatura

from app.search.web import matches_domain

MAX_BYTES = 3 * 1024**2
MAX_CHARS = 2500
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; FactCheckAgent/0.1; projet academique)"}


def _only_public(request: httpx.Request) -> None:
    """Refuse les adresses internes ; appelé aussi à chaque redirection."""
    for info in socket.getaddrinfo(request.url.host, None):
        if not ipaddress.ip_address(info[4][0]).is_global:
            raise httpx.RequestError("Adresse non publique refusée.", request=request)


def fetch_text(url: str, excluded: frozenset[str] = frozenset()) -> str | None:
    """Retourne le texte principal d'une page HTML, ou None en cas d'échec."""

    def not_excluded(request: httpx.Request) -> None:
        if matches_domain(request.url.host, excluded):
            raise httpx.RequestError("Domaine exclu.", request=request)

    try:
        with httpx.Client(
            follow_redirects=True,
            max_redirects=5,
            timeout=15,
            headers=HEADERS,
            event_hooks={"request": [not_excluded, _only_public]},
        ) as client, client.stream("GET", url) as response:
            response.raise_for_status()
            if "html" not in response.headers.get("content-type", ""):
                return None
            body = bytearray()
            for chunk in response.iter_bytes():
                body += chunk
                if len(body) > MAX_BYTES:
                    return None
    except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError):
        return None
    return trafilatura.extract(bytes(body), include_comments=False)


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.casefold()) if len(w) > 2 or w.isdigit()}


def relevant_passages(text: str, reference: str) -> str:
    """Garde les paragraphes les plus proches de l'affirmation, dans l'ordre."""
    target = _words(reference)
    paragraphs = [p.strip()[:MAX_CHARS] for p in text.split("\n") if p.strip()]
    ranked = sorted(
        range(len(paragraphs)), key=lambda i: -len(target & _words(paragraphs[i]))
    )
    kept, size = [], 0
    for i in ranked:
        if size + len(paragraphs[i]) <= MAX_CHARS:
            kept.append(i)
            size += len(paragraphs[i])
    return "\n".join(paragraphs[i] for i in sorted(kept))
