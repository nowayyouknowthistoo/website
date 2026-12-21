#!/bin/bash
# Installs Vintage Finder into ~/VintageFinder and makes a "Vintage Finder" app you can keep in the Dock.
# Run it from Terminal:  bash  (then drag this file in)  and press Enter.  Safe to run again to update:
# your saved searches, listings and ebay_keys.txt are kept.

SRC="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
DEST="${VF_HOME:-$HOME/VintageFinder}"
APPS="${VF_APPS:-/Applications}"
AGENTS="${VF_AGENTS:-$HOME/Library/LaunchAgents}"

say() { printf '%s\n' "$*"; }
finish() {
  say ""
  [ -t 0 ] && read -r -p "Press Enter to close this window. " _
  exit "$1"
}
fail() { say ""; say "STOPPED: $*"; finish 1; }

say "Installing Vintage Finder..."
[ -n "$SRC" ] && [ -f "$SRC/app/vintage_finder/__main__.py" ] ||
  fail "Can't read the app files next to this installer. Unzip VintageFinder.zip, move the 'Vintage Finder Download'
folder into your home folder (Shift+Cmd+H in Finder), then run the installer from inside it. (macOS stops Terminal
reading the Desktop, Documents and Downloads folders.)"

# 1. Python 3.10 or newer
PY=""
for c in python3 /usr/local/bin/python3 /opt/homebrew/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3; do
  p="$(command -v "$c" 2>/dev/null)" || continue
  if "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then PY="$p"; break; fi
done
[ -n "$PY" ] || fail "Python 3.10 or newer isn't installed. Get it from https://www.python.org/downloads/ and run this again."
say "  Python: $("$PY" --version 2>&1)"

# 2. Copy the app (keeping your data and eBay keys)
mkdir -p "$DEST" || fail "Couldn't create $DEST"
if [ "$SRC/app" != "$DEST" ]; then
  PRIVACY="macOS didn't let Terminal read the folder this installer is in (privacy protection on Desktop,
Documents and Downloads). Fix: in Finder press Shift+Cmd+H to open your home folder, drag the 'Vintage Finder Download'
folder into it, then run the installer again from there."
  # copy without macOS extra file info (quarantine/provenance tags), which can also make cp refuse
  copy() { if command -v ditto >/dev/null 2>&1; then ditto --norsrc --noextattr --noqtn --noacl "$1" "$2"; else cp -R "$1" "$2"; fi; }
  ls "$SRC/app" >/dev/null 2>&1 || fail "$PRIVACY"
  rm -rf "$DEST/vintage_finder.new"
  copy "$SRC/app/vintage_finder" "$DEST/vintage_finder.new" || fail "$PRIVACY"
  rm -rf "$DEST/vintage_finder" && mv "$DEST/vintage_finder.new" "$DEST/vintage_finder" || fail "Couldn't update $DEST"
  for f in requirements.txt run.command launch.sh icon.png; do
    copy "$SRC/app/$f" "$DEST/$f" || fail "$PRIVACY"
  done
  [ -f "$DEST/ebay_keys.txt" ] || copy "$SRC/app/ebay_keys.txt" "$DEST/ebay_keys.txt"
fi
find "$DEST/vintage_finder" -name "__pycache__" -type d -prune -exec rm -rf {} + 2>/dev/null
chmod +x "$DEST/run.command" "$DEST/launch.sh"
xattr -dr com.apple.quarantine "$DEST" 2>/dev/null
say "  Files: $DEST"

# 3. Python packages, in the app's own folder (.venv) so nothing else on the Mac changes
if [ ! -x "$DEST/.venv/bin/python" ] || ! "$DEST/.venv/bin/python" -c "import sys" 2>/dev/null; then
  rm -rf "$DEST/.venv"
  "$PY" -m venv "$DEST/.venv" || fail "Couldn't set up Python in $DEST/.venv"
fi
say "  Installing add-ons (first time takes about a minute)..."
"$DEST/.venv/bin/python" -m pip install --disable-pip-version-check -q --upgrade pip >/dev/null 2>&1
if ! "$DEST/.venv/bin/python" -m pip install --disable-pip-version-check -q -r "$DEST/requirements.txt"; then
  "$DEST/.venv/bin/python" -m pip install --disable-pip-version-check -q requests beautifulsoup4 ||
    fail "Couldn't download the add-ons. Check the internet connection and run this again."
  say "  Warning: the curl_cffi add-on didn't install, so Vinted and Depop may block searches."
