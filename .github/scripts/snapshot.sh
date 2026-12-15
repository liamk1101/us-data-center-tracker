#!/usr/bin/env bash
# Replace the single-file offline copy of the site on the rolling "snapshot" release.
set -euo pipefail
src=$(ls -1 snapshots/tracker_snapshot_*.html | sort | tail -n 1)
cp "$src" us-data-center-tracker-snapshot.html
gh release view snapshot >/dev/null 2>&1 || gh release create snapshot --title "Offline snapshot (latest)" --latest=false \
  --notes "The whole tracker as one HTML file that opens without a network connection. Replaced by every daily update. Data: ODbL, see DATA_LICENSE."
gh release upload snapshot us-data-center-tracker-snapshot.html --clobber
rm us-data-center-tracker-snapshot.html
