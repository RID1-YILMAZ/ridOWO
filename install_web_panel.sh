#!/usr/bin/env bash
set -euo pipefail
mkdir -p website/templates website/static

cat << 'EOF_WEB_PANEL' > 'website/website.py'
import asyncio
import json
import logging
import os
import re
import secrets
import sys
import time
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

website_logs = []
bot_clients = []
version = "unknown"
legacy_password = ""

USERS_FILE = os.path.join("config", "web_users.json")
SECRET_FILE = os.path.join("utils", "data", "web_secret.key")
SETTINGS_FILE = os.path.join("config", "settings.json")
LONER_FILE = os.path.join("utils", "data", "loner.json")
EVENTSEARCH_FILE = os.path.join("utils", "data", "eventsearch.json")
NICKSEARCH_FILE = os.path.join("utils", "data", "nicksearch.json")
RSEARCH_FILE = os.path.join("utils", "data", "rsearch.json")
PRAYCOUNT_FILE = os.path.join("utils", "data", "pray_curse_counts.json")

EMOJI_RE = re.compile(
    r"(?:[\U0001F300-\U0001FAFF]|[\u2600-\u27BF]|[\u2300-\u23FF]"
    r"|[\u2B50\u2B55\u2934\u2935\u3030\u303D\u3297\u3299])"
    r"(?:\uFE0F|\u200D(?:[\U0001F300-\U0001FAFF\u2600-\u27BF]))*"
)


def _load_or_create_secret():
    os.makedirs(os.path.dirname(SECRET_FILE), exist_ok=True)
    if os.path.isfile(SECRET_FILE):
        with open(SECRET_FILE, "r", encoding="utf-8") as f:
            key = f.read().strip()
            if len(key) >= 32:
                return key
    key = secrets.token_hex(32)
    with open(SECRET_FILE, "w", encoding="utf-8") as f:
        f.write(key)
    return key


def _read_json(path, default):
    try:
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return default


