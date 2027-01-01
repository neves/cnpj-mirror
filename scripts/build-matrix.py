#!/usr/bin/env python3
"""
Read PROPFIND XML from stdin, print a GitHub Actions matrix JSON.
Output: {"include": [{"name": "...", "size": N}, ...]}
"""
import sys
import json
import xml.etree.ElementTree as ET

NS = {"d": "DAV:"}
root = ET.fromstring(sys.stdin.read())
files = []
for r in root.findall("d:response", NS):
    href = r.find("d:href", NS).text
    fname = href.rstrip("/").split("/")[-1]
    if not fname.endswith(".zip"):
        continue
    for prop in r.findall(".//d:prop", NS):
        s = prop.find("d:getcontentlength", NS)
        if s is not None:
            files.append({"name": fname, "size": int(s.text)})

files.sort(key=lambda x: x["name"])
print(json.dumps({"include": files}))
