"""Durable saving of evaluation artifacts from a Colab runtime.

Problem this solves
-------------------
`test_sample.to_csv("osuda_evaluation_results.csv")` writes to the Colab
runtime's ephemeral disk. When the runtime disconnects, the file is gone with
it -- which is exactly what happened to the first evaluation run.

Paste this cell into the evaluation notebook and call `save_all(...)` instead
of a bare `to_csv`. It writes to Google Drive AND leaves a browser download,
verifies each write actually landed, and prints a checksum so you can tell a
real save from a silent no-op.

Two real bugs this avoids
-------------------------
1. `plt.savefig()` after `plt.show()` saves a BLANK image. `show()` flushes and
   clears the current figure, so a later `savefig` in a separate cell writes an
   empty canvas with no error. Always pass the Figure object explicitly, as
   `save_all` does below.
2. A write that silently fails (quota, unmounted Drive) leaves you believing you
   have results. Every write here is followed by an existence + size check.
"""

import hashlib
import os

import pandas as pd


def _verify(path, min_bytes=1):
    """Confirm a file exists and is non-empty; return (size, sha256[:12])."""
    if not os.path.exists(path):
        raise RuntimeError(f"WRITE FAILED - file does not exist: {path}")
    size = os.path.getsize(path)
    if size < min_bytes:
        raise RuntimeError(f"WRITE FAILED - file too small ({size} bytes): {path}")
    with open(path, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()[:12]
    print(f"  OK  {path}  ({size:,} bytes, sha256:{digest})")
    return size, digest


def _verify_csv(path, expected_rows):
    """Round-trip check: read the CSV back and confirm the row count matches.

    Stronger than any byte-size threshold -- a size check either false-alarms
    on small-but-valid data or misses a truncated write. Reading the file back
    proves it is parseable AND complete.
    """
    size, digest = _verify(path, min_bytes=1)
    actual_rows = len(pd.read_csv(path))
    if actual_rows != expected_rows:
        raise RuntimeError(
            f"WRITE FAILED - row count mismatch in {path}: "
            f"expected {expected_rows}, read back {actual_rows}"
        )
    print(f"      round-trip OK: {actual_rows} rows match")
    return size, digest


def save_all(df, summary_df, fig=None, run_name="osuda_eval", use_drive=True):
    """Save results CSV, summary text, and the metrics figure durably.

    Args:
        df:         per-example DataFrame (the `test_sample` frame).
        summary_df: the aggregate metrics DataFrame.
        fig:        matplotlib Figure OBJECT (not pyplot). Pass the value
                    returned by `fig, axes = plt.subplots(...)`. Passing the
                    object is what prevents the blank-image bug.
        run_name:   subfolder name under MyDrive.
        use_drive:  mount and write to Google Drive.

    Returns:
        dict of artifact path -> (size, checksum)
    """
    targets = []

    # Always write locally first, so results exist even if Drive fails.
    targets.append(".")

    if use_drive:
        try:
            from google.colab import drive

            drive.mount("/content/drive", force_remount=False)
            drive_dir = f"/content/drive/MyDrive/{run_name}"
            os.makedirs(drive_dir, exist_ok=True)
            targets.append(drive_dir)
        except ImportError:
            print("  !!  Not running in Colab - skipping Drive save.")
        except Exception as exc:  # noqa: BLE001 - surface any mount failure
            print(f"  !!  Drive mount FAILED ({exc!r}) - local copy only.")

    results = {}
    for directory in targets:
        print(f"\nWriting to {directory}")

        csv_path = os.path.join(directory, f"{run_name}_results.csv")
        df.to_csv(csv_path, index=False)
        results[csv_path] = _verify_csv(csv_path, expected_rows=len(df))

        txt_path = os.path.join(directory, f"{run_name}_summary.txt")
        with open(txt_path, "w") as fh:
            fh.write(summary_df.to_string(index=False))
        results[txt_path] = _verify(txt_path, min_bytes=10)

        if fig is not None:
            png_path = os.path.join(directory, f"{run_name}_metrics.png")
            # fig.savefig, NOT plt.savefig -- immune to a prior plt.show().
            fig.savefig(png_path, dpi=150, bbox_inches="tight")
            results[png_path] = _verify(png_path, min_bytes=5000)

    # Row count is the number you should eyeball against your test set size.
    print(f"\nRows written: {len(df)}   Columns: {list(df.columns)}")

    # Browser download, so the file survives even if Drive was unavailable.
    try:
        from google.colab import files

        files.download(os.path.join(".", f"{run_name}_results.csv"))
    except Exception:  # noqa: BLE001 - download is best-effort
        pass

    return results


# --- Usage in the notebook ---------------------------------------------------
#
#   fig, axes = plt.subplots(1, 2, figsize=(12, 5))
#   ...  build the plots ...
#   plt.tight_layout()
#   save_all(test_sample, summary, fig=fig)   # BEFORE plt.show()
#   plt.show()
