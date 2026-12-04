"""Free-tier LLM model configuration, fallback routing, and JSON safety shield.

Uses only Python's standard library so all 4 agents share one zero-dependency
caller with timeouts, rate-limit retries, and automatic provider fallback.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import time
from typing import Any, Callable
import urllib.error
import urllib.request


@dataclass(frozen=True)
class ModelProfile:
    """Configuration for a single LLM provider + model."""

    provider: str
    model_id: str
    base_url: str
    api_key_env: str
    timeout_sec: float = 20.0
    temperature: float = 0.1


def load_dotenv_file(env_path: str | Path = ".env") -> None:
    """Load KEY=VALUE pairs from a local .env file into os.environ if unset."""
    path = Path(env_path)
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Strip markdown fences/chatter and parse a JSON object from LLM text."""
    if not raw_text or not raw_text.strip():
        raise ValueError("Model returned empty text.")

    cleaned = raw_text.strip()

    # Remove ```json ... ``` or ``` ... ``` wrappers if present
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    # First try direct JSON parsing
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Fallback: locate the outermost {...} block inside conversational text
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        parsed = json.loads(cleaned[start : end + 1])
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("No valid JSON object found in model output.")


def _default_http_post(
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    timeout_sec: float,
) -> dict[str, Any]:
    """Send an OpenAI-compatible chat completion HTTP POST using stdlib urllib."""
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url=url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout_sec) as response:
        return json.loads(response.read().decode("utf-8"))


def build_default_profiles() -> dict[str, list[ModelProfile]]:
    """Build ordered primary -> fallback chains for 'fast' and 'reasoning' roles."""
    timeout = float(os.getenv("LLM_TIMEOUT_SECONDS", "20"))

    groq_fast = ModelProfile(
        provider="groq",
        model_id=os.getenv("GROQ_FAST_MODEL", "llama-3.3-70b-versatile"),
        base_url="https://api.groq.com/openai/v1/chat/completions",
        api_key_env="GROQ_API_KEY",
        timeout_sec=timeout,
        temperature=0.0,
    )
    gemini_fast = ModelProfile(
        provider="gemini",
        model_id=os.getenv("GEMINI_FAST_MODEL", "gemini-2.5-flash"),
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        api_key_env="GEMINI_API_KEY",
        timeout_sec=timeout,
        temperature=0.0,
    )
    gemini_reasoning = ModelProfile(
        provider="gemini",
        model_id=os.getenv("GEMINI_REASONING_MODEL", "gemini-2.5-flash"),
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        api_key_env="GEMINI_API_KEY",
        timeout_sec=timeout,
        temperature=0.1,
    )
    openrouter_fallback = ModelProfile(
        provider="openrouter",
        model_id=os.getenv(
            "OPENROUTER_FALLBACK_MODEL",
            "meta-llama/llama-3.3-70b-instruct:free",
        ),
        base_url="https://openrouter.ai/api/v1/chat/completions",
        api_key_env="OPENROUTER_API_KEY",
        timeout_sec=timeout,
        temperature=0.1,
    )

    return {
        # Fast classification (Triage): Groq -> Gemini -> OpenRouter
        "fast": [groq_fast, gemini_fast, openrouter_fallback],
        # Complex decisions (Detonation, Bisect, Benchmark): Gemini -> Groq -> OpenRouter
        "reasoning": [gemini_reasoning, groq_fast, openrouter_fallback],
    }


