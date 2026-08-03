"""Telegram message handlers and the Ollama chat bridge.

History model
-------------
Conversation history is kept PER CHAT, keyed by Telegram chat id, and bounded.

The previous version used a single module-level list shared by every user of
the bot. That had two failure modes:

  1. Cross-user leakage. User B's model context contained User A's messages,
     so the assistant could quote one stranger's disclosures to another. In a
     mental-health bot this is the worst possible bug.
  2. Unbounded growth. The list only ever appended, so a long-running process
     grew its prompt until it overflowed the context window and started
     degrading or erroring -- with no signal about why.

Both are fixed below: `_histories` maps chat_id -> that chat's messages, and
`_trim` caps the stored turns at config.MAX_HISTORY_MESSAGES.
"""

from __future__ import annotations

import asyncio

import aiohttp
from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

import config

router = Router()

# chat_id -> list of {"role": ..., "content": ...}
# The system prompt is NOT stored here; it is prepended at request time so a
# change to SYSTEM_PROMPT applies to existing chats too.
_histories = {}  # type: dict[int, list[dict[str, str]]]


def _trim(messages: list[dict[str, str]]) -> list[dict[str, str]]:
    """Keep only the most recent MAX_HISTORY_MESSAGES entries."""
    if len(messages) <= config.MAX_HISTORY_MESSAGES:
        return messages
    return messages[-config.MAX_HISTORY_MESSAGES:]


def get_history(chat_id: int) -> list[dict[str, str]]:
    """Return the stored history for one chat, creating it on first use."""
    return _histories.setdefault(chat_id, [])


def reset_history(chat_id: int) -> None:
    """Forget everything stored for one chat."""
    _histories.pop(chat_id, None)


def build_payload_messages(chat_id: int) -> list[dict[str, str]]:
    """System prompt + that chat's bounded history, in Ollama wire format."""
    return [
        {"role": "system", "content": config.SYSTEM_PROMPT},
        *get_history(chat_id),
    ]


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    reset_history(message.chat.id)
    await message.answer(
        "Hello. I am Osuda AI, a psychology assistant.\n"
        "Send me a message to begin, or /reset to clear our conversation."
    )


@router.message(Command("reset"))
async def cmd_reset(message: Message) -> None:
    reset_history(message.chat.id)
    await message.answer("Conversation cleared.")


@router.message()
async def handle_message(message: Message) -> None:
    if not message.text:
        await message.answer("I can only read text messages for now.")
        return

    reply = await send_to_llama(message.chat.id, message.text)
    await message.answer(reply)


async def send_to_llama(chat_id: int, user_prompt: str) -> str:
    """Send one turn to Ollama and return the assistant's reply.

    The user turn is recorded before the call; the assistant turn is recorded
    only if the call succeeded. A failed request therefore does not leave a
    dangling user message that would desynchronise the next turn.
    """
    history = get_history(chat_id)
    history.append({"role": "user", "content": user_prompt})
    _histories[chat_id] = _trim(history)

    payload = {
        "model": config.LLAMA_MODEL,
        "messages": build_payload_messages(chat_id),
        "stream": False,
    }

    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT_SECONDS)

    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(config.OLLAMA_API_URL, json=payload) as response:
                if response.status != 200:
                    body = await response.text()
                    print(f"[osuda] Ollama HTTP {response.status}: {body[:300]}")
                    return "Error communicating with the LLaMA model."

                data = await response.json()
    # asyncio.TimeoutError must be caught explicitly and FIRST: on Python
    # 3.9/3.10 it is a distinct class from the builtin TimeoutError (they were
    # only merged in 3.11), and it is not an aiohttp.ClientError, so catching
    # either of those alone would silently miss real timeouts.
    except asyncio.TimeoutError:
        print(f"[osuda] Ollama timed out after {config.REQUEST_TIMEOUT_SECONDS}s")
        return "The model took too long to respond. Please try again."
    except aiohttp.ClientError as exc:
        print(f"[osuda] Ollama request failed: {exc!r}")
        return "I could not reach the model right now. Please try again."

    if "message" not in data:
        print(f"[osuda] Unexpected Ollama response shape: {str(data)[:300]}")
        return "Unexpected response from the model."

    assistant_reply = data["message"]["content"]
    history = get_history(chat_id)
    history.append({"role": "assistant", "content": assistant_reply})
    _histories[chat_id] = _trim(history)

    return assistant_reply
