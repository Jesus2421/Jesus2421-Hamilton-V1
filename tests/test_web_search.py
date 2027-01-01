import unittest
from unittest.mock import patch

from core.controller import HamiltonController
from tools.web_search import SearchResult
from tools.web_search import (
    MAX_QUERY_LENGTH,
    WebSearchError,
    search_web,
)


SAMPLE_RSS = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel>
  <title>Bing: Hamilton</title>
  <item>
    <title>Example One</title>
    <link>https://example.com/one</link>
    <description>A useful summary.</description>
  </item>
  <item>
    <title>Invalid scheme</title>
    <link>file:///invalid</link>
    <description>This should not be returned.</description>
  </item>
  <item>
    <title>Example Two</title>
    <link>https://example.org/two</link>
    <description>Second result.</description>
  </item>
</channel></rss>
"""


class WebSearchTests(unittest.TestCase):
    def test_parses_rss_results_and_ignores_non_http_urls(self) -> None:
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _limit):
                return SAMPLE_RSS.encode("utf-8")

        with patch("tools.web_search.urlopen", return_value=FakeResponse()):
            results = search_web("Hamilton")

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].title, "Example One")
        self.assertEqual(results[0].url, "https://example.com/one")
        self.assertEqual(results[0].snippet, "A useful summary.")
        self.assertEqual(results[1].url, "https://example.org/two")

    def test_requests_bing_rss(self) -> None:
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _limit):
                return SAMPLE_RSS.encode("utf-8")

        with patch("tools.web_search.urlopen", return_value=FakeResponse()) as urlopen_mock:
            search_web("Hamilton")

        request = urlopen_mock.call_args.args[0]
        self.assertIn("format=rss", request.full_url)

    def test_rejects_empty_or_overlong_queries(self) -> None:
        with self.assertRaises(WebSearchError):
            search_web("  ")
        with self.assertRaises(WebSearchError):
            search_web("x" * (MAX_QUERY_LENGTH + 1))

    def test_deduplicates_results(self) -> None:
        duplicate_rss = SAMPLE_RSS.replace(
            "</channel>",
            """<item>
              <title>Duplicate</title>
              <link>https://example.com/one</link>
              <description>Duplicate result.</description>
            </item></channel>""",
        )

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _limit):
                return duplicate_rss.encode("utf-8")

        with patch("tools.web_search.urlopen", return_value=FakeResponse()):
            results = search_web("Hamilton")

        self.assertEqual(
            sum(result.url == "https://example.com/one" for result in results),
            1,
        )

    def test_rejects_block_page_instead_of_reporting_no_results(self) -> None:
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _limit):
                return b"<html>Verification required</html>"

        with patch("tools.web_search.urlopen", return_value=FakeResponse()):
            with self.assertRaisesRegex(WebSearchError, "bloque"):
                search_web("Hamilton")

    def test_returns_empty_list_for_valid_feed_without_matches(self) -> None:
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _limit):
                return b"<rss><channel><title>Bing: unlikely</title></channel></rss>"

        with patch("tools.web_search.urlopen", return_value=FakeResponse()):
            self.assertEqual(search_web("unlikely query"), [])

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
