# pdf2csv

*[Русская версия](README.ru.md)*

Extract tables from PDF into CSV. The tool knows nothing about the table in
advance — neither the number of columns nor their meaning. For each page it
recovers the grid from the page's vector graphics (thin strokes — lines and
rectangle sides), discards fills/background, and returns the cells as-is. Works
on ruled tables spanning any number of pages.

## Install

Python ≥ 3.11. Dependencies: `pdfplumber`, `tqdm`.

```bash
pip install pdfplumber tqdm
```

(if you use `uv`, `uv sync` works too).

## Usage

Sequential (simple):

```bash
python main.py PDF [-o OUT.csv] [--limit N] [--tol PX] [--hairline PX]
```

Parallel (fast, scales with CPU cores):

```bash
python parallel_extract.py PDF [-o OUT.csv] [-j N] [--chunk N] [--limit N] [--tol PX] [--hairline PX]
```

If `-o` is omitted, the CSV is written next to the PDF (same folder, `.csv`).

| Flag | Meaning |
|------|---------|
| `-o, --out` | output CSV path |
| `--limit N` | process only the first N pages (debugging) |
| `-j, --jobs N` | number of processes (default = CPU cores) |
| `--chunk N` | pages per chunk, affects load balancing (default 20) |
| `--tol PX` | tolerance for merging nearby grid edges, in points (default 2) |
| `--hairline PX` | max grid-stroke thickness in points; thicker primitives count as background (default 2.5) |

Example:

```bash
python parallel_extract.py pdf/perechen-vak-29.04.2026.pdf
# -> pdf/perechen-vak-29.04.2026.csv  (~1300 pages in ~1 minute on 8 cores)
```

## Validating the result

```bash
python validate.py path/to.csv
```

Reports the number of rows and columns, the spread of row lengths (a sign of a
misaligned grid), and the share of empty cells per column.

## How it works

- A column/row boundary is a **stroke**: a primitive thin on one axis
  (`--hairline` ≤ 2.5 pt) and elongated on the other. Rectangles thick on both
  axes (header fill, cell backgrounds) are ignored, so they neither create
  phantom columns nor merge rows.
- The detected boundaries are fed to `pdfplumber` as an explicit grid; cell text
  is normalized (line breaks joined; a word hyphenated across a line break is
  rejoined without a space).
- Vertically merged cells in the source are returned as-is: in continuation rows
  the corresponding columns are empty. This faithfully mirrors the PDF;
  "filling values down" is the job of a separate, document-specific
  post-processing step.

## Files

| File | Purpose |
|------|---------|
| `main.py` | extraction logic + sequential runner |
| `parallel_extract.py` | parallel runner on top of `main.py` (same logic) |
| `validate.py` | check any produced CSV |
