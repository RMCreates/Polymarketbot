#!/bin/bash
# Push all local changes to GitHub
# Usage: bash scripts/push_updates.sh
cd ~/polymarket_bot
git add -A
git commit -m "auto: updates $(date '+%Y-%m-%d %H:%M')" 2>/dev/null || echo "Nothing to commit"
git push
echo "Pushed to GitHub at $(date)"
