import asyncio
import itertools
import json
import os
import queue
import re
import sqlite3
import time
from datetime import datetime
from pathlib import Path

from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.i18n import get_language
from website.state import (
    _AUTO_SLEEP_STATE,
    _LOG_SUB_LOCK,
    _LOG_SUBSCRIBERS,
    DB_FILE,
    EVENTSEARCH_FILE,
    GLOBAL_SETTINGS_FILE,
    LONER_FILE,
    NICKSEARCH_FILE,
    PRAYCOUNT_FILE,
    PRAYLOG_FILE,
    RSEARCH_FILE,
    SAVED_CHANNELS_FILE,
    SETTINGS_FILE,
    SLEEP_SCHED_FILE,
    _extract_unicode_emojis,
    _get_bot,
    _get_chat_cog,
    _login_required_api,
    _login_required_page,
    _parse_event_end_time,
    _read_json,
    _reload_global_settings_in_memory,
    _reload_settings_in_memory,
    _resolve_discord_channel_name,
    _resolve_discord_user_name,
    _strip_html,
    _write_json,
    app,
    bot_clients,
    website_logs,
    website_webhooks,
)

bot_bp = Blueprint("bot", __name__)


def _parse_cfg_value(raw):
    if not isinstance(raw, str):
        return raw
    s = raw.strip()
    low = s.lower()
    if low in ("true", "on", "ac", "aç", "aktif"):
        return True
    if low in ("false", "off", "kapat", "dur", "pasif"):
        return False
    if (s.startswith("[") and s.endswith("]")) or (s.startswith("{") and s.endswith("}")):
        return json.loads(s)
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    return raw


def _flatten_cfg(obj, prefix=""):
    items = []
    for k, v in obj.items():
        path = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            items.extend(_flatten_cfg(v, path))
        else:
            items.append({"key": path, "value": v, "type": type(v).__name__})
    return items


def _load_channels_store():
    d = _read_json(SAVED_CHANNELS_FILE, {"saved": [], "recent": []})
    if not isinstance(d, dict):
        d = {"saved": [], "recent": []}
    d.setdefault("saved", [])
    d.setdefault("recent", [])
    return d


# ---------- Pages ----------
@bot_bp.route("/")
@_login_required_page
def dashboard_page():
    return render_template("dashboard.html", active="dashboard")


@bot_bp.route("/alerts")
@_login_required_page
def alerts_page():
    return render_template("alerts.html", active="alerts")


@bot_bp.route("/channels")
@_login_required_page
def channels_page():
    return render_template("channels.html", active="channels")


@bot_bp.route("/pray")
@_login_required_page
def pray_page():
    return render_template("pray.html", active="pray")


@bot_bp.route("/config")
@_login_required_page
def config_page():
    return render_template("config.html", active="config")


@bot_bp.route("/logs")
@_login_required_page
def logs_page():
    return render_template("logs.html", active="logs")


@bot_bp.route("/account")
@_login_required_page
def account_page():
    return render_template("account.html", active="account")


