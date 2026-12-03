"""Shared LLM generation helper supporting Gemini and Anthropic."""

import os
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
        gemini_model = model or os.environ.get("GEMINI_MODEL", "gemini-3-flash-preview")
        config_kwargs = {
            "system_instruction": system,
            "max_output_tokens": max(max_tokens, 8192),
        }
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"
        response = client.models.generate_content(
            model=gemini_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(**config_kwargs),
        )
        return (response.text or "").strip()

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