def _write_json(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
        f.write("\n")


def _load_users():
    data = _read_json(USERS_FILE, {})
    return data if isinstance(data, dict) else {}


def _ensure_default_user():
    users = _load_users()
    if users:
        return users
    # Ilk kurulumda varsayilan kullanici: by_egoist + mevcut panel sifresi (veya 123456)
    init_pw = str(legacy_password or "123456")
    users = {
        "by_egoist": {
            "password_hash": generate_password_hash(init_pw),
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
    }
    _write_json(USERS_FILE, users)
    return users


def register_bot(bot):
    if bot not in bot_clients:
        bot_clients.append(bot)


def _get_bot():
    return bot_clients[0] if bot_clients else None


def _get_chat_cog():
    bot = _get_bot()
    return bot.get_cog("Chat") if bot else None


def _reload_settings_in_memory():
    try:
        from utils.config_models.settings import Settings
        data = _read_json(SETTINGS_FILE, None)
        if not data:
            return False
        for bot in bot_clients:
            bot.settings_dict = Settings(data)
        return True
    except Exception:
        return False


def _extract_unicode_emojis(text: str):
    cleaned = re.sub(r"<a?:\w+:\d+>", " ", text)
    cleaned = re.sub(r"https?://\S+", " ", cleaned)
    cleaned = re.sub(r"[\U0001F1E6-\U0001F1FF]+", " ", cleaned)
    paren = []
    for g in re.findall(r"\(([^)]+)\)", cleaned):
        found = EMOJI_RE.findall(g)
        if len(found) >= 2:
            paren.extend(found)
    raw = paren if paren else EMOJI_RE.findall(cleaned)
    seen, res = set(), []
    for e in raw:
        n = e.replace("\ufe0f", "")
        if n not in seen:
            seen.add(n)
            res.append(e)
    return res


def _parse_event_end_time(text: str):
    m = re.search(r"saat\s*(\d{1,2})[.:](\d{2})", text, re.IGNORECASE)
    if not m:
        m = re.search(r"(\d{1,2})[.:](\d{2})\s*(?:'?[dt][ae]\s*bit|bit|kadar)", text, re.IGNORECASE)
    if not m:
        return None
    hh, mm = int(m.group(1)), int(m.group(2))
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        return None
    now = datetime.now()
    target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return target.timestamp()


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


def _login_required_page(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("login_page"))
        return fn(*args, **kwargs)
    return wrapper


def _login_required_api(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            return jsonify({"ok": False, "error": "Oturum gerekli"}), 401
        return fn(*args, **kwargs)
    return wrapper


@app.context_processor
def inject_globals():
    return {
        "current_user": session.get("user"),
        "app_version": version,
    }


# ---------- Auth Routes ----------
@app.route("/login", methods=["GET", "POST"])
def login_page():
    _ensure_default_user()
    if request.method == "GET":
        if session.get("user"):
            return redirect(url_for("dashboard_page"))
        return render_template("login.html", error=None)

    username = (request.form.get("username") or "").strip()
    pw = request.form.get("password") or ""
    users = _load_users()
    user_rec = users.get(username)
    if not user_rec or not check_password_hash(user_rec.get("password_hash", ""), pw):
        return render_template("login.html", error="Kullanıcı adı veya şifre hatalı."), 401

    session["user"] = username
    return redirect(url_for("dashboard_page"))


@app.route("/logout")
def logout_page():
    session.clear()
    return redirect(url_for("login_page"))


# ---------- Pages ----------
@app.route("/")
@_login_required_page
def dashboard_page():
    return render_template("dashboard.html", active="dashboard")


@app.route("/alerts")
@_login_required_page
def alerts_page():
    return render_template("alerts.html", active="alerts")


@app.route("/pray")
@_login_required_page
def pray_page():
    return render_template("pray.html", active="pray")


@app.route("/config")
@_login_required_page
def config_page():
    return render_template("config.html", active="config")


@app.route("/logs")
@_login_required_page
def logs_page():
    return render_template("logs.html", active="logs")


@app.route("/account")
@_login_required_page
def account_page():
    return render_template("account.html", active="account")


# ---------- API: Status & Control ----------
@app.route("/api/status")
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

    return jsonify({
        "ok": True,
        "online": online,
        "username": getattr(bot, "username", None) or (getattr(getattr(bot, "user", None), "name", None) if bot else None) or "Bağlı değil",
        "channel_id": str(getattr(bot, "channel_id", 0)) if bot else "0",
        "sleep": bool(getattr(st, "sleep", False)) if st else False,
        "pray_sleep": bool(getattr(st, "pray_sleep", False)) if st else False,
        "captcha": bool(getattr(st, "captcha", False)) if st else False,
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
            "channel_id": str(cmds.get("curse", {}).get("customChannel", {}).get("channelId") or cmds.get("pray", {}).get("customChannel", {}).get("channelId") or 0),
            "channel_enabled": bool(cmds.get("curse", {}).get("customChannel", {}).get("enabled") or cmds.get("pray", {}).get("customChannel", {}).get("enabled")),
            "user_id": str((cmds.get("curse", {}).get("userid") or cmds.get("pray", {}).get("userid") or [""])[0]),
            "count_enabled": bool(cmds.get("pray", {}).get("count") or cmds.get("curse", {}).get("count")),
            "counts": pc_counts,
        },
        "huntbot_cash": cmds.get("autoHuntBot", {}).get("cashToSpend", 0),
    })


@app.route("/api/control", methods=["POST"])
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


# ---------- API: Alerts ----------
@app.route("/api/alerts/loner", methods=["POST"])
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


@app.route("/api/alerts/eventsearch", methods=["POST"])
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


@app.route("/api/alerts/nicksearch", methods=["POST"])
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


@app.route("/api/alerts/rsearch", methods=["POST"])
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


@app.route("/api/alerts/streak", methods=["POST"])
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
@app.route("/api/pray", methods=["POST"])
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

    if action == "toggle_count":
        cur = bool(cfg.get("commands", {}).get("pray", {}).get("count") or cfg.get("commands", {}).get("curse", {}).get("count"))
        nv = not cur
        for name in ("pray", "curse"):
            cfg.setdefault("commands", {}).setdefault(name, {})["count"] = nv
        _write_json(SETTINGS_FILE, cfg)
        _reload_settings_in_memory()
        return jsonify({"ok": True, "count_enabled": nv})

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
@app.route("/api/config", methods=["GET", "POST"])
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

    cur[segs[-1]] = new_val
    _write_json(SETTINGS_FILE, cfg)
    reloaded = _reload_settings_in_memory()
    return jsonify({"ok": True, "key": key, "value": new_val, "reloaded": reloaded})


# ---------- API: Logs ----------
@app.route("/api/logs")
@_login_required_api
def api_logs():
    return jsonify({"ok": True, "logs": website_logs[-200:]})


# ---------- API: Account ----------
@app.route("/api/account", methods=["POST"])
@_login_required_api
def api_account():
    body = request.get_json(silent=True) or {}
    cur_user = session.get("user")
    old_pw = body.get("old_password") or ""
    new_user = (body.get("new_username") or cur_user).strip()
    new_pw = body.get("new_password") or ""

    users = _load_users()
    rec = users.get(cur_user)
    if not rec or not check_password_hash(rec.get("password_hash", ""), old_pw):
        return jsonify({"ok": False, "error": "Mevcut şifre yanlış."}), 400
    if not new_user:
        return jsonify({"ok": False, "error": "Kullanıcı adı boş olamaz."}), 400
    if len(new_pw) > 0 and len(new_pw) < 4:
        return jsonify({"ok": False, "error": "Yeni şifre en az 4 karakter olmalı."}), 400

    pw_hash = generate_password_hash(new_pw) if new_pw else rec["password_hash"]
    if new_user != cur_user:
        users.pop(cur_user, None)
    users[new_user] = {
        "password_hash": pw_hash,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    _write_json(USERS_FILE, users)
    session["user"] = new_user
    return jsonify({"ok": True, "username": new_user})


def web_start(port, should_host, ver, paswd):
    global legacy_password, version
    legacy_password = paswd
    version = ver
    app.secret_key = _load_or_create_secret()
    _ensure_default_user()

    flask_log = logging.getLogger("werkzeug")
    flask_log.disabled = True
    cli = sys.modules["flask.cli"]
    setattr(cli, "show_server_banner", lambda *x: None)
    app.run(
        debug=False,
        use_reloader=False,
        port=port,
        host="0.0.0.0" if should_host else "127.0.0.1",
    )


def website_append(content):
    global website_logs
    website_logs.append(content)
    if len(website_logs) > 300:
        website_logs.pop(0)
EOF_WEB_PANEL
echo '[+] Yazildi: website/website.py'

cat << 'EOF_WEB_PANEL' > 'website/static/style.css'
:root {
  --bg: #0f1117;
  --surface: #181b24;
  --surface2: #222633;
  --border: #2d3345;
  --text: #eef1f8;
  --muted: #9aa3b8;
  --accent: #6c7bff;
  --accent-hover: #8390ff;
  --ok: #38c172;
  --warn: #f59f00;
  --danger: #e5484d;
  --radius: 14px;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  background: var(--bg);
  color: var(--text);
  min-height: 100vh;
  padding-bottom: 76px;
}
a { color: inherit; text-decoration: none; }

.topbar {
  position: sticky; top: 0; z-index: 20;
  display: flex; align-items: center; justify-content: space-between;
  padding: 14px 18px;
  background: rgba(15, 17, 23, 0.92);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--border);
}
.brand { font-weight: 700; font-size: 16px; letter-spacing: .2px; }
.brand span { color: var(--accent); }
.user-chip {
  font-size: 12px; color: var(--muted);
  background: var(--surface); border: 1px solid var(--border);
  padding: 5px 10px; border-radius: 999px;
}

.layout { max-width: 1060px; margin: 0 auto; padding: 18px 14px; }
.page-title { font-size: 22px; font-weight: 700; margin-bottom: 4px; }
.page-sub { color: var(--muted); font-size: 13px; margin-bottom: 18px; }

.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 14px; margin-bottom: 16px; }
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px;
  margin-bottom: 14px;
}
.card h3 { font-size: 15px; margin-bottom: 10px; display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.stat-label { font-size: 12px; color: var(--muted); margin-bottom: 6px; }
.stat-value { font-size: 20px; font-weight: 700; }

.badge {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 4px 10px; border-radius: 999px;
  font-size: 12px; font-weight: 600;
}
.badge.ok { background: rgba(56,193,114,.16); color: var(--ok); }
.badge.danger { background: rgba(229,72,77,.16); color: var(--danger); }
.badge.warn { background: rgba(245,159,0,.16); color: var(--warn); }
.badge.muted { background: var(--surface2); color: var(--muted); }

.row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
.stack { display: flex; flex-direction: column; gap: 10px; }

input, textarea, select {
  width: 100%;
  background: var(--surface2);
  border: 1px solid var(--border);
  color: var(--text);
  border-radius: 10px;
  padding: 10px 12px;
  font-size: 14px;
  outline: none;
}
input:focus, textarea:focus { border-color: var(--accent); }
textarea { min-height: 92px; resize: vertical; }

.btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  background: var(--accent); color: #fff;
  border: none; border-radius: 10px;
  padding: 10px 15px; font-size: 14px; font-weight: 600;
  cursor: pointer; transition: .15s;
}
.btn:hover { background: var(--accent-hover); }
.btn.secondary { background: var(--surface2); color: var(--text); border: 1px solid var(--border); }
.btn.ok { background: var(--ok); color: #091b10; }
.btn.danger { background: var(--danger); }
.btn.sm { padding: 6px 10px; font-size: 12px; border-radius: 8px; }

.chip-list { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
.chip {
  display: inline-flex; align-items: center; gap: 6px;
  background: var(--surface2); border: 1px solid var(--border);
  padding: 6px 10px; border-radius: 999px; font-size: 13px;
}
.chip button {
  background: none; border: none; color: var(--danger);
  font-weight: 700; cursor: pointer; font-size: 14px; line-height: 1;
}

.bottom-nav {
  position: fixed; bottom: 0; left: 0; right: 0; z-index: 30;
  display: flex; justify-content: space-around; align-items: center;
  background: rgba(24, 27, 36, 0.96);
  backdrop-filter: blur(10px);
  border-top: 1px solid var(--border);
  padding: 8px 4px 10px;
}
.bottom-nav a {
  display: flex; flex-direction: column; align-items: center; gap: 2px;
  font-size: 11px; color: var(--muted); padding: 4px 8px; border-radius: 8px;
}
.bottom-nav a.active { color: var(--accent); font-weight: 600; }

.cfg-item {
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  padding: 10px 0; border-bottom: 1px solid var(--border);
}
.cfg-item:last-child { border-bottom: none; }
.cfg-key { font-family: ui-monospace, monospace; font-size: 12.5px; word-break: break-all; }
.cfg-ctrl { display: flex; gap: 6px; align-items: center; min-width: 150px; justify-content: flex-end; }
.cfg-ctrl input { width: 120px; padding: 7px 9px; font-size: 13px; }

.log-box {
  background: #0b0d12;
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 12px;
  max-height: 62vh;
  overflow-y: auto;
  font-family: ui-monospace, SFMono-Regular, monospace;
  font-size: 12px;
  line-height: 1.55;
}
.log-line { padding: 2px 0; border-bottom: 1px solid rgba(255,255,255,.04); word-break: break-word; }

.toast {
  position: fixed; top: 68px; right: 14px; z-index: 99;
  background: var(--surface2); border: 1px solid var(--border);
  color: var(--text); padding: 10px 14px; border-radius: 10px;
  font-size: 13px; box-shadow: 0 8px 24px rgba(0,0,0,.45);
  display: none;
}
.toast.show { display: block; }

.login-wrap {
  min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 20px;
}
.login-card { width: 100%; max-width: 390px; }
.err {
  background: rgba(229,72,77,.15); color: var(--danger);
  border: 1px solid rgba(229,72,77,.35);
  padding: 10px 12px; border-radius: 10px; font-size: 13px; margin-bottom: 12px;
}
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 8px 6px; border-bottom: 1px solid var(--border); }
th { color: var(--muted); font-weight: 600; }

@media (min-width: 820px) {
  body { padding-bottom: 24px; }
  .bottom-nav {
    position: sticky; top: 53px;
    justify-content: center; gap: 18px;
    border-top: none; border-bottom: 1px solid var(--border);
  }
  .bottom-nav a { flex-direction: row; font-size: 13px; gap: 6px; padding: 6px 12px; }
}
EOF_WEB_PANEL
echo '[+] Yazildi: website/static/style.css'

cat << 'EOF_WEB_PANEL' > 'website/static/app.js'
function showToast(msg) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
}

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (res.status === 401) {
    window.location.href = "/login";
    throw new Error("Oturum gerekli");
  }
  const data = await res.json();
  if (!res.ok || data.ok === false) {
    showToast(data.error || "İşlem başarısız");
    throw new Error(data.error || "Hata");
  }
  return data;
}
EOF_WEB_PANEL
echo '[+] Yazildi: website/static/app.js'