# ---------- API: Status & Control ----------
@bot_bp.route("/api/status")
@_login_required_api
def api_status():
    bot = _get_bot()
    cog = _get_chat_cog()
    cfg = _read_json(SETTINGS_FILE, {})
    cmds = cfg.get("commands", {})
    loner = _read_json(LONER_FILE, {"enabled": True, "allow_ids": []})
    es = _read_json(EVENTSEARCH_FILE, {"emojis": [], "expires_at": None})
    ns = _read_json(NICKSEARCH_FILE, {"names": []})
    rs = _read_json(RSEARCH_FILE, {"terms": [], "must_contain": []})
    pc_counts = _read_json(PRAYCOUNT_FILE, {})

    online = bot is not None
    st = getattr(getattr(bot, "ch", None), "command_handler_status", None) if bot else None

    expires_str = None
    if es.get("expires_at"):
        expires_str = datetime.fromtimestamp(float(es["expires_at"])).strftime("%H:%M")

    pray_ch_id = cmds.get("curse", {}).get("customChannel", {}).get("channelId") or cmds.get("pray", {}).get("customChannel", {}).get("channelId") or 0
    pray_uid = (cmds.get("curse", {}).get("userid") or cmds.get("pray", {}).get("userid") or [""])[0]

    return jsonify({
        "ok": True,
        "language": get_language(),
        "bots": [
            {
                "idx": i,
                "name": getattr(b, "username", None) or getattr(getattr(b, "user", None), "name", None) or f"Bot #{i+1}",
                "sleep": bool(getattr(getattr(getattr(b, "ch", None), "command_handler_status", None), "sleep", False)),
                "captcha": bool(getattr(getattr(getattr(b, "ch", None), "command_handler_status", None), "captcha", False)),
            }
            for i, b in enumerate(bot_clients)
        ],
        "active_bot_idx": bot_clients.index(bot) if bot in bot_clients else 0,
        "online": online,
        "username": getattr(bot, "username", None) or (getattr(getattr(bot, "user", None), "name", None) if bot else None) or "Bağlı değil",
        "channel_id": str(getattr(bot, "channel_id", 0)) if bot else "0",
        "channel_name": _resolve_discord_channel_name(getattr(bot, "channel_id", 0)) if bot else "",
        "sleep": bool(getattr(st, "sleep", False)) if st else False,
        "pray_sleep": bool(getattr(st, "pray_sleep", False)) if st else False,
        "captcha": bool(getattr(st, "captcha", False)) if st else False,
        "captcha_url": "https://owobot.com/captcha",
        "loner": {
            "enabled": bool(cog.loner_enabled) if cog and hasattr(cog, "loner_enabled") else bool(loner.get("enabled", True)),
            "allow_ids": sorted(list(cog.loner_allow_ids)) if cog and hasattr(cog, "loner_allow_ids") else loner.get("allow_ids", []),
        },
        "eventsearch": {
            "emojis": cog.eventsearch_emojis if cog and hasattr(cog, "eventsearch_emojis") else es.get("emojis", []),
            "expires_at": es.get("expires_at"),
            "expires_str": expires_str,
        },
        "nicksearch": {
            "names": cog.nicksearch_names if cog and hasattr(cog, "nicksearch_names") else ns.get("names", []),
        },
        "rsearch": {
            "terms": cog.rsearch_terms if cog and hasattr(cog, "rsearch_terms") else rs.get("terms", []),
            "must_contain": cog.rsearch_must_contain if cog and hasattr(cog, "rsearch_must_contain") else rs.get("must_contain", []),
        },
        "streak_notify": bool(cmds.get("battle", {}).get("notifyStreakLoss", True)),
        "pray": {
            "enabled": bool(cmds.get("pray", {}).get("enabled", False)),
            "curse_enabled": bool(cmds.get("curse", {}).get("enabled", False)),
            "channel_id": str(pray_ch_id),
            "channel_enabled": bool(cmds.get("curse", {}).get("customChannel", {}).get("enabled") or cmds.get("pray", {}).get("customChannel", {}).get("enabled")),
            "user_id": str(pray_uid),
            "count_enabled": bool(cmds.get("pray", {}).get("count") or cmds.get("curse", {}).get("count")),
            "counts": pc_counts,
            "channel_name": _resolve_discord_channel_name(pray_ch_id),
            "user_name": _resolve_discord_user_name(pray_uid),
            "count_names": {str(k): _resolve_discord_channel_name(k) for k in (pc_counts or {}).keys()},
        },
        "huntbot_cash": cmds.get("autoHuntBot", {}).get("cashToSpend", 0),
    })


