"""Single source of truth for runtime configuration.

Every value the bot needs comes from here. Nothing else in the codebase calls
os.getenv() directly, so there is exactly one place to look when something is
misconfigured.

Design rule: fail loudly at import time. A missing TOKEN must crash on startup
with a message naming the variable -- never silently become None and surface
later as an unrelated aiohttp error.
"""

# Postpones annotation evaluation so `str | None` parses on Python 3.9,
# which is what macOS ships. Without this the module fails at import on 3.9.
from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or malformed."""


def _required(name: str) -> str:
    value = os.getenv(name)
    if value is None or not value.strip():
        raise ConfigError(
            f"Required environment variable {name!r} is not set.\n"
            f"Copy .env.example to .env and fill it in, then re-run.\n"
            f"See README.md -> Quickstart."
        )
    return value.strip()


def _optional(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return value.strip()


# --- Required ---------------------------------------------------------------

# Telegram bot token from @BotFather.
TOKEN = _required("TOKEN")

# Ollama chat endpoint, e.g. http://localhost:11434/api/chat
OLLAMA_API_URL = _required("OLLAMA_API_URL")

# Model tag as registered in Ollama, e.g. osuda-llama:latest
LLAMA_MODEL = _required("LLAMA_MODEL")


# --- Optional ---------------------------------------------------------------

# Outbound HTTP proxy for the Telegram API, e.g. http://host:port/
# Only needed where api.telegram.org is blocked. Left unset, the bot connects
# directly. This MUST come from the environment: never hardcode a proxy
# address in source, it is deployment-specific and leaks infrastructure.
TELEGRAM_PROXY = _optional("TELEGRAM_PROXY")

# System prompt that defines the assistant's persona.
SYSTEM_PROMPT = _optional(
    "SYSTEM_PROMPT",
    "You are Osuda AI - psychology assistant, which only answers questions "
    "related to psychology.",
)

# How many past messages to keep per chat, EXCLUDING the system prompt.
# Bounded so a long-running chat cannot grow until it overflows the context
# window. 20 = roughly 10 user/assistant exchanges.
MAX_HISTORY_MESSAGES = int(_optional("MAX_HISTORY_MESSAGES", "20"))

# Seconds to wait on the Ollama call before giving up.
REQUEST_TIMEOUT_SECONDS = int(_optional("REQUEST_TIMEOUT_SECONDS", "120"))


def describe() -> str:
    """Human-readable config summary with the token redacted.

    Printed at startup so a misconfigured run is obvious in the logs rather
    than something you discover from wrong behaviour later.
    """
    proxy = TELEGRAM_PROXY or "(none - direct connection)"
    return (
        "Osuda config:\n"
        f"  TOKEN                 = ...{TOKEN[-4:]} (redacted)\n"
        f"  OLLAMA_API_URL        = {OLLAMA_API_URL}\n"
        f"  LLAMA_MODEL           = {LLAMA_MODEL}\n"
        f"  TELEGRAM_PROXY        = {proxy}\n"
        f"  MAX_HISTORY_MESSAGES  = {MAX_HISTORY_MESSAGES}\n"
        f"  REQUEST_TIMEOUT_SECONDS = {REQUEST_TIMEOUT_SECONDS}"
    )
