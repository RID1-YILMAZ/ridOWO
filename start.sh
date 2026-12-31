#!/usr/bin/env bash
set -euo pipefail
RED='\033[0;31m'; GOLD='\033[1;33m'; GREEN='\033[0;32m'; NC='\033[0m'

command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock || true

CFG="$(python3 -c "import json; w=json.load(open('config/global_settings.json',encoding='utf-8')).get('website',{}); print(w.get('port',1200), int(w.get('enableTunnel',True)), int(w.get('enabled',True)))" 2>/dev/null || echo '1200 1 1')"
read -r PORT ENABLE_TUNNEL WEB_ENABLED <<< "$CFG"
CF_PID=""; LOG_FILE="./cloudflared.log"

cleanup() {
    [ -n "$CF_PID" ] && kill "$CF_PID" "$RELAY_PID" 2>/dev/null || true
    rm -f "$LOG_FILE"
    command -v termux-wake-unlock >/dev/null 2>&1 && termux-wake-unlock || true
}
trap cleanup EXIT INT TERM

if [ "$WEB_ENABLED" = "1" ] && [ "$ENABLE_TUNNEL" = "1" ]; then
    # --- RIDOWO_RELAY ---
RELAY_PID=""
if [ -f "utils/relay_client.py" ]; then
    python3 utils/relay_client.py > ./relay.log 2>&1 &
    RELAY_PID=$!
    echo -e "${GOLD}[ridOWO]${NC} Relay Panel: https://ridowo.tasarliyo.com.tr"
fi

        CF_PID=$!
        echo -e "${RED}[ridOWO]${NC} ${GOLD}Cloudflare Tunnel (port: ${PORT})...${NC}"
        for _ in $(seq 1 20); do
            URL="$(grep -oE 'https://[a-zA-Z0-9-]+\.trycloudflare\.com' "$LOG_FILE" | head -n 1 || true)"
            if [ -n "$URL" ]; then echo -e "${GREEN}[ridOWO] Panel URL:${NC} ${GOLD}$URL${NC}"; break; fi
            sleep 1
        done
    else
        echo -e "${GOLD}[ridOWO]${NC} cloudflared not found (local: http://127.0.0.1:${PORT})"
    fi
elif [ "$WEB_ENABLED" = "1" ]; then
    echo -e "${RED}[ridOWO]${NC} ${GOLD}Web panel (local only): http://127.0.0.1:${PORT}${NC}"
fi

echo -e "${RED}[ridOWO]${NC} ${GOLD}Starting ridOWO...${NC}"
python3 rid.py
