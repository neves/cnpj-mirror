#!/usr/bin/env bash
# Mirror one file of a month into a GitHub release.
#
# Download from the faster source (falling back to the other), check the size,
# hash it, compare the hash with the same file read from the other source, then
# upload it (in parts when it exceeds the release limit) together with a
# <file>.sha256 sidecar that the finalize job merges into checksums.sha256.
#
# Required environment
#   TAG, FNAME, FSIZE, RF_DIR, CD_DIR, BEST_SOURCE, GITHUB_REPOSITORY,
#   ASSET_STATUS (missing|nosum|mismatch), ALLOW_UNVERIFIED (true|false)
#   GH_TOKEN for gh
# Optional (defaults are the production values; tests override them)
#   RF_BASE, CD_BASE, PART_BYTES, GH_LIMIT, MAX_RETRIES, RETRY_SLEEP_UNIT,
#   STALL_BYTES_PER_SEC, STALL_SECONDS, RANGE_MIN_BYTES, RANGE_BYTES, RANGE_PARALLEL
set -euo pipefail

: "${RF_BASE:=https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9}"
: "${CD_BASE:=https://dados-abertos-rf-cnpj.casadosdados.com.br/arquivos}"
: "${PART_BYTES:=1900000000}"
: "${GH_LIMIT:=2147483648}"
: "${MAX_RETRIES:=3}"
: "${RETRY_SLEEP_UNIT:=30}"
# A transfer slower than this for STALL_SECONDS counts as stalled and is
# aborted, so an attempt fails quickly instead of hanging.
: "${STALL_BYTES_PER_SEC:=102400}"
: "${STALL_SECONDS:=120}"
# The Receita serves about 0.7 MB/s per connection to GitHub runners and the
# total grows with the number of connections, so large files are cross-checked
# as several ranges read in parallel instead of one long stream.
: "${RANGE_MIN_BYTES:=268435456}"
: "${RANGE_BYTES:=134217728}"
: "${RANGE_PARALLEL:=8}"
: "${ALLOW_UNVERIFIED:=false}"
: "${ASSET_STATUS:=missing}"

RF_URL="${RF_BASE}/${RF_DIR}/${FNAME}"
CD_URL=""
if [[ -n "${CD_DIR}" ]]; then
  CD_URL="${CD_BASE}/${CD_DIR}/${FNAME}"
fi

# Download with resume. A partial file is only reused when it came from the
# same URL, so bytes from two different sources are never mixed.
download_file() {
  local url="$1"
  local out="$2"
  if [[ -f "${out}" && "$(cat "${out}.src" 2>/dev/null)" != "${url}" ]]; then
    rm -f "${out}"
  fi
  echo "${url}" > "${out}.src"
  echo "Downloading from: ${url}"
  curl -fL -C - --retry 3 --retry-delay 5 --retry-max-time 600 \
    --connect-timeout 30 --speed-limit "${STALL_BYTES_PER_SEC}" --speed-time "${STALL_SECONDS}" \
    --max-time 7200 \
    --progress-bar \
    -o "${out}" \
    "${url}"
}

# Hash a remote file while streaming it; nothing is written to disk.
stream_sha256() {
  curl -fSL --progress-bar --connect-timeout 30 \
    --speed-limit "${STALL_BYTES_PER_SEC}" --speed-time "${STALL_SECONDS}" \
    --max-time 7200 "$1" | sha256sum | cut -d' ' -f1
}

# Cross-check range $2 of FNAME.tmp against the same bytes read from URL $1.
# Writes OK, DIFF or ERR to $3/$2. No "set -e" here: it runs in the background.
check_range() {
  local url="$1" i="$2" dir="$3" start len end local_sha remote_sha try
  start=$((i * RANGE_BYTES))
  len=$((ACTUAL_SIZE - start))
  if [[ ${len} -gt ${RANGE_BYTES} ]]; then len=${RANGE_BYTES}; fi
  end=$((start + len - 1))
  local_sha=$(dd if="${FNAME}.tmp" iflag=skip_bytes,count_bytes skip="${start}" count="${len}" \
    bs=16M status=none | sha256sum | cut -d' ' -f1)
  for try in 1 2 3; do
    if remote_sha=$(curl -fsS --connect-timeout 30 \
        --speed-limit "${STALL_BYTES_PER_SEC}" --speed-time "${STALL_SECONDS}" \
        --max-time 3600 -r "${start}-${end}" "${url}" | sha256sum | cut -d' ' -f1); then
      if [[ "${remote_sha}" == "${local_sha}" ]]; then echo OK; else echo DIFF; fi > "${dir}/${i}"
      return 0
    fi
    echo "::warning::Range ${i} (${start}-${end}) failed, try ${try}/3" >&2
    sleep $((try * RETRY_SLEEP_UNIT))
  done
  echo ERR > "${dir}/${i}"
}

