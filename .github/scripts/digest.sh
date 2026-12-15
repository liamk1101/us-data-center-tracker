#!/usr/bin/env bash
# Post today's digest on the "Daily digest" issue: one comment per day, replaced if the job runs again.
# The text is passed as a file, never through the shell: it contains third-party headlines.
set -euo pipefail
file=data/raw/daily/digest.md
marker=$(head -n 1 "$file")                      # <!-- digest:YYYY-MM-DD -->
issue=$(gh issue list --state open --label daily-digest --json number --jq '.[0].number // empty')
if [ -z "$issue" ]; then
  gh label create daily-digest --color 364D6E --description "The daily update's log" 2>/dev/null || true
  url=$(gh issue create --title "Daily digest" --label daily-digest --body "Each day's update is posted here as a comment: new signals, flags raised, changes applied and failures. Signals are unverified leads. Watch this repository or subscribe to this issue to get the digest by email.")
  issue=${url##*/}
  gh issue pin "$issue" || true
fi
old=$(gh api --paginate "repos/$GH_REPO/issues/$issue/comments?since=$(date -u +%F)T00:00:00Z" \
  --jq ".[] | select(.body | startswith(\"$marker\")) | .id" | head -n 1)
if [ -n "$old" ]; then
  gh api --method PATCH "repos/$GH_REPO/issues/comments/$old" -F "body=@$file" --silent
else
  gh issue comment "$issue" --body-file "$file"
fi
# A successful run closes an open failure issue.
for n in $(gh issue list --state open --label pipeline-failure --json number --jq '.[].number'); do
  gh issue close "$n" --comment "The daily update succeeded again: $RUN_URL"
done
