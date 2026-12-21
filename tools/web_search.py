from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen


SEARCH_URL = "https://html.duckduckgo.com/html/"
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


class _DuckDuckGoParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.results: list[SearchResult] = []
        self._active_field: str | None = None
        self._field_depth = 0
        self._field_data: list[str] = []
        self._title = ""
        self._url = ""
        self._snippet = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        classes = set((attributes.get("class") or "").split())
        if self._active_field is None:
            if tag == "a" and "result__a" in classes:
                self._start_field("title")
                self._url = self._normalize_url(attributes.get("href") or "")
            elif "result__snippet" in classes:
                self._start_field("snippet")
            return
        self._field_depth += 1

    def handle_data(self, data: str) -> None:
        if self._active_field is not None:
            self._field_data.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._active_field is None:
            return
        self._field_depth -= 1
        if self._field_depth > 0:
            return

        value = " ".join(" ".join(self._field_data).split())
        value = re.sub(r"\s+([.,!?;:])", r"\1", value)
        if self._active_field == "title":
            self._title = value
        else:
            self._snippet = value
            if self._title and self._url:
                self.results.append(SearchResult(self._title, self._url, self._snippet))
            self._title = ""
            self._url = ""
            self._snippet = ""
        self._active_field = None
        self._field_data = []

    def _start_field(self, field: str) -> None:
        self._active_field = field
        self._field_depth = 1
        self._field_data = []

    @staticmethod
    def _normalize_url(url: str) -> str:
        parsed = urlparse(url)
        if parsed.path == "/l/" and parsed.hostname in {
            "duckduckgo.com",
            "www.duckduckgo.com",
            "html.duckduckgo.com",
        }:
            url = parse_qs(parsed.query).get("uddg", [""])[0]
            parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            return ""
        return url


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
        f"{SEARCH_URL}?{urlencode({'q': query})}",
        headers={
            "User-Agent": "HamiltonGPT/1.0 (local assistant web search)",
            "Accept": "text/html",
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

    parser = _DuckDuckGoParser()
    parser.feed(body.decode("utf-8", errors="replace"))
    results: list[SearchResult] = []
    seen_urls: set[str] = set()
    for result in parser.results:
        if result.url and result.url not in seen_urls:
            results.append(result)
            seen_urls.add(result.url)
        if len(results) >= limit:
            break
    return results
