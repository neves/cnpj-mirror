#!/usr/bin/env python3
"""
Choose the month to mirror and describe it.

  detect-month.py [--month YYYY-MM] [--min-age-hours N] [--github-output FILE]

Without --month, the newest month of the Receita Federal WebDAV is chosen if
  - its folder has not been modified for N hours (the folder changes while the
    Receita is still uploading), and
  - it has at least as many .zip files as the month before it (a month with
    fewer files is considered incomplete).
With --month, that month is used as given (after validating YYYY-MM).

It also finds the Casa dos Dados folder for the month, measures the download
speed of both sources (first 10 MiB of a large file) and lists the files with
their exact sizes. Output is JSON on stdout; with --github-output the values
are also appended to that file in the GITHUB_OUTPUT format.

Network errors and malformed responses are retried; what the server actually
sent is printed when it cannot be parsed.
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

RF_BASE = "https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9"
CD_BASE = "https://dados-abertos-rf-cnpj.casadosdados.com.br/arquivos"
NS = {"d": "DAV:"}
MONTH_RE = re.compile(r"^20[0-9]{2}-(0[1-9]|1[0-2])$")
SPEED_FILE = "Empresas1.zip"
SPEED_BYTES = 10 * 1024 * 1024
# Casa dos Dados answers 403 to urllib's default User-Agent.
USER_AGENT = "cnpj-mirror/1.0 (+https://github.com/neves/cnpj-mirror)"


class DetectError(Exception):
    pass


# ── network ──────────────────────────────────────────────────────────────────
def http(url, method="GET", headers=None, timeout=30, retries=3, read=True):
    """Return (status, body bytes). Retries network errors and 5xx."""
    last = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT, **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, (r.read() if read else b"")
        except urllib.error.HTTPError as e:
            if e.code < 500:
                raise DetectError(f"{method} {url} -> HTTP {e.code}") from e
            last = e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
        time.sleep(min(5 * attempt, 15))
    raise DetectError(f"{method} {url} failed after {retries} attempts: {last}")


def propfind(url, retries=3):
    """PROPFIND Depth:1 parsed into entries; retries when the body is not valid XML."""
    last = ""
    for attempt in range(1, retries + 1):
        _, body = http(url, "PROPFIND", {"Depth": "1"}, retries=retries)
        try:
            return parse_propfind(body)
        except ET.ParseError as e:
            last = f"{e}; started with: {body[:200]!r}"
            print(f"::warning::Unparseable PROPFIND answer from {url} (attempt {attempt}): {last}", file=sys.stderr)
            time.sleep(min(5 * attempt, 15))
    raise DetectError(f"PROPFIND {url} did not return valid XML after {retries} attempts: {last}")


# ── parsing (pure, unit tested) ──────────────────────────────────────────────
def parse_propfind(body):
    """Entries of a PROPFIND multistatus: [{name, is_dir, size, modified}]."""
    root = ET.fromstring(body)
    entries = []
    for r in root.findall("d:response", NS):
        href = r.find("d:href", NS).text
        name = href.rstrip("/").split("/")[-1]
        is_dir = href.endswith("/")
        size = r.find(".//d:getcontentlength", NS)
        modified = r.find(".//d:getlastmodified", NS)
        entries.append(
            {
                "name": name,
                "is_dir": is_dir,
                "size": int(size.text) if size is not None else None,
                "modified": parsedate_to_datetime(modified.text) if modified is not None else None,
            }
        )
    return entries


def zip_files(entries):
    return sorted(
        ({"name": e["name"], "size": e["size"]} for e in entries if e["name"].endswith(".zip") and e["size"] is not None),
        key=lambda f: f["name"],
    )


def mature_months(entries, min_age_hours, now):
    cutoff = now - timedelta(hours=min_age_hours)
    months = []
    for e in entries:
        if e["is_dir"] and re.match(r"^\d{4}-\d{2}$", e["name"]):
            if min_age_hours and e["modified"] is not None and e["modified"] > cutoff:
                continue
            months.append(e["name"])
    return sorted(months, reverse=True)


def all_months(entries):
    return sorted((e["name"] for e in entries if e["is_dir"] and re.match(r"^\d{4}-\d{2}$", e["name"])), reverse=True)


def find_cd_dir(index_html, month):
    dirs = sorted(re.findall(r'href="(\d{4}-\d{2}-\d{2})/"', index_html), reverse=True)
    for d in dirs:
        if d.startswith(month + "-"):
            return d
    return ""


def choose_month(root_entries, list_month_files, min_age_hours, now):
    """
    Pick the newest mature month whose file count is not below the previous month's.
    list_month_files(month) -> list of zip files. Returns (month, files, warnings).
    """
    warnings = []
    months = all_months(root_entries)
    for month in mature_months(root_entries, min_age_hours, now):
        files = list_month_files(month)
        older = [m for m in months if m < month]
        prev_count = len(list_month_files(older[0])) if older else 0
        if len(files) < max(prev_count, 1):
            reference = f"but {older[0]} has {prev_count}" if older else "and there is no older month"
            warnings.append(f"{month} has {len(files)} files {reference}; skipped as incomplete")
            continue
        if prev_count and len(files) != prev_count:
            warnings.append(f"{month} has {len(files)} files, {older[0]} had {prev_count}: the file set changed")
        return month, files, warnings
    raise DetectError("No complete month found. " + " ".join(warnings))


# ── probes ───────────────────────────────────────────────────────────────────
def probe_speed(url, limit=SPEED_BYTES, timeout=30):
    """Bytes per second while reading the first `limit` bytes; 0 if it fails."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Range": f"bytes=0-{limit - 1}"})
        start = time.monotonic()
        got = 0
        with urllib.request.urlopen(req, timeout=timeout) as r:
            while got < limit and time.monotonic() - start < timeout:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                got += len(chunk)
        elapsed = max(time.monotonic() - start, 1e-6)
        return int(got / elapsed)
    except Exception as e:  # a failing probe just makes that source lose
        print(f"::warning::Speed probe failed for {url}: {e}", file=sys.stderr)
        return 0


