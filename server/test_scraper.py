import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from config import Settings
from scraper import is_url, resolve_remember_content, scrape_url


def test_is_url():
    assert is_url("https://x.com/user/status/123")
    assert is_url("http://example.com")
    assert not is_url("hello world")
    assert not is_url("ftp://example.com")


def test_resolve_remember_content_passthrough():
    settings = Settings()
    resolved = asyncio.run(resolve_remember_content("plain text", settings))
    assert resolved.content == "plain text"
    assert resolved.url is None


def test_resolve_remember_content_scrapes_url():
    settings = Settings(DECODO_AUTH_HEADER="Basic test")
    with patch("scraper.scrape_url", new=AsyncMock(return_value='{"html":"<p>hi</p>"}')) as mock_scrape:
        resolved = asyncio.run(resolve_remember_content("https://example.com/page", settings))

    mock_scrape.assert_awaited_once_with("https://example.com/page", settings)
    assert resolved.url == "https://example.com/page"
    assert '{"html":"<p>hi</p>"}' in resolved.content


def test_scrape_url_requires_config():
    settings = Settings(DECODO_AUTH_HEADER="")
    with pytest.raises(RuntimeError, match="Decodo scraper is not configured"):
        asyncio.run(scrape_url("https://example.com", settings))
