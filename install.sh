#!/usr/bin/env bash
set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${RED}"
echo "      _     _  ___  __      _____  "
echo " _ __(_) __| |/ _ \ \ \    / / _ \ "
echo "| '__| |/ _\` | | | | \ \/\/ / | | |"
echo "| |  | | (_| | |_| |  \_/\_/| |_| |"
echo "|_|  |_|\__,_|\___/          \___/ "
echo -e "${NC}"
echo -e "${RED}  ridOWO Kurulumu — Linux & Termux${NC}"
echo ""

IS_TERMUX=false
if [ -n "${TERMUX_VERSION:-}" ] || [ -d "/data/data/com.termux" ]; then
    IS_TERMUX=true
fi

if [ "$IS_TERMUX" = true ]; then
    echo -e "${RED}[*] Termux algılandı — paketler kuruluyor...${NC}"
    pkg update -y && pkg upgrade -y
    pkg install -y python git termux-api cloudflared || pkg install -y python git termux-api
    termux-setup-storage || true
    INSTALL_DIR="$HOME/storage/downloads/ridOWO"
else
    command -v git >/dev/null 2>&1 || { echo -e "${RED}[!] git kurulu değil.${NC}"; exit 1; }
    command -v python3 >/dev/null 2>&1 || command -v python >/dev/null 2>&1 || { echo -e "${RED}[!] python3 kurulu değil.${NC}"; exit 1; }
    INSTALL_DIR="$HOME/ridOWO"
fi

PYTHON="python3"
command -v python3 >/dev/null 2>&1 || PYTHON="python"

if [ -d "$INSTALL_DIR" ]; then
    echo -e "${YELLOW}[!] '$INSTALL_DIR' zaten var.${NC}"
    read -rp "    Silip yeniden klonlansın mı? [y/N]: " CONFIRM
    if [[ "${CONFIRM:-N}" =~ ^[Yy]$ ]]; then
        rm -rf "$INSTALL_DIR"
    fi
fi

if [ ! -d "$INSTALL_DIR" ]; then
    git clone https://github.com/RID1-YILMAZ/ridOWO.git "$INSTALL_DIR"
fi

cd "$INSTALL_DIR"

if [ "$IS_TERMUX" = false ]; then
    [ -d "venv" ] || "$PYTHON" -m venv venv
    . venv/bin/activate
fi

[ -f "requirements.txt" ] && "$PYTHON" -m pip install -r requirements.txt
"$PYTHON" setup.py

if [ -f "start.sh" ]; then
    chmod +x start.sh
    echo -e "${GREEN}[✓] Kurulum tamam!${NC} Sonraki açılış: cd ${INSTALL_DIR} && bash start.sh"
    bash start.sh
else
    echo -e "${GREEN}[✓] Kurulum tamam!${NC} Sonraki açılış: cd ${INSTALL_DIR} && ${PYTHON} rid.py"
    "$PYTHON" rid.py
fi
