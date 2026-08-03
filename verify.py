"""Known-answer checks for the conversation-history fix.

Run:  python verify.py

Needs no .env, no Telegram token, and no running Ollama -- it sets dummy
config in-process and exercises only the pure history functions. Every check
prints EXPECTED vs ACTUAL so the result is readable without reading the
implementation. Exit code 0 = all passed, 1 = something failed.
"""

import os
import sys

# Set config BEFORE importing config/handler, so no .env file is required.
os.environ.setdefault("TOKEN", "0000000000:dummy-token-for-verification")
os.environ.setdefault("OLLAMA_API_URL", "http://localhost:11434/api/chat")
os.environ.setdefault("LLAMA_MODEL", "dummy-model")
os.environ["MAX_HISTORY_MESSAGES"] = "4"  # small, so bounding is easy to see

try:
    import config
    import handler
except ImportError as exc:
    print(f"FAILED to import: {exc}")
    print("\nInstall dependencies first:")
    print("    pip install -r requirements.txt")
    sys.exit(1)

failures = []


def check(label, expected, actual):
    ok = expected == actual
    print(f"{'PASS' if ok else 'FAIL'}  {label}")
    print(f"        expected: {expected}")
    print(f"        actual:   {actual}")
    if not ok:
        failures.append(label)


ALICE, BOB = 111, 222

print("=" * 68)
print("OSUDA HISTORY VERIFICATION")
print(f"MAX_HISTORY_MESSAGES = {config.MAX_HISTORY_MESSAGES}")
print("=" * 68)

# --- 1. Two chats do not share history --------------------------------------
# This is the bug that mattered: previously ONE global list served every user,
# so Bob's prompt contained Alice's messages.
print("\n[1] Per-chat isolation")
handler.reset_history(ALICE)
handler.reset_history(BOB)

handler.get_history(ALICE).append({"role": "user", "content": "ALICE_SECRET"})
handler.get_history(BOB).append({"role": "user", "content": "BOB_MESSAGE"})

bob_payload = str(handler.build_payload_messages(BOB))
check("Alice's text absent from Bob's payload", False, "ALICE_SECRET" in bob_payload)
check("Bob's own text present in Bob's payload", True, "BOB_MESSAGE" in bob_payload)

alice_payload = str(handler.build_payload_messages(ALICE))
check("Bob's text absent from Alice's payload", False, "BOB_MESSAGE" in alice_payload)

# --- 2. History is bounded ---------------------------------------------------
print("\n[2] Bounded growth")
handler.reset_history(ALICE)
for i in range(50):
    handler._histories[ALICE] = handler._trim(
        handler.get_history(ALICE) + [{"role": "user", "content": f"msg{i}"}]
    )

check(
    "stored messages after 50 appends",
    config.MAX_HISTORY_MESSAGES,
    len(handler.get_history(ALICE)),
)
check(
    "oldest kept message is the most recent window",
    "msg46",
    handler.get_history(ALICE)[0]["content"],
)
check(
    "newest message retained",
    "msg49",
    handler.get_history(ALICE)[-1]["content"],
)

# --- 3. System prompt handling ----------------------------------------------
print("\n[3] System prompt")
payload = handler.build_payload_messages(ALICE)
check("first message role is 'system'", "system", payload[0]["role"])
check(
    "exactly one system message",
    1,
    sum(1 for m in payload if m["role"] == "system"),
)
check(
    "payload length = 1 system + bounded history",
    config.MAX_HISTORY_MESSAGES + 1,
    len(payload),
)

# --- 4. Reset actually clears ------------------------------------------------
print("\n[4] /reset clears one chat only")
# Self-contained setup: reset BOTH chats first, so the expected counts do not
# depend on what earlier sections happened to leave behind.
handler.reset_history(ALICE)
handler.reset_history(BOB)
handler.get_history(ALICE).append({"role": "user", "content": "alice msg"})
handler.get_history(BOB).append({"role": "user", "content": "bob msg 1"})
handler.get_history(BOB).append({"role": "user", "content": "bob msg 2"})

handler.reset_history(ALICE)

check("Alice history empty after her reset", 0, len(handler.get_history(ALICE)))
check("Bob still has both his messages", 2, len(handler.get_history(BOB)))
check(
    "Bob's content intact after Alice's reset",
    ["bob msg 1", "bob msg 2"],
    [m["content"] for m in handler.get_history(BOB)],
)

# --- 5. No hardcoded proxy ---------------------------------------------------
print("\n[5] Proxy comes from environment, not source")
import pathlib
import re

IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
sources = ["run.py", "handler.py", "config.py", "verify.py"]
hits = sorted(
    {
        f"{s}:{m}"
        for s in sources
        if pathlib.Path(s).exists()
        for m in IPV4.findall(pathlib.Path(s).read_text())
    }
)
check("source files containing a bare IPv4 literal", [], hits)
check("test.py (hardcoded proxy) removed", False, pathlib.Path("test.py").exists())

# --- Summary -----------------------------------------------------------------
print("\n" + "=" * 68)
if failures:
    print(f"{len(failures)} CHECK(S) FAILED: {failures}")
    sys.exit(1)
print("ALL CHECKS PASSED")
print("=" * 68)
