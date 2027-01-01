#!/usr/bin/env python3
"""
Read PROPFIND XML (Depth: 1 on the root folder) from stdin and print one
YYYY-MM per line, newest first.

--min-age-hours N  skip months whose folder was modified less than N hours ago.
                   The folder changes while files are still being uploaded, so
                   a recent change means the month may be incomplete.
"""
import argparse
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

NS = {"d": "DAV:"}


def list_months(xml_text, min_age_hours=0, now=None):
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=min_age_hours)
    root = ET.fromstring(xml_text)
    months = []
    for r in root.findall("d:response", NS):
        href = r.find("d:href", NS).text.rstrip("/")
        name = href.split("/")[-1]
        if not re.match(r"^\d{4}-\d{2}$", name):
            continue
        modified = r.find(".//d:getlastmodified", NS)
        if min_age_hours and modified is not None:
            if parsedate_to_datetime(modified.text) > cutoff:
                continue
        months.append(name)
    return sorted(months, reverse=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-age-hours", type=float, default=0)
    args = ap.parse_args()
    for m in list_months(sys.stdin.read(), args.min_age_hours):
        print(m)
