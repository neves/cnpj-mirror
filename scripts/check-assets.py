#!/usr/bin/env python3
"""
Compare the assets of a GitHub release with the files expected for the month.

ASSETS is a JSON list of {"name": ..., "size": ...} (gh release view --json assets --jq .assets).

  check-assets.py status  ASSETS --name NAME --size SIZE
      Prints one word for a single file:
        ok        present with the expected size and a checksum recorded
        nosum     present with the expected size, no checksum recorded yet
        mismatch  present, but the size differs from what the source has now
        missing   not in the release

  check-assets.py summary ASSETS MATRIX
      MATRIX is {"include": [{"name": ..., "size": ...}, ...]}.
      Prints JSON: {"missing": [...], "mismatch": [...], "has_checksums": bool}

A file larger than the release limit is stored as NAME.part-aa, NAME.part-ab, ...
and counts as present when the sizes of its parts add up to the expected size.
A checksum is "recorded" when NAME.sha256 (per-file sidecar) or the combined
checksums.sha256 exists.
"""
import argparse
import json
import re
import sys

COMBINED = "checksums.sha256"


def stored_size(assets, name):
    """Size stored in the release for a file (whole or in parts), or None."""
    by_name = {a["name"]: a["size"] for a in assets}
    if name in by_name:
        return by_name[name]
    part = re.compile(re.escape(name) + r"\.part-[a-z]{2}$")
    parts = [a["size"] for a in assets if part.match(a["name"])]
    return sum(parts) if parts else None


def has_checksum(assets, name):
    names = {a["name"] for a in assets}
    return f"{name}.sha256" in names or COMBINED in names


def status(assets, name, size):
    found = stored_size(assets, name)
    if found is None:
        return "missing"
    if found != size:
        return "mismatch"
    return "ok" if has_checksum(assets, name) else "nosum"


def summary(assets, matrix):
    missing, mismatch = [], []
    for item in matrix["include"]:
        st = status(assets, item["name"], item["size"])
        if st == "missing":
            missing.append(item["name"])
        elif st == "mismatch":
            mismatch.append(item["name"])
    return {
        "missing": missing,
        "mismatch": mismatch,
        "has_checksums": COMBINED in {a["name"] for a in assets},
    }


def main(argv):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("status")
    st.add_argument("assets")
    st.add_argument("--name", required=True)
    st.add_argument("--size", required=True, type=int)
    sm = sub.add_parser("summary")
    sm.add_argument("assets")
    sm.add_argument("matrix")
    args = ap.parse_args(argv)

    with open(args.assets) as f:
        assets = json.load(f)

    if args.cmd == "status":
        print(status(assets, args.name, args.size))
    else:
        with open(args.matrix) as f:
            matrix = json.load(f)
        print(json.dumps(summary(assets, matrix)))


if __name__ == "__main__":
    main(sys.argv[1:])