fi
# Chrome: sites that block the quick way are opened in a real Chrome. Uses your Google Chrome (or Edge);
# without either, downloads Chrome for Testing for the app's own use (about 150 MB, first time only).
if ! "$DEST/.venv/bin/python" -c "import playwright" 2>/dev/null; then
  "$DEST/.venv/bin/python" -m pip install --disable-pip-version-check -q playwright ||
    say "  Warning: the Chrome helper didn't install, so sites that block the quick way will stay blocked."
fi
if [ -z "$VF_SKIP_CHROME" ] && "$DEST/.venv/bin/python" -c "import playwright" 2>/dev/null &&
   [ ! -d "/Applications/Google Chrome.app" ] && [ ! -d "$HOME/Applications/Google Chrome.app" ] &&
   [ ! -d "/Applications/Microsoft Edge.app" ]; then
  say "  Google Chrome isn't installed: getting a copy just for Vintage Finder (about 150 MB)..."
  "$DEST/.venv/bin/python" -m playwright install chromium >/dev/null 2>&1 ||
    say "  Warning: couldn't get Chrome. Install Google Chrome from google.com/chrome, then run this again."
fi
"$DEST/.venv/bin/python" -c "import sys; sys.path.insert(0, '$DEST'); import vintage_finder.search_now, vintage_finder.server" ||
  fail "The app didn't start a self-check. Copy the error above to Claude."

# 4. The app: a small bundle that runs launch.sh (the finder in the background, its window in front)
[ -w "$APPS" ] || APPS="$HOME/Applications"
mkdir -p "$APPS" || fail "Couldn't create $APPS"
APP="$APPS/Vintage Finder.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources" || fail "Couldn't create $APP"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Vintage Finder</string>
  <key>CFBundleDisplayName</key><string>Vintage Finder</string>
  <key>CFBundleIdentifier</key><string>local.vintagefinder.app</string>
  <key>CFBundleVersion</key><string>1.0</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>VintageFinder</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>LSMinimumSystemVersion</key><string>10.13</string>
</dict>
</plist>
PLIST
cat > "$APP/Contents/MacOS/VintageFinder" <<LAUNCH
#!/bin/bash
exec "$DEST/launch.sh"
LAUNCH
chmod +x "$APP/Contents/MacOS/VintageFinder"
# Icon (needs the Mac's own sips and iconutil; the app works without it)
if command -v iconutil >/dev/null 2>&1 && command -v sips >/dev/null 2>&1; then
  SET="$(mktemp -d)/AppIcon.iconset"; mkdir -p "$SET"
  for s in 16 32 128 256 512; do
    sips -z $s $s "$DEST/icon.png" --out "$SET/icon_${s}x${s}.png" >/dev/null 2>&1
    sips -z $((s * 2)) $((s * 2)) "$DEST/icon.png" --out "$SET/icon_${s}x${s}@2x.png" >/dev/null 2>&1
  done
  iconutil -c icns "$SET" -o "$APP/Contents/Resources/AppIcon.icns" 2>/dev/null
  rm -rf "$(dirname "$SET")"
fi
touch "$APP"
say "  App: $APP"

# 5. No starting at login any more: Vintage Finder only searches when you press Search.
#    Remove the login item older versions added, and stop an older copy that's still searching in the background.
AGENT="$AGENTS/local.vintagefinder.plist"
if [ -f "$AGENT" ]; then
  launchctl unload "$AGENT" >/dev/null 2>&1
  rm -f "$AGENT" && say "  Removed the old start-at-login item (it no longer runs in the background)"
fi
curl -s -m 3 -X POST -H "Content-Type: application/json" -d "{}" http://127.0.0.1:8765/api/quit >/dev/null 2>&1

say ""
say "Done! Vintage Finder is starting now: its window opens in a few seconds."
say "To keep it in your Dock: in the Finder window that opens, drag 'Vintage Finder' onto the Dock."
say "It only goes to the sites when you press Search, and Quit on its page stops it completely."
if [ -z "$VF_NO_LAUNCH" ]; then
  open -R "$APP" 2>/dev/null
  open "$APP" 2>/dev/null || "$DEST/launch.sh"
fi
finish 0
