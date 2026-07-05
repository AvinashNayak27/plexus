"""Declarative HTML content filters for scraped remember URLs."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlparse

from lxml import html as lxml_html

TWITTER_FILTER: dict[str, Any] = {
    "root": {
        "author": {
            "_fns": [
                {
                    "_fn": "xpath_one",
                    "_args": [
                        "//article[@data-tweet-id]/div/div/div[1]/div[2]/div/div[1]/div[1]/a/text()"
                    ],
                },
                {"_fn": "regex_search", "_args": [r"^\s*(.[\s\S]*?)\s*$", 1]},
            ]
        },
        "tweet": {
            "_fns": [
                {"_fn": "xpath", "_args": ["//article[@data-tweet-id]//div[@dir='auto']"]},
                {"_fn": "xpath", "_args": ["normalize-space(.)"]},
                {"_fn": "join", "_args": " "},
            ]
        },
    }
}

SUBSTACK_FILTER: dict[str, Any] = {
    "root": {
        "author_name": {
            "_fns": [
                {
                    "_fn": "xpath",
                    "_args": [
                        "//article[contains(@class, 'newsletter-post')]//div[contains(@class, 'post-header')]//div[contains(@class, 'color-pub-primary-text-NyXPlw')]"
                    ],
                },
                {"_fn": "xpath", "_args": ["normalize-space(.)"]},
                {"_fn": "join", "_args": " "},
            ]
        },
        "post_id": {
            "_fns": [
                {
                    "_fn": "xpath_one",
                    "_args": ["/html/head/link[position()=28]/@href"],
                },
                {"_fn": "regex_search", "_args": [r"^\s*(.[\s\S]*?)\s*$", 1]},
            ]
        },
        "content": {
            "_fns": [
                {
                    "_fn": "xpath",
                    "_args": [
                        "//article[contains(@class, 'newsletter-post')]//div[contains(@class, 'available-content')]"
                    ],
                },
                {"_fn": "xpath", "_args": ["normalize-space(.)"]},
                {"_fn": "join", "_args": " "},
            ]
        },
    }
}

_TWITTER_HOSTS = {"x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com"}


def is_twitter_url(url: str) -> bool:
    host = urlparse(url.strip()).netloc.lower()
    return host in _TWITTER_HOSTS


def is_substack_url(url: str) -> bool:
    host = urlparse(url.strip()).netloc.lower()
    return host == "substack.com" or host.endswith(".substack.com")


def filter_for_url(url: str) -> dict[str, Any] | None:
    if is_twitter_url(url):
        return TWITTER_FILTER
    if is_substack_url(url):
        return SUBSTACK_FILTER
    return None


def extract_html_from_scrape(scrape_response: str) -> str:
    try:
        data = json.loads(scrape_response)
    except json.JSONDecodeError:
        return scrape_response

    if not isinstance(data, dict):
        return scrape_response

    if html := data.get("html"):
        return str(html)

    results = data.get("results")
    if isinstance(results, list) and results:
        first = results[0]
        if isinstance(first, dict) and (content := first.get("content")):
            return str(content)

    return scrape_response


def apply_content_filter(html: str, template: dict[str, Any]) -> dict[str, str]:
    tree = lxml_html.fromstring(html)
    root = template.get("root")
    if not isinstance(root, dict):
        raise ValueError("Filter template must include a root object")

    extracted: dict[str, str] = {}
    for field, spec in root.items():
        if not isinstance(spec, dict) or "_fns" not in spec:
            continue
        value = _run_pipeline(tree, spec["_fns"])
        if value is None or value == "":
            raise ValueError(f"Filter did not extract {field!r}")
        extracted[field] = str(value)
    return extracted


def format_filtered_content(fields: dict[str, str]) -> str:
    lines: list[str] = []
    for key, value in fields.items():
        label = key.replace("_", " ").title()
        lines.append(f"{label}: {value}")
    return "\n".join(lines)


def _run_pipeline(tree: Any, fns: list[dict[str, Any]]) -> Any:
    context: Any = tree
    for step in fns:
        fn = step.get("_fn")
        args = step.get("_args")
        if fn == "xpath_one":
            matches = _xpath(context, str(args[0]))
            context = matches[0] if matches else ""
        elif fn == "xpath":
            if isinstance(context, list):
                context = [_xpath_one(item, str(args[0])) for item in context]
            else:
                context = _xpath(context, str(args[0]))
        elif fn == "regex_search":
            pattern, group = str(args[0]), int(args[1])
            match = re.search(pattern, str(context))
            context = match.group(group) if match else ""
        elif fn == "join":
            separator = str(args) if not isinstance(args, list) else str(args[0])
            context = separator.join(str(item) for item in context if item)
        else:
            raise ValueError(f"Unknown filter function: {fn}")
    return context


def _xpath(context: Any, expression: str) -> list[Any]:
    if isinstance(context, list):
        results: list[Any] = []
        for item in context:
            results.extend(_xpath(item, expression))
        return results
    result = context.xpath(expression)
    if isinstance(result, list):
        return result
    return [result]


def _xpath_one(context: Any, expression: str) -> Any:
    matches = _xpath(context, expression)
    if not matches:
        return ""
    value = matches[0]
    if hasattr(value, "text_content"):
        return value.text_content()
    return value
