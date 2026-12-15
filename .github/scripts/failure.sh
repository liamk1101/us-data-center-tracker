#!/usr/bin/env bash
# Open the "pipeline-failure" issue, or add to it if one is already open.
set -euo pipefail
body=$(mktemp)
{
  case "${STAGE:-checks}" in
    after-commit) echo "The daily update on $(date -u +%F) updated the data, which passed every check, but a later step (offline snapshot or digest) failed." ;;
    deploy) echo "The daily update on $(date -u +%F) updated the data, which passed every check, but the site could not be deployed. It still shows the previous version." ;;
    *) echo "The daily update on $(date -u +%F) failed. Nothing was published; the site still shows the last good data." ;;
  esac
  echo
  echo "Run: $RUN_URL"
  echo
  echo "What to do: docs/RUNBOOK.md, \"Recover from a failed run\"."
  if [ -f data/raw/daily/digest.md ]; then
    echo
    echo "<details><summary>Digest from the failed run (not applied)</summary>"
    echo
    head -c 30000 data/raw/daily/digest.md
    echo
    echo "</details>"
  fi
} > "$body"
gh label create pipeline-failure --color B60205 --description "The daily update failed" 2>/dev/null || true
issue=$(gh issue list --state open --label pipeline-failure --json number --jq '.[0].number // empty')
if [ -n "$issue" ]; then
  gh issue comment "$issue" --body-file "$body"
else
  gh issue create --title "Daily update failed" --label pipeline-failure --body-file "$body"
fi
