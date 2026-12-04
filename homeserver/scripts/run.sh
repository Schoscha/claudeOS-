#!/usr/bin/env bash
set -euo pipefail
# Lädt Export-Variablen (inkl. CENTRAL_GATEWAY_API_KEY) sauber ohne Ausgabe
if [ -f /home/sascha/.bashrc ]; then
  while IFS= read -r line; do
    eval "$line"
  done < <(grep -E '^export [A-Za-z_][A-Za-z0-9_]*=' /home/sascha/.bashrc || true)
fi
export CLAUDE_OS_PORT="${CLAUDE_OS_PORT:-8899}"
export PIPER_VOICE="${PIPER_VOICE:-de_DE-thorsten-high}"
exec /usr/bin/python3 /home/sascha/Projects/claude-os/src/server.py
