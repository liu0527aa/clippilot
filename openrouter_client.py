"""OpenRouter API client factory used by demo scripts."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(Path(__file__).parent / ".env")

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
VISION_MODEL = "bytedance-seed/seed-1.6-flash"
TEXT_MODEL = "bytedance-seed/seed-1.6-flash"


def get_client() -> OpenAI:
    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY is not set. Check your .env file.")
    return OpenAI(
        api_key=api_key,
        base_url=OPENROUTER_BASE_URL,
        default_headers={
            "HTTP-Referer": os.environ.get("OPENROUTER_SITE_URL", "http://localhost"),
            "X-Title": os.environ.get("OPENROUTER_SITE_NAME", "clippilot-demo"),
        },
    )