# Compare FNAME.tmp with URL in parallel ranges. Returns 0 identical,
# 1 transfer error (the local file may still be fine), 2 the bytes differ.
ranges_match() {
  local url="$1" dir="${FNAME}.ranges" n i result ok=0 diff=0 err=0
  rm -rf "${dir}"
  mkdir -p "${dir}"
  n=$(((ACTUAL_SIZE + RANGE_BYTES - 1) / RANGE_BYTES))
  echo "Cross-checking ${n} ranges of up to ${RANGE_BYTES} bytes, ${RANGE_PARALLEL} at a time"
  for ((i = 0; i < n; i++)); do
    while [[ $(jobs -rp | wc -l) -ge ${RANGE_PARALLEL} ]]; do wait -n || true; done
    check_range "${url}" "${i}" "${dir}" &
  done
  wait
  for ((i = 0; i < n; i++)); do
    result=$(cat "${dir}/${i}" 2>/dev/null || echo ERR)
    case "${result}" in
      OK) ok=$((ok + 1)) ;;
      DIFF) diff=$((diff + 1)) ;;
      *) err=$((err + 1)) ;;
    esac
  done
  rm -rf "${dir}"
  echo "Ranges: ${ok} identical, ${diff} different, ${err} failed to read"
  if [[ ${diff} -gt 0 ]]; then return 2; fi
  if [[ ${err} -gt 0 ]]; then return 1; fi
  return 0
}

# Compare FNAME.tmp (hash ${REAL_SHA}) with the same file at URL $1.
# Returns 0 identical, 1 transfer error, 2 the bytes differ.
cross_check() {
  local sha
  if [[ ${ACTUAL_SIZE} -ge ${RANGE_MIN_BYTES} ]]; then
    ranges_match "$1"
    return
  fi
  if ! sha=$(stream_sha256 "$1"); then return 1; fi
  if [[ "${sha}" == "${REAL_SHA}" ]]; then return 0; fi
  echo "Hashes: ${REAL_SHA} (downloaded) vs ${sha} (other source)"
  return 2
}

# Two-letter suffix of part number $1, as split(1) names them: aa, ab, ..., az, ba
part_suffix() {
  local letters=abcdefghijklmnopqrstuvwxyz
  echo "${letters:$(($1 / 26)):1}${letters:$(($1 % 26)):1}"
}

