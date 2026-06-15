"""pdf2csv — extract tables from a PDF into CSV.

The tool knows nothing about the table in advance — neither the number of
columns nor their meaning. For each page it reconstructs the table grid from the
PDF's vector graphics (`lines` segments and `rects` — tables are often drawn
with rectangles rather than lines), clusters the detected edges into column and
row coordinates, and returns the cells as-is.

Rows from all pages are collected into a single CSV (the common case is one long
table spanning page after page). Cell text is normalized: line breaks are
joined, and a word hyphenated across a line break ("physi-\\ncal") is rejoined
without a space.

Usage:
    python main.py PDF [-o OUT.csv] [--limit N] [--tol PX] [--hairline PX]
"""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

import pdfplumber
from tqdm import tqdm

# max primitive thickness (points) at which it counts as a grid stroke rather
# than a filled background/shading; row/column separation is purely geometric
DEFAULT_HAIRLINE = 2.5
# tolerance for merging near-coincident edges into one boundary (double borders)
DEFAULT_TOL = 2.0


def cluster(values: list[float], tol: float) -> list[float]:
    """Merge coordinates no farther apart than tol into one boundary (mean)."""
    values = sorted(values)
    groups: list[list[float]] = []
    for v in values:
        if groups and v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [sum(g) / len(g) for g in groups]


def rulings(page, tol: float, hairline: float) -> tuple[list[float], list[float]]:
    """Column (x) and row (y) boundaries derived from grid strokes.

    A stroke is a primitive thin on one axis (<= hairline) and elongated on the
    other. Rectangles thick on both axes (header fill, cell backgrounds) are
    dropped, so their sides do not produce phantom columns/rows.
    """
    xs: list[float] = []
    ys: list[float] = []
    for o in list(page.lines) + list(page.rects):
        w = abs(o["x1"] - o["x0"])
        h = abs(o["bottom"] - o["top"])
        if w <= hairline and h > w:        # vertical stroke -> column boundary
            xs.append((o["x0"] + o["x1"]) / 2)
        elif h <= hairline and w > h:      # horizontal stroke -> row boundary
            ys.append((o["top"] + o["bottom"]) / 2)
    return cluster(xs, tol), cluster(ys, tol)


def clean(cell) -> str:
    """Join line breaks in a cell; rejoin a hyphenated word without a space."""
    if not cell:
        return ""
    cell = re.sub(r"(?<=[^\W\d_])-\n(?=[^\W\d_])", "-", cell)
    return re.sub(r"\s+", " ", cell.replace("\n", " ")).strip()


def page_tables(page, tol: float, hairline: float) -> list[list[list[str]]]:
    """Tables on a page as lists of cell rows.

    Grid boundaries are derived geometrically (`rulings`) and passed to the
    detector as explicit lines, so background/fills create no phantom columns
    or rows.
    """
    xs, ys = rulings(page, tol, hairline)
    if len(xs) < 2 or len(ys) < 2:
        return []  # no grid -> no tables found on this page
    settings = {
        "vertical_strategy": "explicit",
        "horizontal_strategy": "explicit",
        "explicit_vertical_lines": xs,
        "explicit_horizontal_lines": ys,
    }
    out = []
    for tbl in page.find_tables(settings):
        rows = [[clean(c) for c in row] for row in tbl.extract()]
        if any(any(c for c in row) for row in rows):
            out.append(rows)
    return out


def extract(pdf_path: str, tol: float, hairline: float,
            limit: int | None) -> list[list[str]]:
    """All rows of all tables from all pages, padded to a uniform column count."""
    rows: list[list[str]] = []
    with pdfplumber.open(pdf_path) as pdf:
        pages = pdf.pages[:limit] if limit else pdf.pages
        for page in tqdm(pages, desc="Pages", unit="pg"):
            for table in page_tables(page, tol, hairline):
                rows.extend(table)
    width = max((len(r) for r in rows), default=0)
    return [r + [""] * (width - len(r)) for r in rows]


def write_csv(rows: list[list[str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description="Extract tables from a PDF into CSV")
    ap.add_argument("pdf", help="path to the PDF")
    ap.add_argument("-o", "--out", default=None,
                    help="output CSV (defaults to next to the PDF, .csv)")
    ap.add_argument("--limit", type=int, default=None,
                    help="process only the first N pages")
    ap.add_argument("--tol", type=float, default=DEFAULT_TOL,
                    help=f"edge-merge tolerance in points (default {DEFAULT_TOL})")
    ap.add_argument("--hairline", type=float, default=DEFAULT_HAIRLINE,
                    help=f"max grid-stroke thickness in points (default {DEFAULT_HAIRLINE})")
    args = ap.parse_args()

    out = Path(args.out) if args.out else Path(args.pdf).with_suffix(".csv")
    rows = extract(args.pdf, args.tol, args.hairline, args.limit)
    write_csv(rows, out)

    cols = len(rows[0]) if rows else 0
    print(f"Rows: {len(rows)}  Columns: {cols}")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
