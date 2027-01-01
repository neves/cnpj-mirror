#!/usr/bin/env python3
"""
Profile the CSV inside one of the CNPJ zip files.

  profile-csv.py FILE.zip [--rows N]

Reads the first N rows (default 500000) and prints, for each column:
  - how many rows are empty
  - the shortest and longest value
  - the most common "shapes" (digits become 9, letters A), which reveal the
    format of codes, dates, CPF/CNPJ and decimals
  - the value distribution when the column has few distinct values

Input format: ';' separator, '"' quoting, ISO-8859-1, no header.
"""
import argparse
import collections
import csv
import io
import re
import sys
import zipfile

MAX_DISTINCT_TRACKED = 5000
SHOW_VALUES_IF_AT_MOST = 25


def shape(value):
    return re.sub(r"[A-Za-zÀ-ÿ]", "A", re.sub(r"\d", "9", value))


def profile(rows):
    """rows: iterable of lists. Returns (row_count, column_count_histogram, columns)."""
    col_counts = collections.Counter()
    cols = []
    n = 0
    for row in rows:
        n += 1
        col_counts[len(row)] += 1
        while len(cols) < len(row):
            cols.append(
                {
                    "empty": 0,
                    "min": None,
                    "max": 0,
                    "shapes": collections.Counter(),
                    "values": collections.Counter(),
                    "overflow": False,
                }
            )
        for i, v in enumerate(row):
            c = cols[i]
            if v == "":
                c["empty"] += 1
            c["min"] = len(v) if c["min"] is None else min(c["min"], len(v))
            c["max"] = max(c["max"], len(v))
            c["shapes"][shape(v)] += 1
            if v in c["values"] or len(c["values"]) < MAX_DISTINCT_TRACKED:
                c["values"][v] += 1
            else:
                c["overflow"] = True
    return n, col_counts, cols


def read_rows(path, limit):
    with zipfile.ZipFile(path) as z:
        name = z.namelist()[0]
        with z.open(name) as f:
            text = io.TextIOWrapper(f, encoding="latin1", newline="")
            for i, row in enumerate(csv.reader(text, delimiter=";", quotechar='"')):
                if i >= limit:
                    break
                yield row


def report(path, limit):
    with zipfile.ZipFile(path) as z:
        inner = z.namelist()[0]
    n, col_counts, cols = profile(read_rows(path, limit))
    out = [f"## {path}  (arquivo interno: {inner})", ""]
    out.append(f"linhas lidas: {n}; colunas por linha: {dict(col_counts)}")
    for i, c in enumerate(cols, start=1):
        out.append("")
        out.append(
            f"coluna {i}: vazios={c['empty']}  tamanho={c['min']}..{c['max']}"
        )
        out.append("  formatos: " + ", ".join(f"{s!r}={k}" for s, k in c["shapes"].most_common(5)))
        distinct = len(c["values"])
        if not c["overflow"] and distinct <= SHOW_VALUES_IF_AT_MOST:
            out.append("  valores: " + ", ".join(f"{v!r}={k}" for v, k in c["values"].most_common()))
        else:
            tail = "+" if c["overflow"] else ""
            out.append(f"  valores distintos: {distinct}{tail}; exemplos: " + ", ".join(repr(v) for v, _ in c["values"].most_common(3)))
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("zipfile")
    ap.add_argument("--rows", type=int, default=500000)
    args = ap.parse_args()
    print(report(args.zipfile, args.rows))