# Remove every earlier asset of this file (whole, parts, sidecar): the file
# changed at the source, so nothing of the previous version may stay behind.
delete_outdated_assets() {
  local escaped=${FNAME//./\\.}
  gh release view "${TAG}" --repo "${GITHUB_REPOSITORY}" --json assets --jq '.assets[].name' \
    | grep -E "^${escaped}(\.part-[a-z]{2}|\.sha256)?$" \
    | while read -r old; do
        echo "Removing outdated asset ${old}"
        gh release delete-asset "${TAG}" "${old}" --repo "${GITHUB_REPOSITORY}" --yes
      done || true
}

# Upload FNAME; sets PART_SUMS ("hash  name" lines) when it had to be split.
upload_file() {
  PART_SUMS=""
  if [[ ${ACTUAL_SIZE} -gt ${GH_LIMIT} ]]; then
    echo "File is ${ACTUAL_SIZE} bytes (over the release limit), uploading in parts of ${PART_BYTES} bytes"
    # One part at a time: cut, hash, upload, delete.
    local offset=0 idx=0 part
    while [[ ${offset} -lt ${ACTUAL_SIZE} ]]; do
      part="${FNAME}.part-$(part_suffix "${idx}")"
      dd if="${FNAME}" of="${part}" bs=16M skip="${offset}" count="${PART_BYTES}" \
        iflag=skip_bytes,count_bytes status=none
      PART_SUMS+="$(sha256sum "${part}")"$'\n'
      echo "Uploading part: ${part}"
      gh release upload "${TAG}" "${part}" --repo "${GITHUB_REPOSITORY}" --clobber
      rm "${part}"
      offset=$((offset + PART_BYTES))
      idx=$((idx + 1))
    done
    PART_SUMS="${PART_SUMS%$'\n'}"
  else
    echo "Uploading ${FNAME} (${ACTUAL_SIZE} bytes)"
    gh release upload "${TAG}" "${FNAME}" --repo "${GITHUB_REPOSITORY}" --clobber
  fi
  rm "${FNAME}"
}

attempt=0
while [[ ${attempt} -lt ${MAX_RETRIES} ]]; do
  attempt=$((attempt + 1))
  echo "=== Attempt ${attempt}/${MAX_RETRIES} for ${FNAME} ==="
  rm -f "${FNAME}"

  # Primary/fallback follow the speed measured by the detect job.
  if [[ "${BEST_SOURCE}" == "receita_federal" ]]; then
    primary_url="${RF_URL}"
    fallback_url="${CD_URL}"
  else
    primary_url="${CD_URL:-${RF_URL}}"
    fallback_url="${RF_URL}"
  fi

  used_url=""
  if download_file "${primary_url}" "${FNAME}.tmp"; then
    used_url="${primary_url}"
  elif [[ -n "${fallback_url}" ]]; then
    rm -f "${FNAME}.tmp"
    if download_file "${fallback_url}" "${FNAME}.tmp"; then
      used_url="${fallback_url}"
    fi
  fi

  if [[ -z "${used_url}" ]]; then
    echo "::warning::Download failed on attempt ${attempt}"
    sleep $((attempt * RETRY_SLEEP_UNIT))
    continue
  fi

  # Size must equal what the Receita's WebDAV reports.
  ACTUAL_SIZE=$(stat -c '%s' "${FNAME}.tmp")
  echo "Expected size: ${FSIZE}, actual: ${ACTUAL_SIZE}"
  if [[ "${ACTUAL_SIZE}" != "${FSIZE}" ]]; then
    echo "::warning::Size mismatch (expected ${FSIZE}, got ${ACTUAL_SIZE})"
    rm -f "${FNAME}.tmp"
    sleep $((attempt * RETRY_SLEEP_UNIT))
    continue
  fi
  echo "OK Size verified (${ACTUAL_SIZE} bytes)"

  REAL_SHA=$(sha256sum "${FNAME}.tmp" | cut -d' ' -f1)
  echo "SHA-256: ${REAL_SHA}"

  # Cross-check against the OTHER source (streamed, not stored).
  if [[ "${used_url}" == "${RF_URL}" ]]; then
    cross_url="${CD_URL}"
  else
    cross_url="${RF_URL}"
  fi

  if [[ -n "${cross_url}" ]]; then
    echo "Cross-checking against: ${cross_url}"
    cross_start=${SECONDS}
    cross_rc=0
    cross_check "${cross_url}" || cross_rc=$?
    echo "Cross-check read took $((SECONDS - cross_start))s"
    if [[ ${cross_rc} -eq 1 ]]; then
      echo "::warning::Cross-check download failed on attempt ${attempt}; keeping the verified download"
      sleep $((attempt * RETRY_SLEEP_UNIT))
      continue
    elif [[ ${cross_rc} -ne 0 ]]; then
      echo "::warning::Sources disagree for ${FNAME}"
      rm -f "${FNAME}.tmp"
      sleep $((attempt * RETRY_SLEEP_UNIT))
      continue
    fi
    echo "OK Both sources serve identical bytes"
  elif [[ "${ALLOW_UNVERIFIED}" == "true" ]]; then
    echo "::warning::No second source for ${FNAME}; published without cross-check"
  else
    echo "::error::No second source available for ${FNAME}"
    exit 1
  fi

  mv "${FNAME}.tmp" "${FNAME}"
  rm -f "${FNAME}.tmp.src"

  if [[ "${ASSET_STATUS}" == "mismatch" ]]; then
    delete_outdated_assets
  fi

  upload_file

  # Per-file sidecar, merged into checksums.sha256 by the finalize job.
  {
    printf '%s  %s\n' "${REAL_SHA}" "${FNAME}"
    if [[ -n "${PART_SUMS}" ]]; then
      echo "${PART_SUMS}"
    fi
  } > "${FNAME}.sha256"
  gh release upload "${TAG}" "${FNAME}.sha256" --repo "${GITHUB_REPOSITORY}" --clobber
  rm "${FNAME}.sha256"

  echo "OK ${FNAME} uploaded successfully (SHA-256: ${REAL_SHA})"
  exit 0
done

echo "::error::All ${MAX_RETRIES} attempts failed for ${FNAME}"
exit 1