@bot_bp.route("/api/control", methods=["POST"])
@_login_required_api
def api_control():
    bot = _get_bot()
    if not bot:
        return jsonify({"ok": False, "error": "Aktif bot bulunamadı."}), 400
    body = request.get_json(silent=True) or {}
    action = body.get("action")
    st = bot.ch.command_handler_status

    if action == "main_toggle":
        st.sleep = not st.sleep
        return jsonify({"ok": True, "sleep": st.sleep})
    if action == "pray_toggle":
        st.pray_sleep = not st.pray_sleep
        return jsonify({"ok": True, "pray_sleep": st.pray_sleep})
    if action == "captcha_unlock":
        st.captcha = False
        return jsonify({"ok": True, "captcha": False})
    if action == "switch_channel":
        cid = str(body.get("channel_id", "")).strip()
        if not cid.isdigit():
            return jsonify({"ok": False, "error": "Geçersiz kanal ID."}), 400
        cog = _get_chat_cog()
        if cog and hasattr(bot, "loop"):
            asyncio.run_coroutine_threadsafe(cog._switch_to_channel_id(int(cid), source="web"), bot.loop)
            return jsonify({"ok": True, "message": f"Kanal geçişi başlatıldı: {cid}"})
        return jsonify({"ok": False, "error": "Chat modülü bulunamadı."}), 400

    return jsonify({"ok": False, "error": "Bilinmeyen işlem."}), 400


@bot_bp.route("/api/bots/select", methods=["POST"])
@_login_required_api
def api_bots_select():
    body = request.get_json(silent=True) or {}
    try:
        idx = int(body.get("idx", 0))
    except Exception:
        return jsonify({"ok": False, "error": "Invalid bot index"}), 400
    if not (0 <= idx < len(bot_clients)):
        return jsonify({"ok": False, "error": "Bot not found"}), 404
    session["bot_idx"] = idx
    return jsonify({"ok": True, "active_bot_idx": idx})


@bot_bp.route("/api/bots/control_all", methods=["POST"])
@_login_required_api
def api_bots_control_all():
    if not bot_clients:
        return jsonify({"ok": False, "error": "Aktif bot bulunamadı."}), 400
    body = request.get_json(silent=True) or {}
    action = str(body.get("action", "")).strip()
    if action not in ("sleep_all", "wake_all"):
        return jsonify({"ok": False, "error": "Geçersiz işlem."}), 400
    sleep_val = action == "sleep_all"
    updated = 0
    for b in bot_clients:
        st = getattr(getattr(b, "ch", None), "command_handler_status", None)
        if st:
            st.sleep = sleep_val
            updated += 1
    return jsonify({"ok": True, "sleep": sleep_val, "updated": updated})


# ---------- API: Alerts ----------
@bot_bp.route("/api/alerts/loner", methods=["POST"])
@_login_required_api
def api_loner():
    body = request.get_json(silent=True) or {}
    data = _read_json(LONER_FILE, {"enabled": True, "allow_ids": []})
    allow = {int(x) for x in data.get("allow_ids", []) if str(x).isdigit()}
    enabled = bool(data.get("enabled", True))
    action = body.get("action")

    if action == "toggle":
        enabled = not enabled
    elif action == "set":
        enabled = bool(body.get("enabled", enabled))
    elif action == "allow":
        uid = str(body.get("user_id", "")).strip()
        if not uid.isdigit():
            return jsonify({"ok": False, "error": "Geçersiz kullanıcı ID."}), 400
        allow.add(int(uid))
    elif action == "unallow":
        uid = str(body.get("user_id", "")).strip()
        if uid.isdigit():
            allow.discard(int(uid))

    _write_json(LONER_FILE, {"enabled": enabled, "allow_ids": sorted(allow)})
    cog = _get_chat_cog()
    if cog:
        cog.loner_enabled = enabled
        cog.loner_allow_ids = allow
    return jsonify({"ok": True, "enabled": enabled, "allow_ids": sorted(allow)})


@bot_bp.route("/api/alerts/eventsearch", methods=["POST"])
@_login_required_api
def api_eventsearch():
    body = request.get_json(silent=True) or {}
    action = body.get("action", "set")
    cog = _get_chat_cog()

    if action == "clear":
        _write_json(EVENTSEARCH_FILE, {"emojis": [], "expires_at": None})
        if cog:
            cog.eventsearch_emojis = []
            cog.eventsearch_expires_at = None
        return jsonify({"ok": True, "emojis": [], "expires_str": None})

    text = str(body.get("text", "")).strip()
    emojis = _extract_unicode_emojis(text)
    if not emojis:
        return jsonify({"ok": False, "error": "Mesajda aranabilir Unicode emoji bulunamadı."}), 400
    exp = _parse_event_end_time(text)
    _write_json(EVENTSEARCH_FILE, {"emojis": emojis, "expires_at": exp})
    if cog:
        cog.eventsearch_emojis = emojis
        cog.eventsearch_expires_at = exp
    return jsonify({
        "ok": True,
        "emojis": emojis,
        "expires_str": datetime.fromtimestamp(exp).strftime("%H:%M") if exp else None,
    })


