"""Offline unit tests for agents/model_config.py (no real API keys needed)."""

import io
from pathlib import Path
import sys
import urllib.error

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from agents.model_config import ModelProfile, ModelRouter, extract_json_object


def _fake_chat_response(text: str) -> dict:
    return {"choices": [{"message": {"content": text}}]}


def _make_profiles() -> dict[str, list[ModelProfile]]:
    primary = ModelProfile(
        provider="groq",
        model_id="fast-model",
        base_url="https://mock.groq/chat",
        api_key_env="TEST_GROQ_KEY",
    )
    backup = ModelProfile(
        provider="gemini",
        model_id="backup-model",
        base_url="https://mock.gemini/chat",
        api_key_env="TEST_GEMINI_KEY",
    )
    return {"fast": [primary, backup]}


def test_fast_role_returns_valid_json(monkeypatch):
    monkeypatch.setenv("TEST_GROQ_KEY", "fake-key-1")
    monkeypatch.setenv("TEST_GEMINI_KEY", "fake-key-2")

    def fake_post(url, headers, payload, timeout):
        return _fake_chat_response('{"error_class": "api_rename", "confidence": 0.95}')

    router = ModelRouter(
        profiles_by_role=_make_profiles(),
        http_post_fn=fake_post,
        sleep_fn=lambda _: None,
        load_env=False,
    )
    res = router.call_json("fast", "sys", "usr", required_keys=["error_class", "confidence"])

    assert res["ok"] is True
    assert res["provider"] == "groq"
    assert res["data"]["error_class"] == "api_rename"


def test_extract_json_strips_markdown_and_chatter():
    messy = 'Sure! Here is your result:\n```json\n{"verdict": "quarantine"}\n```\nHope that helps.'
    assert extract_json_object(messy) == {"verdict": "quarantine"}


def test_rate_limit_429_falls_back_to_backup_provider(monkeypatch):
    monkeypatch.setenv("TEST_GROQ_KEY", "fake-key-1")
    monkeypatch.setenv("TEST_GEMINI_KEY", "fake-key-2")

    def fake_post(url, headers, payload, timeout):
        if "groq" in url:
            raise urllib.error.HTTPError(
                url, 429, "Too Many Requests", {}, io.BytesIO(b"rate limited")
            )
        return _fake_chat_response('{"error_class": "version_drift"}')

    router = ModelRouter(
        profiles_by_role=_make_profiles(),
        max_retries_per_provider=2,
        http_post_fn=fake_post,
        sleep_fn=lambda _: None,
        load_env=False,
    )
    res = router.call_json("fast", "sys", "usr", required_keys=["error_class"])

    assert res["ok"] is True
    assert res["provider"] == "gemini"
    assert any(a["status"] == "rate_limited" for a in res["attempts"])


def test_timeout_falls_back_to_backup_provider(monkeypatch):
    monkeypatch.setenv("TEST_GROQ_KEY", "fake-key-1")
    monkeypatch.setenv("TEST_GEMINI_KEY", "fake-key-2")

    def fake_post(url, headers, payload, timeout):
        if "groq" in url:
            raise TimeoutError("Read operation timed out")
        return _fake_chat_response('{"status": "recovered"}')

    router = ModelRouter(
        profiles_by_role=_make_profiles(),
        max_retries_per_provider=2,
        http_post_fn=fake_post,
        sleep_fn=lambda _: None,
        load_env=False,
    )
    res = router.call_json("fast", "sys", "usr", required_keys=["status"])

    assert res["ok"] is True
    assert res["provider"] == "gemini"
    assert any(a["status"] == "timeout_or_network_error" for a in res["attempts"])


def test_invalid_json_or_missing_keys_triggers_fallback(monkeypatch):
    monkeypatch.setenv("TEST_GROQ_KEY", "fake-key-1")
    monkeypatch.setenv("TEST_GEMINI_KEY", "fake-key-2")

    def fake_post(url, headers, payload, timeout):
        if "groq" in url:
            return _fake_chat_response("Sorry, I am just a language model.")
        return _fake_chat_response('{"error_class": "transitive_conflict"}')

    router = ModelRouter(
        profiles_by_role=_make_profiles(),
        max_retries_per_provider=1,
        http_post_fn=fake_post,
        sleep_fn=lambda _: None,
        load_env=False,
    )
    res = router.call_json("fast", "sys", "usr", required_keys=["error_class"])

    assert res["ok"] is True
    assert res["provider"] == "gemini"
    assert any(a["status"] == "invalid_json" for a in res["attempts"])


def test_missing_api_keys_fails_gracefully_without_crashing(monkeypatch):
    monkeypatch.delenv("TEST_GROQ_KEY", raising=False)
    monkeypatch.delenv("TEST_GEMINI_KEY", raising=False)

    router = ModelRouter(
        profiles_by_role=_make_profiles(),
        sleep_fn=lambda _: None,
        load_env=False,
    )
    res = router.call_json("fast", "sys", "usr")

    assert res["ok"] is False
    assert res["data"] is None
    assert len(res["attempts"]) == 2
    assert all(a["status"] == "skipped_missing_key" for a in res["attempts"])