#!/usr/bin/env python3
"""
Rewrite the table of mirrored months in the README.

  update-months.py RELEASES_JSON README

RELEASES_JSON holds the output of
  gh api --paginate repos/OWNER/REPO/releases \\
    --jq '[.[] | {tag: .tag_name, draft, published_at, url: .html_url, assets: [.assets[] | {name, size}]}]'
(one JSON array per page, concatenated). The table goes between the markers
<!-- months:start --> and <!-- months:end -->. Drafts and tags that are not
YYYY-MM are ignored. Prints whether the README changed.
"""
import json
import re
import sys

START = "<!-- months:start -->"
END = "<!-- months:end -->"
ZIP = re.compile(r"^(?P<base>.+\.zip)(\.part-[a-z]{2})?$")


def load_pages(text):
    """All JSON values in text (gh prints one array per page)."""
    dec, i, out = json.JSONDecoder(), 0, []
    while i < len(text):
        while i < len(text) and text[i].isspace():
            i += 1
        if i >= len(text):
            break
        value, i = dec.raw_decode(text, i)
        out.extend(value if isinstance(value, list) else [value])
    return out


def summarize(release):
    """(files, bytes) of the data assets: checksums and sidecars do not count."""
    bases, total = set(), 0
    for a in release["assets"]:
        m = ZIP.match(a["name"])
        if m:
            bases.add(m.group("base"))
            total += a["size"]
    return len(bases), total


def render(releases):
    rows = []
    for r in sorted(releases, key=lambda r: r["tag"], reverse=True):
        if r.get("draft") or not re.fullmatch(r"\d{4}-\d{2}", r["tag"]):
            continue
        files, size = summarize(r)
        gb = f"{size / 1e9:.2f}".replace(".", ",")
        published = (r.get("published_at") or "")[:10]
        rows.append(f"| {r['tag']} | {published} | {files} | {gb} GB | [{r['tag']}]({r['url']}) |")
    if not rows:
        rows = ["| (nenhum ainda) | | | | |"]
    head = ["| Mês | Publicado em | Arquivos | Tamanho | Release |", "|-----|--------------|----------|---------|---------|"]
    return "\n".join(head + rows)


def replace_block(readme, table):
    if START not in readme or END not in readme:
        raise SystemExit(f"README has no {START} / {END} markers")
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    return pattern.sub(lambda _: f"{START}\n{table}\n{END}", readme, count=1)


def main(argv):
    releases = load_pages(open(argv[0]).read())
    readme = open(argv[1]).read()
    updated = replace_block(readme, render(releases))
    if updated != readme:
        open(argv[1], "w").write(updated)
        print("README updated")
    else:
        print("README already up to date")


if __name__ == "__main__":
    main(sys.argv[1:])
