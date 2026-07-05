import json

from remember_payload import build_remember_payload


def test_build_remember_payload_text_only():
    payload = json.loads(build_remember_payload(app_name="slack-bot", content="hello"))
    assert payload == {"appName": "slack-bot", "content": "hello"}


def test_build_remember_payload_with_url():
    payload = json.loads(
        build_remember_payload(
            app_name="slack-bot",
            content="Author: Alice\nTweet: hi",
            url="https://x.com/user/status/1",
        )
    )
    assert payload == {
        "appName": "slack-bot",
        "url": "https://x.com/user/status/1",
        "content": "Author: Alice\nTweet: hi",
    }


def test_build_remember_payload_omits_app_name_when_missing():
    payload = json.loads(
        build_remember_payload(content="hello", url="https://example.com")
    )
    assert payload == {"content": "hello", "url": "https://example.com"}
