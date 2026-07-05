"""Fetch page content via Decodo when remember input is a URL."""

from __future__ import annotations

from urllib.parse import urlparse

import httpx

from config import Settings
from content_filters import (
    apply_content_filter,
    extract_html_from_scrape,
    filter_for_url,
    format_filtered_content,
)
from remember_payload import ResolvedRememberContent

DECODO_SCRAPE_URL = "https://scraper-api.decodo.com/v2/scrape"


def is_url(text: str) -> bool:
    parsed = urlparse(text.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


async def scrape_url(url: str, settings: Settings) -> str:
    if not settings.decodo_configured:
        raise RuntimeError(
            "Decodo scraper is not configured. Set DECODO_AUTH_HEADER in .env to remember URLs."
        )

    payload = {
        "url": url.strip(),
        "proxy_pool": "standard",
        "headless": "html",
    }
    headers = {
        "accept": "application/json",
        "content-type": "application/json",
        "authorization": settings.decodo_auth_header,
    }

    async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=30.0)) as client:
        response = await client.post(DECODO_SCRAPE_URL, json=payload, headers=headers)

    if response.status_code >= 400:
        raise RuntimeError(f"URL scrape failed ({response.status_code}): {response.text}")

    return response.text


async def resolve_remember_content(content: str, settings: Settings) -> ResolvedRememberContent:
    if not is_url(content):
        return ResolvedRememberContent(content=content)

    url = content.strip()
    scraped = await scrape_url(url, settings)

    template = filter_for_url(url)
    if template is not None:
        html = extract_html_from_scrape(scraped)
        fields = apply_content_filter(html, template)
        return ResolvedRememberContent(content=format_filtered_content(fields), url=url)

    return ResolvedRememberContent(content=scraped, url=url)
