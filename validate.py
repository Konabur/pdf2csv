"""Quick sanity check for an extracted CSV (generic, not tied to any schema).

Usage:  python validate.py path/to.csv
Reports the number of rows/columns, the spread of row lengths, and the share of
empty cells per column — helps spot a misaligned grid or lost data.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python validate.py path/to.csv")
        return 1
    path = Path(sys.argv[1])
    if not path.exists():
        print(f"No such file: {path}")
        return 1

    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    if not rows:
        print("Empty file")
        return 1

    widths = Counter(len(r) for r in rows)
    ncols = max(widths)
    print(f"Rows: {len(rows)}")
    print(f"Columns: {ncols}")

    print("\n=== Row lengths (cells -> how many rows) ===")
    most_common = widths.most_common(1)[0][0]
    for w, n in sorted(widths.items()):
        flag = "  <-- differs from majority" if w != most_common else ""
        print(f"  {w:3} cells: {n}{flag}")

    print("\n=== Share of empty cells per column ===")
    for c in range(ncols):
        empty = sum(1 for r in rows if c >= len(r) or not r[c].strip())
        print(f"  column {c}: {empty}/{len(rows)} empty ({100*empty/len(rows):.1f}%)")

    print("\n=== First 3 rows ===")
    for r in rows[:3]:
        print("  " + " | ".join(cell[:30] for cell in r))

    return 0


if __name__ == "__main__":
    sys.exit(main())