@bot_bp.route("/api/alerts/nicksearch", methods=["POST"])
@_login_required_api
def api_nicksearch():
    body = request.get_json(silent=True) or {}
    data = _read_json(NICKSEARCH_FILE, {"names": []})
    names = [str(x).strip() for x in data.get("names", []) if str(x).strip()]
    action = body.get("action")
    val = str(body.get("name", "")).strip()

    if action == "add" and val:
        if val.lower() not in {n.lower() for n in names}:
            names.append(val)
    elif action == "remove" and val:
        names = [n for n in names if n.lower() != val.lower()]
    elif action == "clear":
        names = []

    _write_json(NICKSEARCH_FILE, {"names": names})
    cog = _get_chat_cog()
    if cog:
        cog.nicksearch_names = names
    return jsonify({"ok": True, "names": names})


@bot_bp.route("/api/alerts/rsearch", methods=["POST"])
@_login_required_api
def api_rsearch():
    body = request.get_json(silent=True) or {}
    action = body.get("action", "set")
    if action == "clear":
        terms, must = [], []
    else:
        raw_terms = body.get("terms", "")
        raw_must = body.get("must_contain", "")
        terms = [t.strip() for t in re.split(r"[,;\s]+", str(raw_terms)) if t.strip()]
        must = [m.strip() for m in re.split(r"[,;\s]+", str(raw_must)) if m.strip()]
    _write_json(RSEARCH_FILE, {"terms": terms, "must_contain": must})
    cog = _get_chat_cog()
    if cog:
        cog.rsearch_terms = terms
        cog.rsearch_must_contain = must
    return jsonify({"ok": True, "terms": terms, "must_contain": must})


@bot_bp.route("/api/alerts/streak", methods=["POST"])
@_login_required_api
def api_streak():
    cfg = _read_json(SETTINGS_FILE, {})
    cur = bool(cfg.get("commands", {}).get("battle", {}).get("notifyStreakLoss", True))
    new_val = not cur
    cfg.setdefault("commands", {}).setdefault("battle", {})["notifyStreakLoss"] = new_val
    _write_json(SETTINGS_FILE, cfg)
    _reload_settings_in_memory()
    return jsonify({"ok": True, "enabled": new_val})


# ---------- API: Pray/Curse ----------
@bot_bp.route("/api/pray/history", methods=["GET"])
@_login_required_api
def api_pray_history():
    it = _read_json(PRAYLOG_FILE, [])
    return jsonify({"ok": True, "items": list(reversed(it[-500:])) if isinstance(it, list) else []})