cat << 'EOF_WEB_PANEL' > 'website/templates/base.html'
<!doctype html>
<html lang="tr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{% block title %}OwO-Dusk Panel{% endblock %}</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='style.css') }}">
</head>
<body>
  <header class="topbar">
    <div class="brand">🤖 OwO-Dusk <span>Panel</span></div>
    <div class="row">
      <span class="user-chip">@{{ current_user }}</span>
      <a class="btn sm secondary" href="/logout">Çıkış</a>
    </div>
  </header>

  <nav class="bottom-nav">
    <a href="/" class="{{ 'active' if active == 'dashboard' else '' }}">🏠<span>Kontrol</span></a>
    <a href="/alerts" class="{{ 'active' if active == 'alerts' else '' }}">🔔<span>Uyarılar</span></a>
    <a href="/pray" class="{{ 'active' if active == 'pray' else '' }}">🙏<span>Pray</span></a>
    <a href="/config" class="{{ 'active' if active == 'config' else '' }}">⚙️<span>Config</span></a>
    <a href="/logs" class="{{ 'active' if active == 'logs' else '' }}">📜<span>Loglar</span></a>
    <a href="/account" class="{{ 'active' if active == 'account' else '' }}">👤<span>Hesap</span></a>
  </nav>

  <main class="layout">
    {% block content %}{% endblock %}
  </main>

  <div id="toast" class="toast"></div>
  <script src="{{ url_for('static', filename='app.js') }}"></script>
  {% block scripts %}{% endblock %}
