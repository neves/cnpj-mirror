#!/usr/bin/env bash
# Tests for scripts/mirror-file.sh against local HTTP servers and a fake gh.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="$(mktemp -d)"
PIDS=()
cleanup() {
  for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null || true; done
  rm -rf "${WORK}"
}
trap cleanup EXIT

FAILS=0
# Set by start_server and read through indirect expansion (${!cdport}) in run_case.
# shellcheck disable=SC2034
PORT_rf="" PORT_cd="" PORT_cdbad="" PORT_cdstall="" PORT_cdtail="" PORT_cdstall2=""
pass() { echo "  ok   $1"; }
fail() { echo "  FAIL $1"; FAILS=$((FAILS + 1)); }
check() { # check "description" command...
  local d="$1"; shift
  if "$@"; then pass "$d"; else fail "$d"; fi
}

start_server() { # start_server ROOT NAME [extra args]  -> sets PORT_<NAME>
  local root="$1" name="$2"; shift 2
  python3 "${ROOT}/tests/httpserver.py" "${root}" "${WORK}/${name}.port" "$@" &
  PIDS+=($!)
  for _ in $(seq 50); do [[ -s "${WORK}/${name}.port" ]] && break; sleep 0.1; done
  printf -v "PORT_${name}" '%s' "$(cat "${WORK}/${name}.port")"
}

# Fixtures: the same 5000-byte file at both "sources"; a different one for the
# disagreement case.
mkdir -p "${WORK}/rf/2026-12" "${WORK}/cd/2026-12-13" "${WORK}/cd-bad/2026-12-13" "${WORK}/cd-stall/2026-12-13" "${WORK}/cd-tail/2026-12-13" "${WORK}/cd-stall2/2026-12-13"
head -c 5000 /dev/urandom > "${WORK}/rf/2026-12/X.zip"
cp "${WORK}/rf/2026-12/X.zip" "${WORK}/cd/2026-12-13/X.zip"
cp "${WORK}/rf/2026-12/X.zip" "${WORK}/cd-stall/2026-12-13/X.zip"
head -c 5000 /dev/urandom > "${WORK}/cd-bad/2026-12-13/X.zip"
cp "${WORK}/rf/2026-12/X.zip" "${WORK}/cd-stall2/2026-12-13/X.zip"
# identical except for the very last byte: only the last range can notice
python3 - "${WORK}/rf/2026-12/X.zip" "${WORK}/cd-tail/2026-12-13/X.zip" <<'PY'
import sys
b = bytearray(open(sys.argv[1], "rb").read())
b[-1] ^= 0xFF
open(sys.argv[2], "wb").write(b)
PY
SUM="$(sha256sum "${WORK}/rf/2026-12/X.zip" | cut -d' ' -f1)"

start_server "${WORK}/rf" rf
start_server "${WORK}/cd" cd
start_server "${WORK}/cd-bad" cdbad
start_server "${WORK}/cd-stall" cdstall --stall-once /2026-12-13/X.zip
start_server "${WORK}/cd-tail" cdtail
start_server "${WORK}/cd-stall2" cdstall2 --stall-once /2026-12-13/X.zip

# run_case NAME CD_PORT_VAR [VAR=value ...]: runs the script in a fresh dir
run_case() {
  local name="$1" cdport="$2"; shift 2
  RC_DIR="${WORK}/run-${name}"
  REL_DIR="${WORK}/release-${name}"
  mkdir -p "${RC_DIR}" "${REL_DIR}"
  (
    cd "${RC_DIR}" || exit 99
    env PATH="${ROOT}/tests/fakebin:${PATH}" FAKE_RELEASE_DIR="${REL_DIR}" \
      GITHUB_REPOSITORY=o/r GH_TOKEN=x TAG=2026-12 FNAME=X.zip FSIZE=5000 \
      RF_DIR=2026-12 CD_DIR=2026-12-13 BEST_SOURCE=casadados ASSET_STATUS=missing \
      RF_BASE="http://127.0.0.1:${PORT_rf}" CD_BASE="http://127.0.0.1:${!cdport}" \
      MAX_RETRIES=2 RETRY_SLEEP_UNIT=0 "$@" \
      bash "${ROOT}/scripts/mirror-file.sh"
  ) > "${WORK}/${name}.log" 2>&1
  RC=$?
}
uploaded() { [[ -f "${REL_DIR}/$1" ]]; }
log_has() { grep -q -- "$1" "${WORK}/${CASE}.log"; }

echo "== happy path: same bytes at both sources"
CASE="happy"; run_case happy PORT_cd
check "exit 0" test "${RC}" -eq 0
check "file uploaded" uploaded X.zip
check "sidecar has the sha256" grep -q "^${SUM}  X.zip$" "${REL_DIR}/X.zip.sha256"
check "uploaded bytes are identical" cmp -s "${REL_DIR}/X.zip" "${WORK}/rf/2026-12/X.zip"
check "cross-check reported" log_has "Both sources serve identical bytes"

