#!/bin/bash
# What the Vintage Finder app runs when you click it: starts the finder in the background (no Terminal window)
# and opens its window. Clicking it again while it runs just opens the window again.
cd "$(dirname "$0")" || exit 1
LOG="$PWD/log.txt"
alert() {  # a Mac pop-up; falls back to the log when there's no screen (tests)
  osascript -e "display alert \"Vintage Finder\" message \"$(printf '%s' "$1" | tr '"\\' "''")\"" >/dev/null 2>&1 ||
    echo "ALERT: $1" >> "$LOG"
}

# Something missing or broken (e.g. Python was updated): run the visible setup in Terminal instead
if [ ! -x .venv/bin/python ] || ! .venv/bin/python -c "import vintage_finder.search_now, bs4, requests" 2>/dev/null; then
  if [ -z "$VF_NO_TERMINAL" ] && open -a Terminal "$PWD/run.command" 2>/dev/null; then exit 0; fi
  alert "Vintage Finder needs setting up again. Run the installer, or open run.command in the VintageFinder folder."
  exit 1
fi

# keep the log small
if [ -f "$LOG" ] && [ "$(wc -c < "$LOG")" -gt 2000000 ]; then tail -c 500000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"; fi
echo "=== started $(date) ===" >> "$LOG"
export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES no_proxy="127.0.0.1,localhost${no_proxy:+,$no_proxy}"
# Starts the finder; once it's up it carries on in the background and this returns 0.
# A non-zero exit means it couldn't start, so show why.
.venv/bin/python -m vintage_finder --background "$@" >> "$LOG" 2>&1 < /dev/null
code=$?
if [ "$code" -ne 0 ]; then
  alert "Vintage Finder couldn't start. The details are in log.txt in the VintageFinder folder (send it to Claude). Last lines: $(tail -n 3 "$LOG")"
  exit 1
fi
exit 0
