#!/usr/bin/env bash
set -euo pipefail

# Portu config/global_settings.json'dan oku (yoksa 1200)
PORT="$(python3 - << 'PY'
import json
try:
    with open("config/global_settings.json", "r", encoding="utf-8") as f:
        print(json.load(f).get("website", {}).get("port", 1200))
except Exception:
    print(1200)
PY
)"

CF_PID=""
cleanup() {
    if [ -n "$CF_PID" ] && kill -0 "$CF_PID" 2>/dev/null; then
        kill "$CF_PID" 2>/dev/null || true
    fi
    rm -f "./cloudflared.log"
}
trap cleanup EXIT INT TERM

if command -v cloudflared >/dev/null 2>&1; then
    LOG_FILE="./cloudflared.log"
    rm -f "$LOG_FILE"
    cloudflared tunnel --url "http://127.0.0.1:${PORT}" > "$LOG_FILE" 2>&1 &
    CF_PID=$!
    echo "[ridOWO] Cloudflare tüneli başlatılıyor (port: ${PORT})..."
    for _ in $(seq 1 20); do
        URL="$(grep -oE 'https://[a-zA-Z0-9-]+\.trycloudflare\.com' "$LOG_FILE" | head -n 1 || true)"
        if [ -n "$URL" ]; then
            echo "[ridOWO] Panel URL: $URL"
            break
        fi
        sleep 1
    done
else
    echo "[ridOWO] cloudflared kurulu değil (sadece local: http://127.0.0.1:${PORT})"
    echo "[ridOWO] Kurmak için: pkg install -y cloudflared"
fi

echo "[ridOWO] Bot başlatılıyor..."
python3 uwu.py
