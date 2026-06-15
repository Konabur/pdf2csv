"""Parallel table extraction — a wrapper around main.py.

The core logic (grid detection, cell parsing) lives in main.py and is not
duplicated here. This module only adds parallelism: PDF pages are independent,
so they are split into chunks and processed by a pool of worker processes
(CPU-bound because of pdfminer). Row order is preserved.

Usage:
    python parallel_extract.py PDF [-o OUT.csv] [-j N] [--limit N]
                               [--tol PX] [--hairline PX] [--chunk N]
"""

from __future__ import annotations

import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pdfplumber
from tqdm import tqdm

from main import DEFAULT_HAIRLINE, DEFAULT_TOL, page_tables, write_csv


def _worker(task: tuple[str, int, int, float, float]) -> tuple[int, list[list[str]]]:
    """Process the page range [start:end) in a separate process."""
    pdf_path, start, end, tol, hairline = task
    rows: list[list[str]] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages[start:end]:
            for table in page_tables(page, tol, hairline):
                rows.extend(table)
    return start, rows


def extract_parallel(pdf_path: str, tol: float, hairline: float, jobs: int,
                     chunk: int, limit: int | None) -> list[list[str]]:
    with pdfplumber.open(pdf_path) as pdf:
        n = len(pdf.pages)
    if limit:
        n = min(n, limit)

    tasks = [(pdf_path, s, min(s + chunk, n), tol, hairline) for s in range(0, n, chunk)]
    results: dict[int, list[list[str]]] = {}
    with ProcessPoolExecutor(max_workers=jobs) as ex:
        for start, rows in tqdm(ex.map(_worker, tasks), total=len(tasks),
                                desc=f"Chunks x{jobs}", unit="chunk"):
            results[start] = rows

    rows = [r for start in sorted(results) for r in results[start]]
    width = max((len(r) for r in rows), default=0)
    return [r + [""] * (width - len(r)) for r in rows]


def main() -> None:
    ap = argparse.ArgumentParser(description="Extract tables from a PDF into CSV, in parallel")
    ap.add_argument("pdf", help="path to the PDF")
    ap.add_argument("-o", "--out", default=None,
                    help="output CSV (defaults to next to the PDF, .csv)")
    ap.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 4,
                    help="number of processes (default = CPU cores)")
    ap.add_argument("--chunk", type=int, default=20,
                    help="pages per chunk (default 20)")
    ap.add_argument("--limit", type=int, default=None,
                    help="process only the first N pages")
    ap.add_argument("--tol", type=float, default=DEFAULT_TOL,
                    help=f"edge-merge tolerance in points (default {DEFAULT_TOL})")
    ap.add_argument("--hairline", type=float, default=DEFAULT_HAIRLINE,
                    help=f"max grid-stroke thickness in points (default {DEFAULT_HAIRLINE})")
    args = ap.parse_args()

    out = Path(args.out) if args.out else Path(args.pdf).with_suffix(".csv")
    rows = extract_parallel(args.pdf, args.tol, args.hairline,
                            args.jobs, args.chunk, args.limit)
    write_csv(rows, out)

    cols = len(rows[0]) if rows else 0
    print(f"Rows: {len(rows)}  Columns: {cols}")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
