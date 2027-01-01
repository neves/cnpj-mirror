#!/usr/bin/env python3
"""
List files for a given CNPJ month from Receita Federal WebDAV.
Outputs JSON: [{"name": "...", "size": N, "md5": "..."}]

Usage: python3 list-files.py 2026-12
"""

import sys
import json
import urllib.request
import xml.etree.ElementTree as ET

WEBDAV_BASE = "https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9"
CASADADOS_BASE = "https://dados-abertos-rf-cnpj.casadosdados.com.br/arquivos"

NS = {
    "d": "DAV:",
    "oc": "http://owncloud.org/ns",
    "nc": "http://nextcloud.org/ns",
}


def list_webdav(month: str) -> list[dict]:
    """List files from Receita Federal WebDAV for a given YYYY-MM month."""
    url = f"{WEBDAV_BASE}/{month}/"
    req = urllib.request.Request(
        url,
        method="PROPFIND",
        headers={"Depth": "1", "Content-Type": "application/xml"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read()

    root = ET.fromstring(body)
    files = []
    for response in root.findall("d:response", NS):
        href = response.find("d:href", NS).text
        fname = href.rstrip("/").split("/")[-1]
        if not fname.endswith(".zip"):
            continue
        for prop in response.findall(".//d:prop", NS):
            size_el = prop.find("d:getcontentlength", NS)
            etag_el = prop.find("d:getetag", NS)
            if size_el is not None and etag_el is not None:
                etag = etag_el.text.strip('"')
                files.append(
                    {
                        "name": fname,
                        "size": int(size_el.text),
                        "md5": etag,
                    }
                )
    return sorted(files, key=lambda f: f["name"])


def find_casadados_dir(month_prefix: str) -> str | None:
    """Find the Casa dos Dados directory for a YYYY-MM prefix."""
    import re
    url = f"{CASADADOS_BASE}/"
    with urllib.request.urlopen(url, timeout=30) as resp:
        body = resp.read().decode("utf-8", errors="replace")
    matches = re.findall(r'href="(\d{4}-\d{2}-\d{2}/)"', body)
    for m in sorted(matches, reverse=True):
        if m.startswith(month_prefix):
            return m.rstrip("/")
    return None


def list_casadados(month_prefix: str) -> tuple[str | None, list[dict]]:
    """List files from Casa dos Dados for a YYYY-MM prefix."""
    import re
    dirname = find_casadados_dir(month_prefix)
    if not dirname:
        return None, []
    url = f"{CASADADOS_BASE}/{dirname}/"
    with urllib.request.urlopen(url, timeout=30) as resp:
        body = resp.read().decode("utf-8", errors="replace")
    fnames = re.findall(r'href="([^"/]+\.zip)"', body)
    return dirname, [{"name": f} for f in sorted(fnames)]


if __name__ == "__main__":
    month = sys.argv[1] if len(sys.argv) > 1 else ""
    if not month:
        print("Usage: list-files.py YYYY-MM", file=sys.stderr)
        sys.exit(1)

    try:
        files = list_webdav(month)
        print(json.dumps({"source": "receita_federal", "month": month, "files": files}))
    except Exception as e:
        print(f"WebDAV error: {e}", file=sys.stderr)
        # Fallback to Casa dos Dados (no checksums available there)
        dirname, files = list_casadados(month)
        if not dirname:
            print(f"Month {month} not found in either source", file=sys.stderr)
            sys.exit(1)
        print(json.dumps({"source": "casadados", "dirname": dirname, "month": month, "files": files}))
