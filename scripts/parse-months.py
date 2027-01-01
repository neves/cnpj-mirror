#!/usr/bin/env python3
"""
Read PROPFIND XML from stdin, print one YYYY-MM per line (newest first).
"""
import sys
import re
import xml.etree.ElementTree as ET

NS = {"d": "DAV:"}
root = ET.fromstring(sys.stdin.read())
months = []
for r in root.findall("d:response", NS):
    href = r.find("d:href", NS).text.rstrip("/")
    part = href.split("/")[-1]
    if re.match(r"^\d{4}-\d{2}$", part):
        months.append(part)
for m in sorted(months, reverse=True):
    print(m)
