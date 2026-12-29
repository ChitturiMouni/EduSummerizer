# =====================================================
# EduSummerizer Central AI Client
# backend/ai_client.py
#
# Single source of truth for the AI provider.
# The SDK used is the OpenAI-compatible client. The
# provider endpoint (base_url) and API key come from
# config.py / .env so there is ONE place to change them.
#
# NOTE: base_url defaults to Groq. Blackbox is also supported with
# OPENAI_BASE_URL=https://enterprise.blackbox.ai/v1 and BLACKBOX_API_KEY.
# =====================================================

import os

from config import Config


def _get_api_key():
    """Return the API key for the configured provider.

    Precedence:
      1. The provider-specific key matching OPENAI_BASE_URL.
      2. OPENAI_API_KEY for backwards compatibility.
    Falls back to empty string so we never hardcode a secret.
    """
    if "groq.com" in Config.OPENAI_BASE_URL:
        return (
            os.getenv("GROQ_API_KEY", "")
            or (Config.GROQ_API_KEY or "")
            or os.getenv("OPENAI_API_KEY", "")
            or (Config.OPENAI_API_KEY or "")
        )

    if "blackbox.ai" in Config.OPENAI_BASE_URL:
        return (
            os.getenv("BLACKBOX_API_KEY", "")
            or (Config.BLACKBOX_API_KEY or "")
            or os.getenv("OPENAI_API_KEY", "")
            or (Config.OPENAI_API_KEY or "")
        )

    return os.getenv("OPENAI_API_KEY", "") or (Config.OPENAI_API_KEY or "")


def get_client():
    """Build and return an OpenAI-compatible client using the
    provider and key configured in .env / config.py."""
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError(
            "The OpenAI SDK is unavailable or incompatible. Reinstall requirements.txt."
        ) from exc
    api_key = _get_api_key()
    if not api_key:
        raise RuntimeError(
            "No AI provider API key configured. Set BLACKBOX_API_KEY for "
            "Blackbox, GROQ_API_KEY for Groq, or OPENAI_API_KEY for OpenAI."
        )

    return OpenAI(
        api_key=api_key,
        base_url=Config.OPENAI_BASE_URL,
    )


def get_model():
    """Return the AI model name from config."""
    return Config.AI_MODEL


