import asyncio
import base64
import json
import os
import secrets
import sys
import aiohttp
from utils.constants import DEFAULT_PANEL_URL, DEFAULT_RELAY_WS_URL

CONF_FILE = os.path.join("utils", "data", "relay.json")

def load_or_create_conf():
    os.makedirs(os.path.dirname(CONF_FILE), exist_ok=True)
    if os.path.isfile(CONF_FILE):
        with open(CONF_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {}
    if not data.get("device_key") or len(data["device_key"]) < 16:
        data["device_key"] = secrets.token_hex(24)
    data.setdefault("relay_url", DEFAULT_RELAY_WS_URL)
    data.setdefault("username", "")
    data.setdefault("local_port", 1200)
    with open(CONF_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return data

async def forward_local(session, port, msg):
    method = msg.get("method", "GET")
    path = msg.get("path", "/")
    if path.startswith("/api/logs/stream"):
        return {
            "id": msg["id"],
            "status": 501,
            "headers": {"Content-Type": "text/plain; charset=utf-8"},
            "body_b64": base64.b64encode(b"SSE disabled over relay; polling active").decode("ascii"),
        }
    headers = {
        k: v for k, v in (msg.get("headers") or {}).items()
        if k.lower() not in ("host", "content-length", "accept-encoding")
    }
    body = base64.b64decode(msg.get("body_b64") or "")
    url = f"http://127.0.0.1:{port}{path}"
    try:
        async with session.request(method, url, headers=headers, data=body or None, allow_redirects=False) as resp:
            raw = await resp.read()
            out_headers = {}
            for k, v in resp.headers.items():
                lk = k.lower()
                if lk in ("transfer-encoding", "content-encoding", "content-length"):
                    continue
                out_headers[k] = v
            return {
                "id": msg["id"],
                "status": resp.status,
                "headers": out_headers,
                "body_b64": base64.b64encode(raw).decode("ascii"),
            }
    except Exception as e:
        return {
            "id": msg["id"],
            "status": 502,
            "headers": {"Content-Type": "text/plain; charset=utf-8"},
            "body_b64": base64.b64encode(f"Local Flask hatasi: {e}".encode("utf-8")).decode("ascii"),
        }

async def _handle_frame(ws, http_sess, port, msg, send_lock):
    res = await forward_local(http_sess, port, msg)
    async with send_lock:
        await ws.send_json(res)

async def run_relay():
    cfg = load_or_create_conf()
    if len(sys.argv) > 1 and sys.argv[1].strip():
        cfg["username"] = sys.argv[1].strip().lower()
        with open(CONF_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    if not cfg.get("username"):
        print("[ridOWO Relay] Kullanici adi ayarlanmamis. Web panel -> Hesap -> Relay Ayarlari uzerinden girin.", flush=True)
        while not cfg.get("username"):
            await asyncio.sleep(5)
            cfg = load_or_create_conf()
    print(f"[ridOWO Relay] Kullanici: {cfg['username']} -> {DEFAULT_PANEL_URL}", flush=True)

    delay = 3
    send_lock = asyncio.Lock()
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25)) as http_sess:
        while True:
            try:
                cfg = load_or_create_conf()
                ws_url = f"{cfg['relay_url']}?user={cfg['username']}&key={cfg['device_key']}"
                port = int(cfg.get("local_port", 1200))
                headers = {"X-Device-Key": cfg["device_key"]}
                async with http_sess.ws_connect(ws_url, headers=headers, heartbeat=25) as ws:
                    delay = 3
                    print("[ridOWO Relay] Baglandi!", flush=True)
                    async for frame in ws:
                        if frame.type == aiohttp.WSMsgType.TEXT:
                            msg = json.loads(frame.data)
                            asyncio.create_task(_handle_frame(ws, http_sess, port, msg, send_lock))
            except Exception as e:
                print(f"[ridOWO Relay] Baglanti koptu ({e}), {delay} sn sonra tekrar...", flush=True)
                await asyncio.sleep(delay)
                delay = min(delay * 2, 30)

if __name__ == "__main__":
    asyncio.run(run_relay())
