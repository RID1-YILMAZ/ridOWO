import json
import secrets
import time
from datetime import datetime
from pathlib import Path

from flask import Blueprint, Response, jsonify, request, session

from utils.i18n import get_language
from website.state import (
    BRIDGE_FILE,
    _client_ip,
    _get_bot,
    _log_login,
    _login_required_api,
    _login_required_page,
    _read_json,
    _strip_html,
    _write_json,
    website_append,
    website_append_webhook,
)

bridge_bp = Blueprint("bridge", __name__)
_BRIDGE_STATE = {"online": False, "last_seen": 0, "channel_id": "", "source": ""}


def _load_or_create_bridge_key():
    d = _read_json(BRIDGE_FILE, {})
    if not isinstance(d, dict):
        d = {}
    key = str(d.get("key") or "")
    if len(key) < 24:
        key = secrets.token_hex(24)
        d["key"] = key
        _write_json(BRIDGE_FILE, d)
    return key


def _check_bridge_key():
    expected = _load_or_create_bridge_key()
    got = (request.headers.get("X-Bridge-Key") or "").strip()
    return bool(got and secrets.compare_digest(got, expected))


@bridge_bp.route("/api/bridge/info", methods=["GET"])
@_login_required_api
def api_bridge_info():
    key = _load_or_create_bridge_key()
    return jsonify({
        "ok": True,
        "bridge_key": key,
        "script_url": "/static/ridowo_bridge.user.js",
        "online": (time.time() - _BRIDGE_STATE["last_seen"]) < 30,
        "last_seen": _BRIDGE_STATE["last_seen"],
        "channel_id": _BRIDGE_STATE["channel_id"],
    })


@bridge_bp.route("/api/bridge/state", methods=["GET"])
def api_bridge_state():
    if not _check_bridge_key():
        return jsonify({"ok": False, "error": "Invalid bridge key"}), 403
    bot = _get_bot()
    st = getattr(getattr(bot, "ch", None), "command_handler_status", None) if bot else None
    return jsonify({
        "ok": True,
        "language": get_language(),
        "sleep": bool(getattr(st, "sleep", False)) if st else False,
        "pray_sleep": bool(getattr(st, "pray_sleep", False)) if st else False,
        "captcha": bool(getattr(st, "captcha", False)) if st else False,
        "channel_id": str(getattr(bot, "channel_id", 0)) if bot else "",
    })


@bridge_bp.route("/api/bridge/heartbeat", methods=["POST"])
def api_bridge_heartbeat():
    if not _check_bridge_key():
        return jsonify({"ok": False, "error": "Invalid bridge key"}), 403
    body = request.get_json(silent=True) or {}
    _BRIDGE_STATE["online"] = True
    _BRIDGE_STATE["last_seen"] = int(time.time())
    _BRIDGE_STATE["channel_id"] = str(body.get("channel_id") or "")
    _BRIDGE_STATE["source"] = str(body.get("source") or "browser")
    log_msg = str(body.get("log") or "").strip()
    if log_msg:
        website_append(f"[{datetime.now().strftime('%H:%M:%S')}] [Bridge] {_strip_html(log_msg)[:200]}")
    if body.get("captcha"):
        bot = _get_bot()
        st = getattr(getattr(bot, "ch", None), "command_handler_status", None) if bot else None
        if st:
            st.captcha = True
        website_append_webhook({
            "embeds": [{
                "title": "⚠️ Captcha (Browser Bridge)",
                "description": "Tarayıcı oturumunda captcha algılandı.",
                "color": 0xEF4444,
            }]
        })
    bot = _get_bot()
    st = getattr(getattr(bot, "ch", None), "command_handler_status", None) if bot else None
    return jsonify({
        "ok": True,
        "state": {
            "sleep": bool(getattr(st, "sleep", False)) if st else False,
            "pray_sleep": bool(getattr(st, "pray_sleep", False)) if st else False,
            "captcha": bool(getattr(st, "captcha", False)) if st else False,
            "language": get_language(),
        },
    })


@bridge_bp.route("/bridge/install.user.js")
@_login_required_page
def bridge_install_script():
    key = _load_or_create_bridge_key()
    base = (request.host_url or "http://127.0.0.1:1200").rstrip("/")
    lang = get_language() if get_language() in ("tr", "en") else "tr"
    js_path = Path("website/static/ridowo_bridge.user.js")
    if not js_path.is_file():
        return Response("// ridowo_bridge.user.js not found", status=404, mimetype="application/javascript")
    code = js_path.read_text(encoding="utf-8")
    code = code.replace('const DEFAULT_PANEL = "";', f'const DEFAULT_PANEL = {json.dumps(base)};', 1)
    code = code.replace('const DEFAULT_KEY = "";', f'const DEFAULT_KEY = {json.dumps(key)};', 1)
    code = code.replace('const DEFAULT_LANG = "tr";', f'const DEFAULT_LANG = {json.dumps(lang)};', 1)
    return Response(code, mimetype="application/javascript; charset=utf-8")


@bridge_bp.route("/api/bridge/session", methods=["POST"])
def api_bridge_session():
    if not _check_bridge_key():
        return jsonify({"ok": False, "error": "Invalid bridge key"}), 403
    body = request.get_json(silent=True) or {}
    name = str(body.get("username") or "").strip()[:32]
    if not name:
        bot = _get_bot()
        name = (getattr(bot, "username", None) or getattr(getattr(bot, "user", None), "name", None) or "browser").strip()
    session["user"] = name
    session["bridge_auth"] = True
    _log_login(name, True, _client_ip())
    return jsonify({"ok": True, "username": name, "redirect": "/"})
