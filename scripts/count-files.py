#!/usr/bin/env python3
"""
Read PROPFIND XML from stdin, print the count of .zip files.
"""
import sys
import xml.etree.ElementTree as ET

NS = {"d": "DAV:"}
root = ET.fromstring(sys.stdin.read())
count = sum(
    1
    for r in root.findall("d:response", NS)
    if r.find("d:href", NS).text.endswith(".zip")
)
print(count)
