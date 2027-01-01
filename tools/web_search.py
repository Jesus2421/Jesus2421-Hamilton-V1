from __future__ import annotations

from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from xml.etree import ElementTree


SEARCH_URL = "https://www.bing.com/search"
MAX_RESULTS = 5
MAX_QUERY_LENGTH = 300
REQUEST_TIMEOUT_SECONDS = 15
MAX_RESPONSE_BYTES = 1_000_000


class WebSearchError(Exception):
    """Raised when a web search cannot be completed."""


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str


def search_web(query: str, limit: int = MAX_RESULTS) -> list[SearchResult]:
    query = query.strip()
    if not query:
        raise WebSearchError("Escriba una consulta después de /buscar.")
    if len(query) > MAX_QUERY_LENGTH:
        raise WebSearchError(
            f"La búsqueda es demasiado larga; el máximo es {MAX_QUERY_LENGTH} caracteres."
        )
    if limit <= 0:
        return []

    request = Request(
        f"{SEARCH_URL}?{urlencode({'q': query, 'format': 'rss'})}",
        headers={
            "User-Agent": "HamiltonGPT/1.0 (local assistant web search)",
            "Accept": "application/rss+xml, application/xml, text/xml",
        },
    )
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        raise WebSearchError(f"El buscador devolvió HTTP {exc.code}.") from exc
    except (URLError, TimeoutError) as exc:
        raise WebSearchError(f"No se pudo conectar con el buscador: {exc}") from exc
    if len(body) > MAX_RESPONSE_BYTES:
        raise WebSearchError("La respuesta del buscador superó el tamaño permitido.")

    try:
        feed = ElementTree.fromstring(body)
    except ElementTree.ParseError as exc:
        raise WebSearchError(
            "El buscador devolvió una respuesta que no se pudo interpretar."
        ) from exc
    channel = feed.find("channel") if feed.tag == "rss" else None
    if channel is None:
        raise WebSearchError(
            "El buscador devolvió una respuesta inesperada o bloqueó la consulta."
        )

    results: list[SearchResult] = []
    seen_urls: set[str] = set()
    for item in channel.findall("item"):
        title = " ".join((item.findtext("title") or "").split())
        url = (item.findtext("link") or "").strip()
        snippet = " ".join((item.findtext("description") or "").split())
        parsed_url = urlparse(url)
        if (
            title
            and parsed_url.scheme in {"http", "https"}
            and parsed_url.netloc
            and url not in seen_urls
        ):
            results.append(SearchResult(title, url, snippet))
            seen_urls.add(url)
        if len(results) >= limit:
            break
    return results