class ModelRouter:
    """Multi-provider free-tier router with retries, rate-limit handling, and fallback."""

    def __init__(
        self,
        profiles_by_role: dict[str, list[ModelProfile]] | None = None,
        max_retries_per_provider: int | None = None,
        retry_backoff_sec: float = 1.5,
        http_post_fn: Callable[..., dict[str, Any]] | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        load_env: bool = True,
    ) -> None:
        if load_env:
            load_dotenv_file()
        self.profiles_by_role = profiles_by_role or build_default_profiles()
        self.max_retries_per_provider = (
            max_retries_per_provider
            if max_retries_per_provider is not None
            else int(os.getenv("LLM_MAX_RETRIES_PER_PROVIDER", "2"))
        )
        self.retry_backoff_sec = retry_backoff_sec
        self.http_post_fn = http_post_fn or _default_http_post
        self.sleep_fn = sleep_fn

    def _invoke_once(
        self,
        profile: ModelProfile,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        """Send one chat-completion request and return the assistant text content."""
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        if profile.provider == "openrouter":
            headers["HTTP-Referer"] = "https://github.com/ayushk-01-ak/package-patrol"
            headers["X-Title"] = "Package Patrol"

        payload = {
            "model": profile.model_id,
            "temperature": profile.temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        raw_response = self.http_post_fn(
            profile.base_url,
            headers,
            payload,
            profile.timeout_sec,
        )
        choices = raw_response.get("choices") or []
        if not choices:
            raise ValueError("Provider response contained no choices.")
        content = choices[0].get("message", {}).get("content", "")
        if not isinstance(content, str):
            raise ValueError("Provider message content was not text.")
        return content

    def call_json(
        self,
        role: str,
        system_prompt: str,
        user_prompt: str,
        required_keys: list[str] | None = None,
    ) -> dict[str, Any]:
        """Call the role's model chain and return a validated JSON wrapper dict.

        Never raises unhandled provider exceptions; if all providers fail,
        returns ok=False with a full audit trace in 'attempts'.
        """
        if role not in self.profiles_by_role:
            return {
                "ok": False,
                "data": None,
                "provider": None,
                "model": None,
                "attempts": [],
                "error": f"Unknown model role: {role}",
            }

        attempts: list[dict[str, Any]] = []
        profiles = self.profiles_by_role[role]

        for profile in profiles:
            api_key = os.getenv(profile.api_key_env, "").strip()
            if not api_key:
                attempts.append(
                    {
                        "provider": profile.provider,
                        "model": profile.model_id,
                        "status": "skipped_missing_key",
                        "detail": f"Env var {profile.api_key_env} is not set.",
                    }
                )
                continue

            for attempt_num in range(1, self.max_retries_per_provider + 1):
                try:
                    raw_text = self._invoke_once(
                        profile=profile,
                        api_key=api_key,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                    )
                    parsed = extract_json_object(raw_text)

                    if required_keys:
                        missing = [k for k in required_keys if k not in parsed]
                        if missing:
                            raise ValueError(f"Missing required JSON keys: {missing}")

                    attempts.append(
                        {
                            "provider": profile.provider,
                            "model": profile.model_id,
                            "attempt": attempt_num,
                            "status": "success",
                        }
                    )
                    return {
                        "ok": True,
                        "data": parsed,
                        "provider": profile.provider,
                        "model": profile.model_id,
                        "attempts": attempts,
                        "error": None,
                    }

                except urllib.error.HTTPError as exc:
                    status_code = exc.code
                    reason = "rate_limited" if status_code == 429 else f"http_{status_code}"
                    attempts.append(
                        {
                            "provider": profile.provider,
                            "model": profile.model_id,
                            "attempt": attempt_num,
                            "status": reason,
                            "detail": str(exc),
                        }
                    )
                    # On 401/403 (bad key) or 400 (bad model), skip immediately to fallback
                    if status_code in (400, 401, 403, 404):
                        break
                    if attempt_num < self.max_retries_per_provider:
                        self.sleep_fn(self.retry_backoff_sec * attempt_num)

                except (TimeoutError, urllib.error.URLError) as exc:
                    attempts.append(
                        {
                            "provider": profile.provider,
                            "model": profile.model_id,
                            "attempt": attempt_num,
                            "status": "timeout_or_network_error",
                            "detail": str(exc),
                        }
                    )
                    if attempt_num < self.max_retries_per_provider:
                        self.sleep_fn(self.retry_backoff_sec * attempt_num)

                except (ValueError, json.JSONDecodeError) as exc:
                    attempts.append(
                        {
                            "provider": profile.provider,
                            "model": profile.model_id,
                            "attempt": attempt_num,
                            "status": "invalid_json",
                            "detail": str(exc),
                        }
                    )
                    if attempt_num < self.max_retries_per_provider:
                        self.sleep_fn(0.2)

        return {
            "ok": False,
            "data": None,
            "provider": None,
            "model": None,
            "attempts": attempts,
            "error": "All configured LLM providers failed or had missing API keys.",
        }