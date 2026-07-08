#!/bin/zsh
# Start the full Ava stack: Ollama -> memory proxy -> Open-LLM-VTuber (avatar + voice).
# Everything runs locally. Ctrl-C stops the proxy and OLV (Ollama keeps running as a brew service).
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

if ! curl -s -m 2 http://localhost:11434/api/version > /dev/null; then
  echo "Starting Ollama service..."
  brew services start ollama
  sleep 3
fi

echo "Starting Ava memory proxy on :8100 ..."
(cd "$ROOT" && uv run uvicorn ava.proxy:app --host 127.0.0.1 --port 8100 --log-level warning) &
PROXY_PID=$!

echo "Starting Open-LLM-VTuber on :12393 ..."
(cd "$ROOT/Open-LLM-VTuber" && uv run run_server.py) &
OLV_PID=$!

trap "kill $PROXY_PID $OLV_PID 2>/dev/null" EXIT
sleep 6
open http://localhost:12393
echo "Ava is up. Web UI: http://localhost:12393  (enable Pet Mode in settings for the corner avatar)"
wait