# ── main ─────────────────────────────────────────────────────────────────────
def detect(month_arg, min_age_hours, now=None):
    now = now or datetime.now(timezone.utc)
    if month_arg and not MONTH_RE.match(month_arg):
        raise DetectError(f"Invalid month '{month_arg}'. Expected YYYY-MM.")
    root = propfind(f"{RF_BASE}/")
    cache = {}

    def list_month_files(m):
        if m not in cache:
            cache[m] = zip_files(propfind(f"{RF_BASE}/{m}/"))
        return cache[m]

    warnings = []
    if month_arg:
        month = month_arg
        files = list_month_files(month)
        if not files:
            raise DetectError(f"No .zip files found for {month} at the Receita Federal.")
        older = [m for m in all_months(root) if m < month]
        if older:
            prev = len(list_month_files(older[0]))
            if prev and prev != len(files):
                warnings.append(f"{month} has {len(files)} files, {older[0]} had {prev}: the file set changed")
    else:
        month, files, warnings = choose_month(root, list_month_files, min_age_hours, now)

    try:
        _, cd_index = http(f"{CD_BASE}/")
        cd_dir = find_cd_dir(cd_index.decode("utf-8", "replace"), month)
    except DetectError as e:
        warnings.append(f"Casa dos Dados index unavailable ({e}); the second source cannot be used")
        cd_dir = ""

    names = {f["name"] for f in files}
    speed_file = SPEED_FILE if SPEED_FILE in names else max(files, key=lambda f: f["size"])["name"]
    rf_speed = probe_speed(f"{RF_BASE}/{month}/{speed_file}")
    cd_speed = probe_speed(f"{CD_BASE}/{cd_dir}/{speed_file}") if cd_dir else 0
    source = "receita_federal" if rf_speed >= cd_speed else "casadados"

    return {
        "month": month,
        "rf_dir": month,
        "cd_dir": cd_dir,
        "source": source,
        "rf_speed": rf_speed,
        "cd_speed": cd_speed,
        "file_count": len(files),
        "matrix": {"include": files},
        "warnings": warnings,
    }


def write_github_output(path, result):
    with open(path, "a") as f:
        for key in ("month", "rf_dir", "cd_dir", "source"):
            f.write(f"{key}={result[key]}\n")
        f.write(f"release_tag={result['month']}\n")
        f.write(f"file_count={result['file_count']}\n")
        f.write("matrix<<EOF_MATRIX\n" + json.dumps(result["matrix"]) + "\nEOF_MATRIX\n")


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--month", default="")
    ap.add_argument("--min-age-hours", type=float, default=0)
    ap.add_argument("--github-output")
    args = ap.parse_args(argv)
    try:
        result = detect(args.month, args.min_age_hours)
    except DetectError as e:
        print(f"::error::{e}", file=sys.stderr)
        return 1
    for w in result["warnings"]:
        print(f"::warning::{w}")
    print(f"Target month: {result['month']} ({result['file_count']} files)")
    print(f"RF speed: {result['rf_speed']} B/s | CD speed: {result['cd_speed']} B/s | best source: {result['source']}")
    if args.github_output:
        write_github_output(args.github_output, result)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
