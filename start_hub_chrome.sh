#!/bin/bash
# Opens one Chrome window for the Restaurant Hub collectors.
# Log in to HungerStation / Ninja / Jahez (and Keeta) here ONCE and keep this window open.
# Collectors attach to it, so restarting a collector never logs you out.
PROFILE="$HOME/chrome-hub-profile"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

if curl -s http://127.0.0.1:9222/json/version >/dev/null; then
  echo "Hub Chrome is already running."
  exit 0
fi
"$CHROME" --remote-debugging-port=9222 --user-data-dir="$PROFILE" \
  --no-first-run --no-default-browser-check \
  "https://partner-app.hungerstation.com/" \
  "https://restaurant-portal.ananinja.com/restaurants/orders_receiving" \
  "https://restaurant-portal.jahez.net/orders-remote/history" >/dev/null 2>&1 &
echo "Hub Chrome started. Log in to each portal tab once, then start the collectors."