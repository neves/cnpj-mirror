#!/usr/bin/env python3
"""
Build the combined checksums.sha256 for a release.

  merge-checksums.py MATRIX SIDECAR_DIR [--existing FILE]

For every file in MATRIX, the lines come from SIDECAR_DIR/<name>.sha256 when
that sidecar exists (the file was processed in this run), otherwise from the
existing checksums.sha256 (the file was verified in an earlier run).
It fails, printing the names, if any file has neither: publishing a checksum
list with gaps would be worse than not publishing.

Lines are "<hash>  <name>"; a split file has one line for the whole file and
one for each NAME.part-xx. Output is sorted by file name.
"""
import argparse
import json
import os
import re
import sys

PART = re.compile(r"\.part-[a-z]{2}$")


def base_name(name):
    return PART.sub("", name)


def read_lines(text):
    return [ln for ln in text.splitlines() if ln.strip()]


def line_name(line):
    return line.split(None, 1)[1].strip().lstrip("*")


def merge(matrix, sidecars, existing_lines):
    """sidecars: {file name: [lines]}. Returns (lines, missing names)."""
    existing = {}
    for ln in existing_lines:
        existing.setdefault(base_name(line_name(ln)), []).append(ln)

    out, missing = [], []
    for item in matrix["include"]:
        name = item["name"]
        lines = sidecars.get(name) or existing.get(name)
        if not lines:
            missing.append(name)
        else:
            out.extend(lines)
    out.sort(key=line_name)
    return out, missing


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("matrix")
    ap.add_argument("sidecar_dir")
    ap.add_argument("--existing")
    args = ap.parse_args(argv)

    with open(args.matrix) as f:
        matrix = json.load(f)

    sidecars = {}
    for item in matrix["include"]:
        path = os.path.join(args.sidecar_dir, item["name"] + ".sha256")
        if os.path.isfile(path):
            with open(path) as f:
                sidecars[item["name"]] = read_lines(f.read())

    existing_lines = []
    if args.existing and os.path.isfile(args.existing):
        with open(args.existing) as f:
            existing_lines = read_lines(f.read())

    lines, missing = merge(matrix, sidecars, existing_lines)
    if missing:
        print("No checksum for: " + ", ".join(missing), file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
