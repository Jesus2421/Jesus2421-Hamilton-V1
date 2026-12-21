import unittest
from unittest.mock import patch

from core.controller import HamiltonController
from tools.web_search import SearchResult
from tools.web_search import (
    MAX_QUERY_LENGTH,
    WebSearchError,
    search_web,
)


SAMPLE_HTML = """
<div class="result">
  <a class="result__a" href="https://example.com/one">Example <b>One</b></a>
  <a class="result__snippet">A useful <b>summary</b>.</a>
</div>
<div class="result">
  <a class="result__a" href="//invalid.example/two">Invalid scheme</a>
  <a class="result__snippet">This should not be returned.</a>
</div>
<div class="result">
  <a class="result__a" href="https://duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2Ftwo">Example Two</a>
  <a class="result__snippet">Second result.</a>
</div>
"""


class WebSearchTests(unittest.TestCase):
    def test_parses_results_and_ignores_non_http_urls(self) -> None:
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _limit):
                return SAMPLE_HTML.encode("utf-8")

        with patch("tools.web_search.urlopen", return_value=FakeResponse()):
            results = search_web("Hamilton")

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].title, "Example One")
        self.assertEqual(results[0].url, "https://example.com/one")
        self.assertEqual(results[0].snippet, "A useful summary.")
        self.assertEqual(results[1].url, "https://example.org/two")

    def test_rejects_empty_or_overlong_queries(self) -> None:
        with self.assertRaises(WebSearchError):
            search_web("  ")
        with self.assertRaises(WebSearchError):
            search_web("x" * (MAX_QUERY_LENGTH + 1))

    def test_deduplicates_results(self) -> None:
        duplicate_html = SAMPLE_HTML + """
        <div class="result">
          <a class="result__a" href="https://example.com/one">Duplicate</a>
          <a class="result__snippet">Duplicate result.</a>
        </div>
        """

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _limit):
                return duplicate_html.encode("utf-8")

        with patch("tools.web_search.urlopen", return_value=FakeResponse()):
            results = search_web("Hamilton")

        self.assertEqual(
            sum(result.url == "https://example.com/one" for result in results),
            1,
        )

    def test_controller_sends_search_results_to_the_model(self) -> None:
        result = SearchResult("Example", "https://example.com", "A summary.")
        with (
            patch("core.controller.ConversationMemory"),
            patch("core.controller.search_web", return_value=[result]),
            patch.object(HamiltonController, "_send_message") as send_message,
        ):
            controller = HamiltonController("qwen2.5:15b")
            controller._search_and_respond("Hamilton")

        args = send_message.call_args.args
        self.assertEqual(args[0], "Hamilton")
        self.assertIn("https://example.com", args[1])


if __name__ == "__main__":
    unittest.main()
