#!/usr/bin/env python3
"""
Detect the latest available month from Receita Federal WebDAV (or Casa dos Dados fallback).
Prints the month in YYYY-MM format and the full date-tagged directory name.

Output (JSON):
{
  "month": "2026-12",
  "rf_dir": "2026-12",
  "cd_dir": "2026-12-13",
  "source": "receita_federal"
}
"""

import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

WEBDAV_BASE = "https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9"
CASADADOS_BASE = "https://dados-abertos-rf-cnpj.casadosdados.com.br/arquivos"
NS = {"d": "DAV:"}
# Minimum expected files per monthly dump
MIN_FILES = 37


def list_rf_months() -> list[str]:
    """Return sorted list of YYYY-MM strings available on Receita Federal WebDAV."""
    req = urllib.request.Request(
        f"{WEBDAV_BASE}/",
        method="PROPFIND",
        headers={"Depth": "1"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read()
    root = ET.fromstring(body)
    months = []
    for resp_el in root.findall("d:response", NS):
        href = resp_el.find("d:href", NS).text.rstrip("/")
        part = href.split("/")[-1]
        if re.match(r"^\d{4}-\d{2}$", part):
            months.append(part)
    return sorted(months)


def count_rf_files(month: str) -> int:
    """Count ZIP files in a Receita Federal monthly directory."""
    req = urllib.request.Request(
        f"{WEBDAV_BASE}/{month}/",
        method="PROPFIND",
        headers={"Depth": "1"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read()
    root = ET.fromstring(body)
    count = 0
    for resp_el in root.findall("d:response", NS):
        href = resp_el.find("d:href", NS).text
        if href.endswith(".zip"):
            count += 1
    return count


def find_cd_dir(month_prefix: str) -> str | None:
    """Find Casa dos Dados directory matching YYYY-MM prefix."""
    with urllib.request.urlopen(f"{CASADADOS_BASE}/", timeout=30) as resp:
        body = resp.read().decode()
    matches = re.findall(r'href="(\d{4}-\d{2}-\d{2}/)"', body)
    for m in sorted(matches, reverse=True):
        if m.startswith(month_prefix):
            return m.rstrip("/")
    return None


def detect_from_rf() -> dict | None:
    months = list_rf_months()
    # Walk from newest month backwards
    for month in reversed(months):
        try:
            n = count_rf_files(month)
            if n >= MIN_FILES:
                cd_dir = find_cd_dir(month)
                return {
                    "month": month,
                    "rf_dir": month,
                    "cd_dir": cd_dir,
                    "source": "receita_federal",
                }
        except Exception:
            continue
    return None


def detect_from_cd() -> dict | None:
    with urllib.request.urlopen(f"{CASADADOS_BASE}/", timeout=30) as resp:
        body = resp.read().decode()
    matches = sorted(
        re.findall(r'href="(\d{4}-\d{2}-\d{2}/)"', body), reverse=True
    )
    for dirname in matches:
        dirname = dirname.rstrip("/")
        month = dirname[:7]
        return {
            "month": month,
            "rf_dir": None,
            "cd_dir": dirname,
            "source": "casadados",
        }
    return None


if __name__ == "__main__":
    result = None
    try:
        result = detect_from_rf()
    except Exception as e:
        print(f"RF detection failed: {e}", file=sys.stderr)

    if not result:
        try:
            result = detect_from_cd()
        except Exception as e:
            print(f"CD detection failed: {e}", file=sys.stderr)

    if not result:
        print("No available month found in either source", file=sys.stderr)
        sys.exit(1)

    print(json.dumps(result))
