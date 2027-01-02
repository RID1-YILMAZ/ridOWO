#!/usr/bin/env bash
RED='\033[1;31m'; GOLD='\033[1;33m'; NC='\033[0m'
RELAY_PID=""
CF_PID=""

cleanup() {
    echo -e "\n${RED}[ridOWO]${NC} Kapatiliyor..."
    [ -n "$RELAY_PID" ] && kill "$RELAY_PID" 2>/dev/null
    [ -n "$CF_PID" ] && kill "$CF_PID" 2>/dev/null
    command -v termux-wake-unlock >/dev/null 2>&1 && termux-wake-unlock 2>/dev/null
    exit 0
}
trap cleanup INT TERM EXIT

command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock 2>/dev/null

PORT=$(python3 -c "import json; d=json.load(open('config/global_settings.json')); print(d.get('website',{}).get('port',1200))" 2>/dev/null || echo 1200)
WEB_ON=$(python3 -c "import json; d=json.load(open('config/global_settings.json')); print('1' if d.get('website',{}).get('enabled',True) else '0')" 2>/dev/null || echo 1)
TUNNEL_ON=$(python3 -c "import json; d=json.load(open('config/global_settings.json')); print('1' if d.get('website',{}).get('enableTunnel',False) else '0')" 2>/dev/null || echo 0)

if [ "$WEB_ON" = "1" ]; then
    echo -e "${GOLD}[ridOWO]${NC} Yerel Panel: http://127.0.0.1:${PORT}"
    if [ "$TUNNEL_ON" = "1" ] && command -v cloudflared >/dev/null 2>&1; then
        cloudflared tunnel --url "http://127.0.0.1:${PORT}" > ./cloudflared.log 2>&1 &
        CF_PID=$!
        echo -e "${GOLD}[ridOWO]${NC} Cloudflared Tunnel baslatildi (.web ile URL'yi gorebilirsin)"
    fi
    if [ -f "utils/relay_client.py" ]; then
        python3 utils/relay_client.py > ./relay.log 2>&1 &
        RELAY_PID=$!
        echo -e "${GOLD}[ridOWO]${NC} Uzak Panel:  https://ridowo.tasarliyo.com.tr"
    fi
fi

echo -e "${RED}[ridOWO]${NC} Bot baslatiliyor..."
python3 rid.py