@bot_bp.route("/api/pray", methods=["POST"])
@_login_required_api
def api_pray():
    body = request.get_json(silent=True) or {}
    action = body.get("action")
    cfg = _read_json(SETTINGS_FILE, {})

    if action == "save_target":
        uid = str(body.get("user_id", "")).strip().strip("<@!>")
        cid = str(body.get("channel_id", "")).strip()
        ch_enabled = bool(body.get("channel_enabled", True))
        if uid and not uid.isdigit():
            return jsonify({"ok": False, "error": "Geçersiz kullanıcı ID."}), 400
        if ch_enabled and (not cid.isdigit()):
            return jsonify({"ok": False, "error": "Geçersiz kanal ID."}), 400
        for name in ("pray", "curse"):
            c = cfg.setdefault("commands", {}).setdefault(name, {})
            if uid:
                c["userid"] = [int(uid)]
            c.setdefault("customChannel", {})
            c["customChannel"]["enabled"] = ch_enabled
            c["customChannel"]["channelId"] = int(cid) if (ch_enabled and cid.isdigit()) else 0
        _write_json(SETTINGS_FILE, cfg)
        _reload_settings_in_memory()
        return jsonify({"ok": True, "message": "Pray/Curse ayarları kaydedildi."})

    if action == "clear_history":
        _write_json(PRAYLOG_FILE, [])
        return jsonify({"ok": True})

    if action == "toggle_count":
        cur = bool(cfg.get("commands", {}).get("pray", {}).get("count") or cfg.get("commands", {}).get("curse", {}).get("count"))
        nv = not cur
        for name in ("pray", "curse"):
            cfg.setdefault("commands", {}).setdefault(name, {})["count"] = nv
        _write_json(SETTINGS_FILE, cfg)
        _reload_settings_in_memory()
        return jsonify({"ok": True, "count_enabled": nv})

    if action == "set_count":
        cid = str(body.get("channel_id", "")).strip()
        raw_kind = str(body.get("kind", "pray")).strip().lower()
        target_id = str(body.get("target_id", "")).strip().strip("<@!>")
        try:
            val = int(body.get("value", 0))
        except Exception:
            return jsonify({"ok": False, "error": "Gecersiz sayi."}), 400
        if not cid.isdigit():
            return jsonify({"ok": False, "error": "Gecersiz kanal ID."}), 400
        if val < 0:
            val = 0
        counts = _read_json(PRAYCOUNT_FILE, {})
        if not isinstance(counts, dict):
            counts = {}
        ch_map = counts.setdefault(cid, {})
        if ":" in raw_kind:
            item_key = raw_kind
            kind = raw_kind.split(":", 1)[0]
        else:
            kind = raw_kind
            if not target_id:
                existing = [k for k in ch_map.keys() if k.startswith(f"{kind}:")]
                if existing:
                    item_key = existing[0]
                else:
                    uid_list = cfg.get("commands", {}).get(kind, {}).get("userid") or []
                    target_id = str(uid_list[0]) if uid_list else ""
                    item_key = f"{kind}:{target_id}" if target_id else kind
            else:
                item_key = f"{kind}:{target_id}"
        ch_map[item_key] = val
        _write_json(PRAYCOUNT_FILE, counts)
        for b in bot_clients:
            looper = b.get_cog("Looper")
            if looper:
                if hasattr(looper, "pc_counts") and isinstance(looper.pc_counts, dict):
                    looper.pc_counts.setdefault(cid, {})[item_key] = val
                if kind == "pray" and hasattr(looper, "pray_counter"):
                    looper.pray_counter = itertools.count(start=val + 1)
                if kind == "curse" and hasattr(looper, "curse_counter"):
                    looper.curse_counter = itertools.count(start=val + 1)
        return jsonify({"ok": True, "counts": counts})

    if action == "delete_channel_count":
        cid = str(body.get("channel_id", "")).strip()
        counts = _read_json(PRAYCOUNT_FILE, {})
        if cid in counts:
            counts.pop(cid, None)
            _write_json(PRAYCOUNT_FILE, counts)
        for b in bot_clients:
            looper = b.get_cog("Looper")
            if looper and hasattr(looper, "pc_counts") and isinstance(looper.pc_counts, dict):
                looper.pc_counts.pop(cid, None)
        return jsonify({"ok": True, "counts": counts})

    if action == "reset_counts":
        if os.path.isfile(PRAYCOUNT_FILE):
            os.remove(PRAYCOUNT_FILE)
        for bot in bot_clients:
            looper = bot.get_cog("Looper")
            if looper and hasattr(looper, "pc_counts"):
                looper.pc_counts = {}
        return jsonify({"ok": True, "counts": {}})

    return jsonify({"ok": False, "error": "Bilinmeyen işlem."}), 400


# ---------- API: Config ----------
@bot_bp.route("/api/config/export")
@_login_required_api
def api_config_export():
    p = Path(SETTINGS_FILE)
    data = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    return app.response_class(
        response=json.dumps(data, indent=4, ensure_ascii=False) + "\n",
        status=200,
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=ridowo_settings_backup.json"},
    )


