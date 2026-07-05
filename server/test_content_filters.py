import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from config import Settings
from content_filters import (
    SUBSTACK_FILTER,
    TWITTER_FILTER,
    apply_content_filter,
    extract_html_from_scrape,
    filter_for_url,
    format_filtered_content,
    is_substack_url,
    is_twitter_url,
)
from scraper import resolve_remember_content

SAMPLE_TWEET_HTML = """
<article data-tweet-id="123">
  <div><div>
    <div>
      <div>sib</div>
      <div><div><div><div><a href="/udayan_w">Udayan Walvekar</a></div></div></div></div>
    </div>
  </div></div>
  <div dir="auto">Hello from the buildathon</div>
  <div dir="auto">Second line</div>
</article>
"""

SAMPLE_SUBSTACK_HTML = """
<html>
<head>
""" + "\n".join(
    f'<link rel="preload" href="/link-{i}" />' for i in range(1, 28)
) + """
<link rel="canonical" href="https://example.substack.com/p/hello-world" />
</head>
<body>
<article class="newsletter-post">
  <div class="post-header">
    <div class="color-pub-primary-text-NyXPlw">Jane Doe</div>
  </div>
  <div class="available-content">
    <p>First paragraph.</p>
    <p>Second paragraph.</p>
  </div>
</article>
</body>
</html>
"""


def test_is_twitter_url():
    assert is_twitter_url("https://x.com/user/status/1")
    assert is_twitter_url("https://twitter.com/user/status/1")
    assert is_twitter_url("https://www.twitter.com/user/status/1")
    assert not is_twitter_url("https://example.com")


def test_is_substack_url():
    assert is_substack_url("https://a16zbuild.substack.com/p/why-you-should-work-at-11x")
    assert is_substack_url("https://example.substack.com")
    assert not is_substack_url("https://example.com")


def test_filter_for_url():
    assert filter_for_url("https://x.com/user/status/1") is TWITTER_FILTER
    assert filter_for_url("https://example.substack.com/p/post") is SUBSTACK_FILTER
    assert filter_for_url("https://example.com") is None


def test_extract_html_from_scrape_results_shape():
    payload = '{"results":[{"content":"<p>tweet</p>"}]}'
    assert extract_html_from_scrape(payload) == "<p>tweet</p>"


def test_extract_html_from_scrape_html_key():
    payload = '{"html":"<p>legacy</p>"}'
    assert extract_html_from_scrape(payload) == "<p>legacy</p>"


def test_apply_twitter_filter():
    fields = apply_content_filter(SAMPLE_TWEET_HTML, TWITTER_FILTER)
    assert fields["author"] == "Udayan Walvekar"
    assert fields["tweet"] == "Hello from the buildathon Second line"


def test_apply_substack_filter():
    fields = apply_content_filter(SAMPLE_SUBSTACK_HTML, SUBSTACK_FILTER)
    assert fields["author_name"] == "Jane Doe"
    assert fields["post_id"] == "https://example.substack.com/p/hello-world"
    assert fields["content"] == "First paragraph. Second paragraph."


def test_format_filtered_content():
    text = format_filtered_content({"author": "alice", "tweet": "hi"})
    assert "Author: alice" in text
    assert "Tweet: hi" in text


def test_resolve_remember_content_applies_twitter_filter():
    import json

    settings = Settings(DECODO_AUTH_HEADER="Basic test")
    scrape_payload = json.dumps({"results": [{"content": SAMPLE_TWEET_HTML}]})
    with patch("scraper.scrape_url", new=AsyncMock(return_value=scrape_payload)):
        resolved = asyncio.run(
            resolve_remember_content("https://x.com/user/status/123", settings)
        )

    assert resolved.url == "https://x.com/user/status/123"
    assert "Author: Udayan Walvekar" in resolved.content
    assert "Tweet: Hello from the buildathon Second line" in resolved.content
    assert '{"results"' not in resolved.content


def test_resolve_remember_content_applies_substack_filter():
    import json

    settings = Settings(DECODO_AUTH_HEADER="Basic test")
    scrape_payload = json.dumps({"results": [{"content": SAMPLE_SUBSTACK_HTML}]})
    with patch("scraper.scrape_url", new=AsyncMock(return_value=scrape_payload)):
        resolved = asyncio.run(
            resolve_remember_content(
                "https://example.substack.com/p/hello-world", settings
            )
        )

    assert resolved.url == "https://example.substack.com/p/hello-world"
    assert "Author Name: Jane Doe" in resolved.content
    assert "Content: First paragraph. Second paragraph." in resolved.content


@pytest.mark.integration
def test_resolve_remember_content_live_substack_url():
    settings = Settings()
    if not settings.decodo_configured:
        pytest.skip("DECODO_AUTH_HEADER not configured")

    resolved = asyncio.run(
        resolve_remember_content(
            "https://a16zbuild.substack.com/p/why-you-should-work-at-11x",
            settings,
        )
    )

    assert resolved.url == "https://a16zbuild.substack.com/p/why-you-should-work-at-11x"
    assert "Author Name:" in resolved.content
    assert "11x" in resolved.content


@pytest.mark.integration
def test_resolve_remember_content_live_twitter_url():
    settings = Settings()
    if not settings.decodo_configured:
        pytest.skip("DECODO_AUTH_HEADER not configured")

    resolved = asyncio.run(
        resolve_remember_content(
            "https://x.com/udayan_w/status/2072572774728847670?s=12",
            settings,
        )
    )

    assert resolved.url == "https://x.com/udayan_w/status/2072572774728847670?s=12"
    assert "Author: Udayan Walvekar" in resolved.content
    assert "Hermes Buildathon" in resolved.content
