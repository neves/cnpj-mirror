#!/usr/bin/env bash
# Open a GitHub issue, without duplicating one that is already open.
#
#   open-issue.sh TITLE BODY_FILE [--comment-if-exists]
#
# An open issue with exactly the same title is reused: by default nothing more
# is done; with --comment-if-exists BODY_FILE is added to it as a comment.
# Needs GH_TOKEN (issues: write) and GITHUB_REPOSITORY.
set -euo pipefail

title="${1:?usage: open-issue.sh TITLE BODY_FILE [--comment-if-exists]}"
body_file="${2:?usage: open-issue.sh TITLE BODY_FILE [--comment-if-exists]}"
comment_if_exists="${3:-}"

existing=$(gh issue list --repo "${GITHUB_REPOSITORY}" --state open --limit 200 \
  --json number,title --jq "map(select(.title == \"${title//\"/\\\"}\")) | .[0].number // empty")

if [[ -n "${existing}" ]]; then
  if [[ "${comment_if_exists}" == "--comment-if-exists" ]]; then
    gh issue comment "${existing}" --repo "${GITHUB_REPOSITORY}" --body-file "${body_file}"
    echo "Commented on existing issue #${existing}"
  else
    echo "Issue #${existing} is already open; nothing to do"
  fi
else
  gh issue create --repo "${GITHUB_REPOSITORY}" --title "${title}" --body-file "${body_file}"
fi