</body>
</html>
EOF_WEB_PANEL
echo '[+] Yazildi: website/templates/base.html'

cat << 'EOF_WEB_PANEL' > 'website/templates/login.html'
<!doctype html>
<html lang="tr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Giriş — OwO-Dusk Panel</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='style.css') }}">
</head>
<body style="padding-bottom:0;">
  <div class="login-wrap">
    <div class="card login-card">
      <h2 class="page-title" style="margin-bottom:4px;">🤖 OwO-Dusk Panel</h2>
      <p class="page-sub">Devam etmek için kullanıcı adın ve şifrenle giriş yap.</p>
      {% if error %}<div class="err">{{ error }}</div>{% endif %}
      <form method="post" class="stack">
        <div>
          <div class="stat-label">Kullanıcı Adı</div>
          <input name="username" placeholder="by_egoist" autocomplete="username" required autofocus>
        </div>
        <div>
          <div class="stat-label">Şifre</div>
          <input type="password" name="password" placeholder="••••••••" autocomplete="current-password" required>
        </div>
        <button class="btn" type="submit" style="margin-top:6px;">Giriş Yap</button>
      </form>
    </div>
  </div>
</body>
</html>
EOF_WEB_PANEL
echo '[+] Yazildi: website/templates/login.html'

cat << 'EOF_WEB_PANEL' > 'website/templates/dashboard.html'
{% extends "base.html" %}
{% block title %}Kontrol — OwO-Dusk Panel{% endblock %}
{% block content %}
<h1 class="page-title">Kontrol Merkezi</h1>
<p class="page-sub">Botun canlı durumu ve hızlı kontroller.</p>