@bot_bp.route("/api/config/import", methods=["POST"])
@_login_required_api
def api_config_import():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "commands" not in data or not isinstance(data.get("commands"), dict):
        return jsonify({"ok": False, "error": "Invalid settings schema (missing commands)"}), 400
    _write_json(SETTINGS_FILE, data)
    reloaded = _reload_settings_in_memory()
    return jsonify({
        "ok": True,
        "reloaded": reloaded,
        "message": "Settings imported and reloaded." if reloaded else "Settings imported. Restart bot if needed.",
    })


@bot_bp.route("/api/config", methods=["GET", "POST"])
@_login_required_api
def api_config():
    cfg = _read_json(SETTINGS_FILE, {})
    if request.method == "GET":
        flt = (request.args.get("q") or "").strip().lower()
        items = _flatten_cfg(cfg)
        if flt:
            items = [i for i in items if flt in i["key"].lower()]
        return jsonify({"ok": True, "items": items})

    body = request.get_json(silent=True) or {}
    key = str(body.get("key", "")).strip()
    if not key:
        return jsonify({"ok": False, "error": "Anahtar boş olamaz."}), 400
    try:
        new_val = _parse_cfg_value(body.get("value"))
    except Exception as e:
        return jsonify({"ok": False, "error": f"Değer geçersiz: {e}"}), 400

    segs = key.split(".")
    cur = cfg
    for seg in segs[:-1]:
        if seg not in cur or not isinstance(cur[seg], dict):
            return jsonify({"ok": False, "error": f"Yol bulunamadı: {key}"}), 404
        cur = cur[seg]
    if segs[-1] not in cur:
        return jsonify({"ok": False, "error": f"Anahtar bulunamadı: {key}"}), 404

    old_val = cur[segs[-1]]
    if isinstance(old_val, bool) and not isinstance(new_val, bool):
        return jsonify({"ok": False, "error": "Bu ayar boolean (true/false) olmalı."}), 400
    if isinstance(old_val, (int, float)) and not isinstance(old_val, bool):
        if isinstance(new_val, bool) or not isinstance(new_val, (int, float)):
            return jsonify({"ok": False, "error": "Bu ayar sayısal olmalı."}), 400
        if new_val < 0:
            return jsonify({"ok": False, "error": "Sayısal değer negatif olamaz."}), 400
    if isinstance(old_val, list) and not isinstance(new_val, list):
        return jsonify({"ok": False, "error": "Bu ayar JSON liste olmalı."}), 400

    cur[segs[-1]] = new_val
    _write_json(SETTINGS_FILE, cfg)
    reloaded = _reload_settings_in_memory()
    return jsonify({"ok": True, "key": key, "value": new_val, "reloaded": reloaded})


# ---------- API: Logs & Webhooks ----------
@bot_bp.route("/api/logs")
@_login_required_api
def api_logs():
    return jsonify({"ok": True, "logs": website_logs[-200:]})


@bot_bp.route("/api/logs/clear", methods=["POST"])
@_login_required_api
def api_logs_clear():
    website_logs.clear()
    return jsonify({"ok": True})


@bot_bp.route("/api/logs/download")
@_login_required_api
def api_logs_download():
    lines = [_strip_html(x) for x in list(website_logs)]
    body = "\n".join(lines) + "\n"
    return Response(
        body,
        mimetype="text/plain; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=ridowo_logs.txt"},
    )


