"""Apply Llama 3.1 license compliance fixes to the three Osuda HuggingFace repos.

What this does, per repo:
  1. Replaces README.md (the model card) -- fixes `license: apache-2.0` to
     `license: llama3.1` and adds the required "Built with Llama" notice.
  2. Uploads LICENSE  -- the full Llama 3.1 Community License Agreement.
  3. Uploads Notice   -- the exact attribution string required by section 1.b.iii.

It does NOT rename any repo. Renaming changes URLs and can break pinned client
code, so it is a separate, deliberate step -- see LLAMA_LICENSE_ACTIONS.md.

Setup
-----
    pip install huggingface_hub
    hf auth login          # older versions: huggingface-cli login

Your token needs WRITE access. It is read from the local HF cache -- never
paste a token into a terminal command, where it lands in shell history.

Usage
-----
    python publish.py --dry-run     # show what would change, touch nothing
    python publish.py               # apply
"""

import argparse
import pathlib
import sys

HERE = pathlib.Path(__file__).parent

# repo id -> card file to upload as README.md
REPOS = {
    "David33706/Osuda_llama_unsloth_v1": "card_merged.md",
    "David33706/Osuda_llama_unsloth_v1_gguf": "card_gguf.md",
    "David33706/Osuda_llama_unsloth_v1_Lora_adapters": "card_adapters.md",
}

COMMIT_MSG = "Fix license: Llama 3.1 Community License, add Built with Llama attribution"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="show plan, change nothing")
    args = parser.parse_args()

    # Confirm all local files exist BEFORE touching any remote repo, so a
    # missing file cannot leave the three repos in inconsistent states.
    # Checked before the import so --dry-run works without huggingface_hub.
    required = ["LICENSE", "Notice", *REPOS.values()]
    missing = [f for f in required if not (HERE / f).exists()]
    if missing:
        sys.exit(f"Missing local files: {missing}")

    if args.dry_run:
        print("DRY RUN - nothing will be uploaded.\n")
        for repo, card in REPOS.items():
            print(f"{repo}")
            print(f"    README.md  <- {card}")
            print(f"    LICENSE    <- LICENSE  ({(HERE / 'LICENSE').stat().st_size} bytes)")
            print(f"    Notice     <- Notice")
        return

    try:
        from huggingface_hub import HfApi, whoami
    except ImportError:
        sys.exit(
            "huggingface_hub not installed. Run:\n"
            "    pip3 install huggingface_hub"
        )

    try:
        user = whoami()
        print(f"Authenticated as: {user['name']}\n")
    except Exception:
        # Deliberately NOT 'hf auth login': the `hf` script is installed into a
        # per-user bin directory that is often not on PATH (macOS system Python
        # does this by default), so that advice fails with "command not found".
        # This form goes through the library and needs no PATH entry.
        sys.exit(
            "Not logged in. Run this, and paste a token with WRITE access:\n"
            '    python3 -c "from huggingface_hub import login; login()"\n\n'
            "Create one at https://huggingface.co/settings/tokens\n"
            "(the default new token is read-only and will fail at upload)."
        )

    api = HfApi()
    failed = []

    for repo, card in REPOS.items():
        print(f"--- {repo}")
        try:
            for local, remote in [
                (card, "README.md"),
                ("LICENSE", "LICENSE"),
                ("Notice", "Notice"),
            ]:
                api.upload_file(
                    path_or_fileobj=str(HERE / local),
                    path_in_repo=remote,
                    repo_id=repo,
                    repo_type="model",
                    commit_message=COMMIT_MSG,
                )
                print(f"    uploaded {remote}")
        except Exception as exc:  # noqa: BLE001 - report and continue
            print(f"    FAILED: {exc!r}")
            failed.append(repo)

    print()
    if failed:
        print(f"FAILED for: {failed}")
        sys.exit(1)
    print("All three repos updated. Verify the license tag now reads llama3.1:")
    for repo in REPOS:
        print(f"  https://huggingface.co/{repo}")


if __name__ == "__main__":
    main()