<div class="grid">
  <div class="card">
    <div class="stat-label">Bot Durumu</div>
    <div class="stat-value" id="d-online">—</div>
    <div class="stat-label" style="margin-top:6px;" id="d-user"></div>
  </div>
  <div class="card">
    <div class="stat-label">Aktif Kanal</div>
    <div class="stat-value" style="font-size:16px;" id="d-ch">—</div>
  </div>
  <div class="card">
    <div class="stat-label">Ana İşlevler</div>
    <div class="stat-value" id="d-main">—</div>
  </div>
  <div class="card">
    <div class="stat-label">Pray / Curse</div>
    <div class="stat-value" id="d-pray">—</div>
  </div>
</div>

<div class="card">
  <h3>Hızlı Kontroller</h3>
  <div class="row">
    <button class="btn" onclick="ctrl('main_toggle')">⏯️ Ana İşlevler Aç/Duraklat</button>
    <button class="btn secondary" onclick="ctrl('pray_toggle')">🙏 Pray/Curse Aç/Duraklat</button>
    <button class="btn danger" id="btn-captcha" onclick="ctrl('captcha_unlock')" style="display:none;">🔓 Captcha Kilidini Aç</button>
  </div>
</div>

<div class="card">
  <h3>Aktif Kanal Değiştir</h3>
  <div class="row">
    <input id="sw-ch" placeholder="Yeni kanal ID" style="flex:1; min-width:180px;">
    <button class="btn" onclick="switchCh()">Geçiş Yap</button>
  </div>
</div>

<div class="grid">
  <div class="card">
    <h3>Uyarı Özeti</h3>
    <div class="stack" style="font-size:13px;" id="d-alerts">—</div>
  </div>
  <div class="card">
    <h3>HuntBot & Pray</h3>
    <div class="stack" style="font-size:13px;" id="d-extra">—</div>
  </div>
</div>
{% endblock %}
{% block scripts %}
<script>
async function load() {
  const s = await api("/api/status");
  document.getElementById("d-online").innerHTML = s.online ? '<span class="badge ok">● Çevrimiçi</span>' : '<span class="badge danger">● Çevrimdışı</span>';
  document.getElementById("d-user").textContent = s.username;
  document.getElementById("d-ch").textContent = s.channel_id;
  document.getElementById("d-main").innerHTML = s.sleep ? '<span class="badge warn">Duraklatıldı</span>' : '<span class="badge ok">Çalışıyor</span>';
  document.getElementById("d-pray").innerHTML = s.pray_sleep ? '<span class="badge warn">Duraklatıldı</span>' : '<span class="badge ok">Çalışıyor</span>';
  document.getElementById("btn-captcha").style.display = s.captcha ? "inline-flex" : "none";
  document.getElementById("d-alerts").innerHTML = `
    <div><b>Loner:</b> ${s.loner.enabled ? "AÇIK" : "KAPALI"} (beyaz liste: ${s.loner.allow_ids.length})</div>
    <div><b>EventSearch:</b> ${s.eventsearch.emojis.join(" ") || "(boş)"} ${s.eventsearch.expires_str ? "(bitiş " + s.eventsearch.expires_str + ")" : ""}</div>
    <div><b>NickSearch:</b> ${s.nicksearch.names.join(", ") || "(boş)"}</div>
    <div><b>Streak Bildirimi:</b> ${s.streak_notify ? "AÇIK" : "KAPALI"}</div>
  `;
  document.getElementById("d-extra").innerHTML = `
    <div><b>HuntBot Bütçe:</b> ${s.huntbot_cash}</div>
    <div><b>Pray Kanalı:</b> ${s.pray.channel_id} (${s.pray.channel_enabled ? "açık" : "kapalı"})</div>
    <div><b>Pray Hedef ID:</b> ${s.pray.user_id || "(yok)"}</div>
    <div><b>PrayCount:</b> ${s.pray.count_enabled ? "AÇIK" : "KAPALI"}</div>
  `;
}
async function ctrl(action) {
  await api("/api/control", { method: "POST", body: JSON.stringify({ action }) });
  showToast("Güncellendi");
  load();
}
async function switchCh() {
  const cid = document.getElementById("sw-ch").value.trim();
  const r = await api("/api/control", { method: "POST", body: JSON.stringify({ action: "switch_channel", channel_id: cid }) });
  showToast(r.message || "Kanal değiştiriliyor");
  setTimeout(load, 1500);
}
load();
setInterval(load, 5000);
</script>
{% endblock %}
EOF_WEB_PANEL
echo '[+] Yazildi: website/templates/dashboard.html'

cat << 'EOF_WEB_PANEL' > 'website/templates/alerts.html'
{% extends "base.html" %}
{% block title %}Uyarılar — OwO-Dusk Panel{% endblock %}
{% block content %}
<h1 class="page-title">Uyarılar & Aramalar</h1>
<p class="page-sub">Loner, EventSearch, NickSearch, Reaction Search ve Streak ayarları.</p>

<div class="card">
  <h3>Loner (Kanal Mesaj Uyarısı) <span id="l-badge" class="badge muted">—</span></h3>
  <div class="row" style="margin-bottom:10px;">
    <button class="btn sm" onclick="lonerAct('toggle')">Aç / Kapat</button>
    <input id="l-uid" placeholder="Beyaz liste kullanıcı ID" style="flex:1; min-width:160px;">
    <button class="btn sm secondary" onclick="lonerAllow()">Ekle</button>
  </div>
  <div class="chip-list" id="l-list"></div>
