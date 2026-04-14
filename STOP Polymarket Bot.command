#!/bin/bash
# Double-click this file to stop the Polymarket bot.

BOT_DIR="/Users/admin/polymarket_bot"
PID_FILE="$BOT_DIR/bot.pid"

if [ ! -f "$PID_FILE" ]; then
  echo ""
  echo "Bot is not running (no PID file found)."
  echo ""
  read -p "Press Enter to close..."
  exit 0
fi

PID=$(cat "$PID_FILE")
if kill -0 "$PID" 2>/dev/null; then
  kill "$PID"
  rm "$PID_FILE"
  echo ""
  echo "Polymarket Bot stopped (PID $PID)."
  echo ""
else
  rm "$PID_FILE"
  echo ""
  echo "Bot was not running (stale PID). Cleaned up."
  echo ""
fi

read -p "Press Enter to close..."
