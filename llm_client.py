"""Shared LLM generation helper supporting Gemini and Anthropic."""

import os
import time
from typing import Optional

from google import genai
from google.genai import types


def active_provider() -> str:
    """Return the configured LLM provider ('gemini' or 'anthropic')."""
    explicit = os.environ.get("LLM_PROVIDER", "").strip().lower()
    if explicit in {"gemini", "anthropic"}:
        return explicit
    if os.environ.get("GEMINI_API_KEY"):
        return "gemini"
    return "anthropic"


def generate_text(
    system: str,
    user_prompt: str,
    max_tokens: int = 8192,
    model: Optional[str] = None,
    json_mode: bool = False,
) -> str:
    """Generate text from the active LLM provider using system and user prompts."""
    provider = active_provider()
    if provider == "gemini":
        api_key = os.environ["GEMINI_API_KEY"].lstrip("\ufeff").strip()
        client = genai.Client(api_key=api_key)
        primary_model = model or os.environ.get("GEMINI_MODEL", "gemini-3-flash-preview")
        fallback_model = os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-3.1-flash-lite")
        models_to_try = [primary_model]
        if fallback_model and fallback_model != primary_model:
            models_to_try.append(fallback_model)

        config_kwargs = {
            "system_instruction": system,
            "max_output_tokens": max(max_tokens, 16384),
        }
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"
        gen_config = types.GenerateContentConfig(**config_kwargs)

        last_err: Optional[Exception] = None
        for candidate_model in models_to_try:
            for attempt in range(3):
                try:
                    response = client.models.generate_content(
                        model=candidate_model,
                        contents=user_prompt,
                        config=gen_config,
                    )
                    return (response.text or "").strip()
                except Exception as exc:
                    last_err = exc
                    msg = str(exc).upper()
                    if any(code in msg for code in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED")):
                        time.sleep(5 * (attempt + 1))
                        continue
                    raise
        raise last_err  # type: ignore[misc]

    import anthropic

    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    claude_model = model or os.environ.get("CLAUDE_MODEL", "claude-opus-4-8")
    response = client.messages.create(
        model=claude_model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return "".join(
        getattr(block, "text", "")
        for block in response.content
        if getattr(block, "type", "text") == "text"
    ).strip()