</div>

<div class="card">
  <h3>EventSearch (Otomatik Emoji Çıkarıcı) <span id="es-exp" class="badge muted"></span></h3>
  <textarea id="es-text" placeholder="Etkinlik mesajını buraya yapıştır..."></textarea>
  <div class="row" style="margin-top:8px;">
    <button class="btn sm" onclick="esSave()">Emojileri Çıkar ve Ara</button>
    <button class="btn sm danger" onclick="esClear()">Temizle</button>
  </div>
  <div class="chip-list" id="es-list"></div>
</div>

<div class="card">
  <h3>NickSearch (Türkçe Karakter Duyarsız)</h3>
  <div class="row">
    <input id="ns-name" placeholder="İsim ekle (ör: Ridvan)" style="flex:1; min-width:160px;">
    <button class="btn sm" onclick="nsAct('add')">Ekle</button>
    <button class="btn sm danger" onclick="nsAct('clear')">Tümünü Sil</button>
  </div>
  <div class="chip-list" id="ns-list"></div>
</div>

<div class="card">
  <h3>Reaction Search (.rsearch)</h3>
  <div class="stack">
    <input id="rs-must" placeholder="Zorunlu kelimeler (isteğe bağlı, boşlukla ayır)">
    <input id="rs-terms" placeholder="Aranan terimler / emojiler (boşlukla ayır)">
    <div class="row">
      <button class="btn sm" onclick="rsSave()">Kaydet</button>
      <button class="btn sm danger" onclick="rsClear()">Temizle</button>
    </div>
  </div>
</div>

<div class="card">
  <h3>Streak Kaybı Bildirimi <span id="st-badge" class="badge muted">—</span></h3>
  <button class="btn sm" onclick="toggleStreak()">Aç / Kapat</button>
</div>
{% endblock %}
{% block scripts %}
<script>
async function load() {
  const s = await api("/api/status");
  const lb = document.getElementById("l-badge");
  lb.className = "badge " + (s.loner.enabled ? "ok" : "muted");
  lb.textContent = s.loner.enabled ? "AÇIK" : "KAPALI";
  document.getElementById("l-list").innerHTML = s.loner.allow_ids.map(id => `<span class="chip">${id} <button onclick="lonerUnallow('${id}')">×</button></span>`).join("") || '<span class="stat-label">Beyaz liste boş</span>';

  document.getElementById("es-exp").textContent = s.eventsearch.expires_str ? `Bitiş: ${s.eventsearch.expires_str}` : "";
  document.getElementById("es-list").innerHTML = s.eventsearch.emojis.map(e => `<span class="chip">${e}</span>`).join("") || '<span class="stat-label">Aktif emoji yok</span>';

  document.getElementById("ns-list").innerHTML = s.nicksearch.names.map(n => `<span class="chip">${n} <button onclick="nsRemove('${n.replace(/'/g, "\\'")}')">×</button></span>`).join("") || '<span class="stat-label">Kayıtlı isim yok</span>';

  document.getElementById("rs-must").value = (s.rsearch.must_contain || []).join(" ");
  document.getElementById("rs-terms").value = (s.rsearch.terms || []).join(" ");

  const sb = document.getElementById("st-badge");
  sb.className = "badge " + (s.streak_notify ? "ok" : "muted");
  sb.textContent = s.streak_notify ? "AÇIK" : "KAPALI";
}
async function lonerAct(action) { await api("/api/alerts/loner", { method: "POST", body: JSON.stringify({ action }) }); showToast("Loner güncellendi"); load(); }
async function lonerAllow() { const uid = document.getElementById("l-uid").value.trim(); await api("/api/alerts/loner", { method: "POST", body: JSON.stringify({ action: "allow", user_id: uid }) }); document.getElementById("l-uid").value = ""; showToast("Beyaz listeye eklendi"); load(); }
async function lonerUnallow(uid) { await api("/api/alerts/loner", { method: "POST", body: JSON.stringify({ action: "unallow", user_id: uid }) }); showToast("Çıkarıldı"); load(); }
async function esSave() { await api("/api/alerts/eventsearch", { method: "POST", body: JSON.stringify({ action: "set", text: document.getElementById("es-text").value }) }); showToast("EventSearch kaydedildi"); load(); }
async function esClear() { await api("/api/alerts/eventsearch", { method: "POST", body: JSON.stringify({ action: "clear" }) }); document.getElementById("es-text").value = ""; showToast("Temizlendi"); load(); }
async function nsAct(action) { const name = document.getElementById("ns-name").value.trim(); await api("/api/alerts/nicksearch", { method: "POST", body: JSON.stringify({ action, name }) }); document.getElementById("ns-name").value = ""; showToast("NickSearch güncellendi"); load(); }
async function nsRemove(name) { await api("/api/alerts/nicksearch", { method: "POST", body: JSON.stringify({ action: "remove", name }) }); showToast("Silindi"); load(); }
async function rsSave() { await api("/api/alerts/rsearch", { method: "POST", body: JSON.stringify({ action: "set", must_contain: document.getElementById("rs-must").value, terms: document.getElementById("rs-terms").value }) }); showToast("rsearch kaydedildi"); load(); }
async function rsClear() { await api("/api/alerts/rsearch", { method: "POST", body: JSON.stringify({ action: "clear" }) }); showToast("Temizlendi"); load(); }
async function toggleStreak() { await api("/api/alerts/streak", { method: "POST" }); showToast("Streak bildirimi güncellendi"); load(); }
load();
</script>
{% endblock %}
EOF_WEB_PANEL
echo '[+] Yazildi: website/templates/alerts.html'

