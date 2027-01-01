#!/usr/bin/env bash
# Tests for scripts/open-issue.sh with a fake gh.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "${WORK}"' EXIT
export PATH="${ROOT}/tests/fakebin:${PATH}" FAKE_ISSUES_DIR="${WORK}/issues" GITHUB_REPOSITORY=o/r GH_TOKEN=x

FAILS=0
check() { local d="$1"; shift; if "$@"; then echo "  ok   ${d}"; else echo "  FAIL ${d}"; FAILS=$((FAILS + 1)); fi; }
count() { find "${FAKE_ISSUES_DIR}" -name '*.json' 2>/dev/null | wc -l; }
comments() { python3 -c "import json,sys; print(len(json.load(open(sys.argv[1]))['comments']))" "${FAKE_ISSUES_DIR}/$1.json"; }

echo "Body of the first report" > "${WORK}/b1.md"
echo "Second report" > "${WORK}/b2.md"

echo "== a new title opens an issue"
bash "${ROOT}/scripts/open-issue.sh" 'Mirror of 2026-12 failed' "${WORK}/b1.md" > /dev/null
check "one issue exists" test "$(count)" -eq 1

echo "== the same open title is not duplicated"
bash "${ROOT}/scripts/open-issue.sh" 'Mirror of 2026-12 failed' "${WORK}/b2.md" > /dev/null
check "still one issue" test "$(count)" -eq 1
check "no comment by default" test "$(comments 1)" -eq 0

echo "== --comment-if-exists adds a comment instead"
bash "${ROOT}/scripts/open-issue.sh" 'Mirror of 2026-12 failed' "${WORK}/b2.md" --comment-if-exists > /dev/null
check "still one issue" test "$(count)" -eq 1
check "one comment" test "$(comments 1)" -eq 1

echo "== a different title opens a second issue"
bash "${ROOT}/scripts/open-issue.sh" 'Mirror of 2027-01 failed' "${WORK}/b1.md" > /dev/null
check "two issues" test "$(count)" -eq 2

echo "== titles with quotes do not break the lookup"
bash "${ROOT}/scripts/open-issue.sh" 'Receita changed "Simples.zip"' "${WORK}/b1.md" > /dev/null
bash "${ROOT}/scripts/open-issue.sh" 'Receita changed "Simples.zip"' "${WORK}/b1.md" > /dev/null
check "three issues, quoted title created once" test "$(count)" -eq 3

echo
if (( FAILS )); then echo "${FAILS} check(s) failed"; exit 1; fi
echo "all checks passed"
