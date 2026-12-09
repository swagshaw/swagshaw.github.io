#!/bin/bash
# Install the local citation crawler as a launchd job that runs every 3 days.
# Re-run after editing main.py or run.sh to update the installed copy.
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$HOME/.gs-crawler"
LABEL="io.github.swagshaw.gs-crawler"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
PYTHON="${PYTHON:-python3}"

mkdir -p "$DEST" "$HOME/Library/LaunchAgents"
cp "$SRC/main.py" "$SRC/requirements.txt" "$SRC/local/run.sh" "$DEST/"
chmod +x "$DEST/run.sh"
[ -x "$DEST/venv/bin/python" ] || "$PYTHON" -m venv "$DEST/venv"
"$DEST/venv/bin/pip" install -q --upgrade -r "$DEST/requirements.txt"

cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>$DEST/run.sh</string></array>
  <key>StartInterval</key><integer>259200</integer>
  <key>StandardOutPath</key><string>$DEST/crawler.log</string>
  <key>StandardErrorPath</key><string>$DEST/crawler.log</string>
</dict>
</plist>
EOF

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Installed. Log: $DEST/crawler.log"
echo "Run now:  launchctl kickstart gui/$(id -u)/$LABEL"