cat << 'EOF_WEB_PANEL' > 'website/templates/pray.html'
{% extends "base.html" %}
{% block title %}Pray / Curse — OwO-Dusk Panel{% endblock %}
{% block content %}
<h1 class="page-title">Pray / Curse & Sayaç</h1>
<p class="page-sub">Hedef kullanıcı, özel kanal ve kanal bazlı başarılı sayaçlar.</p>

<div class="card">
  <h3>Hedef & Kanal Ayarları</h3>
  <div class="stack">
    <div>
      <div class="stat-label">Hedef Kullanıcı ID</div>
      <input id="p-uid" placeholder="756132991276679209">
    </div>
    <div>
      <div class="stat-label">Özel Kanal ID</div>
      <input id="p-cid" placeholder="1581746400650207262">
    </div>
    <label class="row" style="font-size:14px; cursor:pointer;">
      <input type="checkbox" id="p-chen" style="width:auto;"> Özel kanal aktif
    </label>
    <button class="btn" onclick="saveTarget()">Kaydet</button>
  </div>
</div>

<div class="card">
  <h3>Başarılı Sayaç (x1, x2, x5...) <span id="pc-badge" class="badge muted">—</span></h3>
  <div class="row" style="margin-bottom:12px;">
    <button class="btn sm" onclick="toggleCount()">Aç / Kapat</button>
    <button class="btn sm danger" onclick="resetCounts()">Tüm Sayaçları Sıfırla</button>
  </div>
  <table>
    <thead><tr><th>Kanal ID</th><th>Kayıtlar</th></tr></thead>
    <tbody id="pc-table"></tbody>
  </table>
</div>
{% endblock %}
{% block scripts %}
<script>
async function load() {
  const s = await api("/api/status");
  document.getElementById("p-uid").value = s.pray.user_id || "";
  document.getElementById("p-cid").value = s.pray.channel_id && s.pray.channel_id !== "0" ? s.pray.channel_id : "";
  document.getElementById("p-chen").checked = !!s.pray.channel_enabled;
  const b = document.getElementById("pc-badge");
  b.className = "badge " + (s.pray.count_enabled ? "ok" : "muted");
  b.textContent = s.pray.count_enabled ? "AÇIK" : "KAPALI";

  const rows = Object.entries(s.pray.counts || {}).map(([cid, map]) => {
    const vals = Object.entries(map).map(([k, v]) => `<span class="chip">${k}: <b>x${v}</b></span>`).join(" ");
    return `<tr><td><code>${cid}</code></td><td>${vals || "-"}</td></tr>`;
  }).join("");
  document.getElementById("pc-table").innerHTML = rows || '<tr><td colspan="2" class="stat-label">Henüz kayıt yok</td></tr>';
}
async function saveTarget() {
  await api("/api/pray", { method: "POST", body: JSON.stringify({
    action: "save_target",
    user_id: document.getElementById("p-uid").value.trim(),
    channel_id: document.getElementById("p-cid").value.trim(),
    channel_enabled: document.getElementById("p-chen").checked,
  })});
  showToast("Pray/Curse ayarları kaydedildi");
  load();
}
async function toggleCount() { await api("/api/pray", { method: "POST", body: JSON.stringify({ action: "toggle_count" }) }); showToast("Sayaç durumu değişti"); load(); }
async function resetCounts() {
  if (!confirm("Tüm kanal sayaçları sıfırlansın mı?")) return;
  await api("/api/pray", { method: "POST", body: JSON.stringify({ action: "reset_counts" }) });
  showToast("Sayaçlar sıfırlandı");
  load();
}
load();
</script>
{% endblock %}
EOF_WEB_PANEL
echo '[+] Yazildi: website/templates/pray.html'

cat << 'EOF_WEB_PANEL' > 'website/templates/config.html'
{% extends "base.html" %}
{% block title %}Config — OwO-Dusk Panel{% endblock %}
{% block content %}
<h1 class="page-title">Config Editörü</h1>
<p class="page-sub">Tüm <code>config/settings.json</code> ayarlarını filtrele, düzenle ve kalıcı kaydet.</p>

<div class="card">
  <input id="cfg-q" placeholder="Ara... (ör: hunt, gamble, pray, gems, boss)" oninput="loadCfg()">
</div>

