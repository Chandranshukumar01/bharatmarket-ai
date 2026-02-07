"""Append a change entry to HISTORY.md (internal).

Usage:
    python scripts/log_change.py \
        --summary "Short change summary" \
        --files "backend/api/main.py, frontend/streamlit_app/app.py" \
        --commit 123abc \
        --notes "Why/intent"

- Timestamp is auto-generated in UTC+05:30 (Asia/Kolkata).
- HISTORY.md is updated in-place; keep it append-only.
- Use a short, meaningful summary and file list to save tokens.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Optional

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    ZoneInfo = None  # type: ignore

ROOT = Path(__file__).resolve().parent.parent
HISTORY_PATH = ROOT / "HISTORY.md"


def append_history_row(summary: str, files: str, commit: Optional[str], notes: Optional[str]) -> None:
    if not HISTORY_PATH.exists():
        raise FileNotFoundError(f"HISTORY.md not found at {HISTORY_PATH}")

    tz = ZoneInfo("Asia/Kolkata") if ZoneInfo else None
    ts = datetime.now(tz).strftime("%Y-%m-%d %H:%M") if tz else datetime.now().strftime("%Y-%m-%d %H:%M")

    row = f"| {ts} | {summary} | {files} | {commit or '—'} | {notes or ''} |\n"

    content = HISTORY_PATH.read_text(encoding="utf-8")
    marker = "## Template"
    if marker not in content:
        # Fallback: append at end if marker missing
        HISTORY_PATH.write_text(content.rstrip() + "\n" + row, encoding="utf-8")
        return

    before, marker_text = content.split(marker, 1)
    if not before.endswith("\n"):
        before += "\n"

    updated = before.rstrip() + "\n" + row + "\n" + marker + marker_text
    HISTORY_PATH.write_text(updated, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Append an entry to HISTORY.md")
    parser.add_argument("--summary", required=True, help="Short change summary")
    parser.add_argument("--files", required=True, help="Key files/areas touched")
    parser.add_argument("--commit", required=False, help="Commit hash (or leave blank)")
    parser.add_argument("--notes", required=False, help="Why/intent")
    args = parser.parse_args()

    append_history_row(args.summary.strip(), args.files.strip(), args.commit, args.notes)
    print(f"Appended entry to {HISTORY_PATH}")


if __name__ == "__main__":
    main()