echo "== the sources disagree: nothing may be published"
CASE="disagree"; run_case disagree PORT_cdbad
check "exit 1" test "${RC}" -eq 1
check "nothing uploaded" test -z "$(ls -A "${REL_DIR}")"
check "disagreement reported" log_has "Sources disagree"

echo "== size differs from what the Receita reports"
CASE="size"; run_case size PORT_cd FSIZE=4999
check "exit 1" test "${RC}" -eq 1
check "nothing uploaded" test -z "$(ls -A "${REL_DIR}")"

echo "== no second source"
CASE="nosecond"; run_case nosecond PORT_cd CD_DIR=
check "refused by default (exit 1)" test "${RC}" -eq 1
check "nothing uploaded" test -z "$(ls -A "${REL_DIR}")"
CASE="unverified"; run_case unverified PORT_cd CD_DIR= ALLOW_UNVERIFIED=true
check "allowed with allow_unverified (exit 0)" test "${RC}" -eq 0
check "warns that it was not cross-checked" log_has "published without cross-check"

echo "== cross-check stalls once, then works: the verified download is kept"
CASE="stall"; run_case stall PORT_cdstall BEST_SOURCE=receita_federal STALL_SECONDS=2 STALL_BYTES_PER_SEC=1000000
check "exit 0" test "${RC}" -eq 0
check "file uploaded" uploaded X.zip
check "stall was reported" log_has "Cross-check download failed"
check "second attempt reused the verified file" test "$(grep -c '^Downloading from' "${WORK}/stall.log")" -eq 2

echo "== cross-check in parallel ranges"
RANGES=(RANGE_MIN_BYTES=1000 RANGE_BYTES=700 RANGE_PARALLEL=3)
CASE="ranges"; run_case ranges PORT_cd "${RANGES[@]}"
check "exit 0" test "${RC}" -eq 0
check "file uploaded" uploaded X.zip
check "all 8 ranges identical" log_has "Ranges: 8 identical, 0 different, 0 failed"

echo "== a single different byte in the last range is caught"
CASE="tail"; run_case tail PORT_cdtail "${RANGES[@]}"
check "exit 1" test "${RC}" -eq 1
check "nothing uploaded" test -z "$(ls -A "${REL_DIR}")"
check "one range reported different" log_has "Ranges: 7 identical, 1 different"

echo "== a range stalls once: only that range is retried"
CASE="rangestall"; run_case rangestall PORT_cdstall2 "${RANGES[@]}" BEST_SOURCE=receita_federal STALL_SECONDS=2 STALL_BYTES_PER_SEC=1000000
check "exit 0" test "${RC}" -eq 0
check "file uploaded" uploaded X.zip
check "the retry was reported" log_has "failed, try 1/3"

echo "== large file is split in parts with per-part hashes (more than 26 parts)"
CASE="split"; run_case split PORT_cd GH_LIMIT=1000 PART_BYTES=150
check "exit 0" test "${RC}" -eq 0
check "no whole file uploaded" test ! -f "${REL_DIR}/X.zip"
PARTS=("${REL_DIR}"/X.zip.part-*)
check "34 parts uploaded" test "${#PARTS[@]}" -eq 34
check "part names run past az" uploaded X.zip.part-bh
(cd "${REL_DIR}" && cat X.zip.part-* > "${WORK}/rejoined.zip")
check "parts join back to the original" cmp -s "${WORK}/rejoined.zip" "${WORK}/rf/2026-12/X.zip"
cp "${WORK}/rejoined.zip" "${REL_DIR}/X.zip"
check "sidecar verifies parts and whole file" bash -c "cd '${REL_DIR}' && sha256sum -c --ignore-missing X.zip.sha256 >/dev/null"

echo "== file changed at the source: its old assets are removed, others stay"
CASE="outdated"
mkdir -p "${WORK}/release-outdated"
: > "${WORK}/release-outdated/X.zip.part-aa"; : > "${WORK}/release-outdated/X.zip.part-ab"
: > "${WORK}/release-outdated/X.zip.sha256"; : > "${WORK}/release-outdated/XzZIP.keep"; : > "${WORK}/release-outdated/Y.zip"
run_case outdated PORT_cd ASSET_STATUS=mismatch
check "exit 0" test "${RC}" -eq 0
check "old parts removed" test ! -e "${REL_DIR}/X.zip.part-aa" -a ! -e "${REL_DIR}/X.zip.part-ab"
check "new file uploaded" uploaded X.zip
check "unrelated assets untouched" test -e "${REL_DIR}/Y.zip" -a -e "${REL_DIR}/XzZIP.keep"

echo
if (( FAILS )); then echo "${FAILS} check(s) failed"; for f in "${WORK}"/*.log; do echo "--- ${f##*/}"; tail -15 "$f"; done; exit 1; fi
echo "all checks passed"
