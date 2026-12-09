#!/bin/bash
# Fetch Google Scholar stats on this Mac and push them to the google-scholar-stats branch.
# Installed to ~/.gs-crawler by install.sh and run by launchd every 3 days.
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"

HOME_DIR="$HOME/.gs-crawler"
REPO="swagshaw/swagshaw.github.io"
export GOOGLE_SCHOLAR_ID="lgcOwb4AAAAJ"

echo "=== $(date) ==="
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

"$HOME_DIR/venv/bin/python" -I "$HOME_DIR/main.py"

cd results
git init -q
git config user.name "swagshaw"
git config user.email "swagshaw@users.noreply.github.com"
git add ./*.json
git commit -q -m "Updated Citation Data"
git -c credential.helper= -c credential.helper='!gh auth git-credential' \
  push -q --force "https://github.com/$REPO.git" HEAD:google-scholar-stats

for f in gs_data.json gs_data_shieldsio.json; do
  curl -s "https://purge.jsdelivr.net/gh/$REPO@google-scholar-stats/$f" >/dev/null || true
done
echo "Pushed."
