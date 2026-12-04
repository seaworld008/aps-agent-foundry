"""Environment loading and dual-provider LLM configuration for OpenAI Agents SDK."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from agents import OpenAIChatCompletionsModel, set_tracing_disabled
from dotenv import load_dotenv
from openai import AsyncOpenAI


def load_project_env() -> None:
    """Load `.env` from repository root if present without overriding real env vars."""
    repo_root = Path(__file__).resolve().parents[2]
    env_path = repo_root / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path, override=False)


def has_llm_credentials() -> bool:
    """Return True when either OpenAI API key or compatible LLM credentials are set."""
    load_project_env()
    return bool(os.environ.get("OPENAI_API_KEY") or os.environ.get("LLM_API_KEY"))


def build_model() -> str | OpenAIChatCompletionsModel:
    """
    Build the model argument passed to `Agent(model=...)`.

    - If `LLM_BASE_URL` and `LLM_API_KEY` are configured (e.g., DeepSeek, Qwen, local vLLM),
      returns `OpenAIChatCompletionsModel` and disables OpenAI trace upload when `OPENAI_API_KEY`
      is absent.
    - Otherwise returns the configured OpenAI model name (`APS_MODEL`, default `gpt-6.2-sol`).
    """
    load_project_env()
    base_url = os.environ.get("LLM_BASE_URL", "").strip()
    custom_key = os.environ.get("LLM_API_KEY", "").strip()
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()

    if base_url and custom_key:
        if not openai_key:
            set_tracing_disabled(True)
        client = AsyncOpenAI(base_url=base_url, api_key=custom_key)
        model_name = os.environ.get("LLM_MODEL", "deepseek-chat").strip() or "deepseek-chat"
        return OpenAIChatCompletionsModel(model=model_name, openai_client=client)

    return os.environ.get("APS_MODEL", "gpt-6.2-sol").strip() or "gpt-6.2-sol"


def get_default_data_dir() -> Path:
    """Return the path to bundled sanitized factory sample fixtures."""
    source = Path(__file__).resolve().parents[2] / "data" / "sample_factory"
    if source.is_dir():
        return source
    return Path(__file__).resolve().parent / "sample_data"


def safe_json_kwargs() -> dict[str, Any]:
    """Return consistent JSON dump keyword arguments for Chinese-friendly output."""
    return {"ensure_ascii": False, "indent": 2}