@bot_bp.route("/api/logs/stream")
@_login_required_api
def api_logs_stream():
    q = queue.Queue(maxsize=100)
    with _LOG_SUB_LOCK:
        _LOG_SUBSCRIBERS.append(q)

    def gen():
        try:
            yield "event: init\ndata: " + json.dumps(website_logs[-100:], ensure_ascii=False) + "\n\n"
            while True:
                try:
                    msg = q.get(timeout=20)
                    yield "data: " + json.dumps(msg, ensure_ascii=False) + "\n\n"
                except queue.Empty:
                    yield ": keepalive\n\n"
        finally:
            with _LOG_SUB_LOCK:
                if q in _LOG_SUBSCRIBERS:
                    _LOG_SUBSCRIBERS.remove(q)

    return Response(
        gen(),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@bot_bp.route("/api/webhooks")
@_login_required_api
def api_webhooks():
    return jsonify({"ok": True, "items": list(reversed(website_webhooks[-60:]))})


@bot_bp.route("/api/webhooks/clear", methods=["POST"])
@_login_required_api
def api_webhooks_clear():
    website_webhooks.clear()
    return jsonify({"ok": True})


# ---------- API: Channels & Switcher ----------
@bot_bp.route("/api/channels", methods=["GET", "POST"])
@_login_required_api
def api_channels():
    store = _load_channels_store()
    if request.method == "GET":
        changed = False
        for bucket in ("saved", "recent"):
            for item in store[bucket]:
                if not item.get("name"):
                    nm = _resolve_discord_channel_name(item.get("id"))
                    if nm:
                        item["name"] = nm
                        changed = True
        if changed:
            _write_json(SAVED_CHANNELS_FILE, store)
        return jsonify({"ok": True, "saved": store["saved"], "recent": store["recent"]})

    body = request.get_json(silent=True) or {}
    action = body.get("action")
    cid = str(body.get("channel_id", "")).strip()
    note = str(body.get("note", "")).strip()[:40]

    if action == "save":
        if not cid.isdigit():
            return jsonify({"ok": False, "error": "Gecersiz kanal ID."}), 400
        nm = _resolve_discord_channel_name(cid)
        store["saved"] = [x for x in store["saved"] if str(x.get("id")) != cid]
        store["saved"].insert(0, {"id": cid, "name": nm, "note": note})
        _write_json(SAVED_CHANNELS_FILE, store)
        return jsonify({"ok": True, "saved": store["saved"], "recent": store["recent"]})

    if action == "remove":
        store["saved"] = [x for x in store["saved"] if str(x.get("id")) != cid]
        _write_json(SAVED_CHANNELS_FILE, store)
        return jsonify({"ok": True, "saved": store["saved"], "recent": store["recent"]})

    if action == "clear_recent":
        store["recent"] = []
        _write_json(SAVED_CHANNELS_FILE, store)
        return jsonify({"ok": True, "saved": store["saved"], "recent": []})

    return jsonify({"ok": False, "error": "Bilinmeyen islem."}), 400


@bot_bp.route("/api/channel_switcher", methods=["GET", "POST"])
@_login_required_api
def api_channel_switcher():
    gc = _read_json(GLOBAL_SETTINGS_FILE, {})
    cs = gc.setdefault("channelSwitcher", {"enabled": False, "allUsers": {"channels": []}, "users": [], "interval": [20, 40]})
    if request.method == "POST":
        b = request.get_json(silent=True) or {}
        cs["enabled"] = bool(b.get("enabled", cs.get("enabled", False)))
        iv = b.get("interval")
        if isinstance(iv, list) and len(iv) == 2:
            a, c = max(1, int(iv[0])), max(1, int(iv[1]))
            cs["interval"] = [min(a, c), max(a, c)]
        if "channels" in b:
            cs.setdefault("allUsers", {})["channels"] = [int(x) for x in b["channels"] if str(x).strip().isdigit()]
        _write_json(GLOBAL_SETTINGS_FILE, gc)
        _reload_global_settings_in_memory()
    return jsonify({"ok": True, "channelSwitcher": cs})


# ---------- API: Schedule & Stats ----------
@bot_bp.route("/api/schedule", methods=["GET", "POST"])
@_login_required_api
def api_schedule():
    cfg = _read_json(SLEEP_SCHED_FILE, {"enabled": False, "start": "03:00", "end": "08:00"})
    if request.method == "GET":
        return jsonify({"ok": True, "schedule": cfg, "auto_sleeping": _AUTO_SLEEP_STATE["active"]})
    body = request.get_json(silent=True) or {}
    cfg = {
        "enabled": bool(body.get("enabled", False)),
        "start": str(body.get("start", "03:00"))[:5],
        "end": str(body.get("end", "08:00"))[:5],
    }
    _write_json(SLEEP_SCHED_FILE, cfg)
    if not cfg["enabled"] and _AUTO_SLEEP_STATE["active"]:
        _AUTO_SLEEP_STATE["active"] = False
    return jsonify({"ok": True, "schedule": cfg, "auto_sleeping": _AUTO_SLEEP_STATE["active"]})


@bot_bp.route("/api/stats", methods=["GET"])
@_login_required_api
def api_stats():
    counts = {"hunt": 0, "battle": 0, "pray": 0, "curse": 0, "gamble": 0}
    hourly = [0] * 24
    for entry in list(website_logs):
        txt = str(entry).lower()
        hit = False
        if "hunt" in txt and "huntbot" not in txt:
            counts["hunt"] += 1
            hit = True
        elif "battle" in txt:
            counts["battle"] += 1
            hit = True
        elif "pray" in txt:
            counts["pray"] += 1
            hit = True
        elif "curse" in txt:
            counts["curse"] += 1
            hit = True
        elif any(k in txt for k in ("coinflip", "slots", "blackjack")):
            counts["gamble"] += 1
            hit = True
        if hit:
            m = re.search(r"\b([01]\d|2[0-3]):[0-5]\d", txt)
            if m:
                hourly[int(m.group(1))] += 1
    bot = _get_bot()
    us = (getattr(bot, "stats", None) or getattr(bot, "user_status", None)) if bot else None
    net = int(getattr(us, "net_earnings", 0) or 0)
    bal = int(getattr(us, "balance", 0) or 0)
    cap_now = bool(getattr(getattr(getattr(bot, "ch", None), "command_handler_status", None), "captcha", False)) if bot else False
    if cap_now and not _AUTO_SLEEP_STATE["prev_captcha"]:
        _AUTO_SLEEP_STATE["last_captcha_ts"] = int(time.time())
    _AUTO_SLEEP_STATE["prev_captcha"] = cap_now
    try:
        if os.path.isfile(DB_FILE):
            conn = sqlite3.connect(f"file:{DB_FILE}?mode=ro", uri=True, timeout=1.5)
            for nm, cnt in conn.execute("SELECT name, count FROM commands"):
                nml = str(nm or "").lower()
                if "hunt" in nml and "huntbot" not in nml:
                    counts["hunt"] = max(counts["hunt"], int(cnt or 0))
                elif "battle" in nml:
                    counts["battle"] = max(counts["battle"], int(cnt or 0))
                elif "pray" in nml:
                    counts["pray"] = max(counts["pray"], int(cnt or 0))
                elif "curse" in nml:
                    counts["curse"] = max(counts["curse"], int(cnt or 0))
                elif nml in ("coinflip", "cf", "slots", "blackjack", "bj"):
                    counts["gamble"] += int(cnt or 0)
            conn.close()
    except Exception:
        pass
    return jsonify({
        "ok": True,
        "counts": counts,
        "hourly": hourly,
        "net_earnings": net,
        "balance": bal,
        "last_captcha_ts": _AUTO_SLEEP_STATE["last_captcha_ts"],
    })


@bot_bp.route("/api/stats/db", methods=["GET"])
@_login_required_api
def api_stats_db():
    out = {"ok": True, "commands": {}, "hourly_earnings": [0] * 24, "gamble": {"wins": 0, "losses": 0, "net": 0}}
    if not os.path.isfile(DB_FILE):
        return jsonify(out)
    try:
        conn = sqlite3.connect(f"file:{DB_FILE}?mode=ro", uri=True, timeout=2.0)
        cur = conn.cursor()
        for name, cnt in cur.execute("SELECT name, count FROM commands"):
            out["commands"][str(name)] = int(cnt or 0)
        for hr, earn in cur.execute("SELECT hour, SUM(earnings) FROM cowoncy_earnings GROUP BY hour"):
            if hr is not None and 0 <= int(hr) < 24:
                out["hourly_earnings"][int(hr)] = int(earn or 0)
        row = cur.execute("SELECT COALESCE(SUM(wins),0), COALESCE(SUM(losses),0), COALESCE(SUM(net),0) FROM gamble_winrate").fetchone()
        if row:
            out["gamble"] = {"wins": int(row[0]), "losses": int(row[1]), "net": int(row[2])}
        conn.close()
    except Exception:
        pass
    return jsonify(out)