<div class="card" id="cfg-list"></div>
{% endblock %}
{% block scripts %}
<script>
async function loadCfg() {
  const q = encodeURIComponent(document.getElementById("cfg-q").value.trim());
  const r = await api(`/api/config?q=${q}`);
  const box = document.getElementById("cfg-list");
  if (!r.items.length) {
    box.innerHTML = '<span class="stat-label">Eşleşen ayar bulunamadı.</span>';
    return;
  }
  box.innerHTML = r.items.map(it => {
    if (it.type === "bool") {
      return `<div class="cfg-item">
        <span class="cfg-key">${it.key}</span>
        <div class="cfg-ctrl">
          <button class="btn sm ${it.value ? 'ok' : 'secondary'}" onclick='setCfg(${JSON.stringify(it.key)}, ${!it.value})'>${it.value ? "AÇIK" : "KAPALI"}</button>
        </div>
      </div>`;
    }
    const valStr = typeof it.value === "object" ? JSON.stringify(it.value) : String(it.value);
    const inputId = "in_" + btoa(it.key).replace(/=/g, "");
    return `<div class="cfg-item">
      <span class="cfg-key">${it.key}</span>
      <div class="cfg-ctrl">
        <input id="${inputId}" value='${valStr.replace(/'/g, "&#39;")}'>
        <button class="btn sm" onclick='saveInput(${JSON.stringify(it.key)}, "${inputId}")'>Kaydet</button>
      </div>
    </div>`;
  }).join("");
}
async function setCfg(key, value) {
  await api("/api/config", { method: "POST", body: JSON.stringify({ key, value }) });
  showToast(`${key} kaydedildi`);
  loadCfg();
}
async function saveInput(key, id) {
  await setCfg(key, document.getElementById(id).value);
}
loadCfg();
</script>
{% endblock %}
EOF_WEB_PANEL
echo '[+] Yazildi: website/templates/config.html'

cat << 'EOF_WEB_PANEL' > 'website/templates/logs.html'
{% extends "base.html" %}
{% block title %}Loglar — OwO-Dusk Panel{% endblock %}
{% block content %}
<h1 class="page-title">Canlı Loglar</h1>
<p class="page-sub">Her 3 saniyede bir otomatik yenilenir.</p>
<div class="card">
  <div class="row" style="margin-bottom:10px;">
    <input id="log-q" placeholder="Loglarda filtrele... (ör: pray, etiket, eventsearch)" oninput="renderLogs()" style="flex:1;">
    <button class="btn sm secondary" onclick="fetchLogs()">Yenile</button>
  </div>
  <div class="log-box" id="log-box">Yükleniyor...</div>
</div>
{% endblock %}
{% block scripts %}
<script>
let allLogs = [];
function renderLogs() {
  const q = document.getElementById("log-q").value.trim().toLowerCase();
  const lines = allLogs.filter(l => !q || String(l).toLowerCase().includes(q));
  const box = document.getElementById("log-box");
  box.innerHTML = lines.map(l => `<div class="log-line">${String(l).replace(/</g, "&lt;")}</div>`).join("") || '<span class="stat-label">Log yok</span>';
  box.scrollTop = box.scrollHeight;
}
async function fetchLogs() {
  const r = await api("/api/logs");
  allLogs = r.logs || [];
  renderLogs();
}
fetchLogs();
setInterval(fetchLogs, 3000);
</script>
{% endblock %}
EOF_WEB_PANEL
echo '[+] Yazildi: website/templates/logs.html'

cat << 'EOF_WEB_PANEL' > 'website/templates/account.html'
{% extends "base.html" %}
{% block title %}Hesap — OwO-Dusk Panel{% endblock %}
{% block content %}
<h1 class="page-title">Hesap Ayarları</h1>
<p class="page-sub">Panel giriş kullanıcı adını veya şifreni değiştir.</p>

<div class="card" style="max-width:440px;">
  <div class="stack">
    <div>
      <div class="stat-label">Mevcut Şifre</div>
      <input id="a-old" type="password" placeholder="••••••••">
    </div>
    <div>
      <div class="stat-label">Yeni Kullanıcı Adı</div>
      <input id="a-user" value="{{ current_user }}">
    </div>
    <div>
      <div class="stat-label">Yeni Şifre (boş bırakırsan değişmez)</div>
      <input id="a-new" type="password" placeholder="En az 4 karakter">
    </div>
    <button class="btn" onclick="saveAcc()">Bilgileri Güncelle</button>
  </div>
</div>
{% endblock %}
{% block scripts %}
<script>
async function saveAcc() {
  const r = await api("/api/account", { method: "POST", body: JSON.stringify({
    old_password: document.getElementById("a-old").value,
    new_username: document.getElementById("a-user").value.trim(),
    new_password: document.getElementById("a-new").value,
  })});
  showToast(`Güncellendi: @${r.username}`);
  document.getElementById("a-old").value = "";
  document.getElementById("a-new").value = "";
  setTimeout(() => location.reload(), 900);
}
</script>
{% endblock %}
EOF_WEB_PANEL
echo '[+] Yazildi: website/templates/account.html'

python3 -m py_compile website/website.py
echo '[+] Yeni cok sayfali web paneli kuruldu!'
echo '[i] Varsayilan giris -> Kullanici: by_egoist | Sifre: config/global_settings.json icindeki website password (yoksa 123456)'
echo '[i] Disaridan acmak icin (Termux): pkg install -y cloudflared && cloudflared tunnel --url http://127.0.0.1:PORT'