import sqlite3
import queue
import threading
import itertools
from pathlib import Path
from utils.i18n import get_language, list_languages, set_language, t
import re
import html as _html
_HTML_TAG_RE = re.compile(r"<[^>]+>")

def _strip_html(text):
    if not isinstance(text, str):
        text = str(text)
    cleaned = _HTML_TAG_RE.sub("", text)
    return _html.unescape(cleaned).replace("|", " | ").replace("  ", " ").strip()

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
    Response,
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

_LOGIN_FAILS = {}
def _client_ip():
    return request.headers.get("CF-Connecting-IP") or request.headers.get("X-Forwarded-For", "").split(",")[0].strip() or request.remote_addr or "unknown"

def _is_locked(ip):
    rec = _LOGIN_FAILS.get(ip)
    if not rec:
        return False
    count, until = rec
    if until and time.time() < until:
        return True
    if until and time.time() >= until:
        _LOGIN_FAILS.pop(ip, None)
    return False

def _record_fail(ip):
    count, _ = _LOGIN_FAILS.get(ip, (0, 0))
    count += 1
    until = time.time() + 60 if count >= 5 else 0
    _LOGIN_FAILS[ip] = (count, until)

def _clear_fail(ip):
    _LOGIN_FAILS.pop(ip, None)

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
PRAYLOG_FILE = os.path.join("utils", "data", "pray_curse_log.json")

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
    bot = _get_bot()
    def_user = (getattr(bot, "username", None) or (getattr(getattr(bot, "user", None), "name", None) if bot else None) or "admin").strip()
    init_pw = str(legacy_password or "123456")
    users = {
        def_user: {
            "password_hash": generate_password_hash(init_pw),
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
    }
    _write_json(USERS_FILE, users)
    return users



def _resolve_discord_names(bot, ch_id, pray_ch_id, pray_uid):
    res = {"channel_name": "", "pray_channel_name": "", "pray_user_name": ""}
    if not bot:
        return res
    try:
        if ch_id and str(ch_id).isdigit():
            c = bot.get_channel(int(ch_id))
            if c and getattr(c, "name", None):
                res["channel_name"] = f"#{c.name}"
        if pray_ch_id and str(pray_ch_id).isdigit():
            c = bot.get_channel(int(pray_ch_id))
            if c and getattr(c, "name", None):
                res["pray_channel_name"] = f"#{c.name}"
        if pray_uid and str(pray_uid).isdigit():
            u = bot.get_user(int(pray_uid))
            if u and getattr(u, "name", None):
                res["pray_user_name"] = f"@{u.display_name or u.name}"
    except Exception:
        pass
    return res

def register_bot(bot):
    if bot not in bot_clients:
        bot_clients.append(bot)


def _get_bot():
    if not bot_clients:
        return None
    try:
        idx = int(session.get("bot_idx", 0))
    except Exception:
        idx = 0
    if 0 <= idx < len(bot_clients):
        return bot_clients[idx]
    return bot_clients[0]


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
@app.context_processor
def inject_i18n():
    return {
        "t": t,
        "current_lang": get_language(),
        "languages": list_languages(),
    }

@app.route("/api/language", methods=["GET", "POST"])
def api_language():
    if request.method == "POST":
        if not session.get("user"):
            return jsonify({"ok": False, "error": "Oturum gerekli"}), 401
        data = request.get_json(silent=True) or {}
        code = str(data.get("language", "")).strip().lower()
        if not set_language(code, persist=True):
            return jsonify({"ok": False, "error": f"Unknown language: {code}"}), 400
        return jsonify({"ok": True, "language": get_language(), "languages": list_languages()})
    return jsonify({"ok": True, "language": get_language(), "languages": list_languages()})

@app.route("/api/accounts/add", methods=["POST"])
def api_accounts_add():
    if "user" not in session:
        return jsonify({"ok": False, "error": "Unauthorized"}), 401
    data = request.get_json(silent=True) or {}
    token = str(data.get("token", "")).strip()
    channel_id = str(data.get("channel_id", "")).strip()
    if len(token) < 20 or not channel_id.isdigit():
        return jsonify({"ok": False, "error": "Geçersiz token veya kanal ID"}), 400
    tok_path = Path("tokens.txt")
    existing = tok_path.read_text(encoding="utf-8") if tok_path.is_file() else ""
    if token in existing:
        return jsonify({"ok": False, "error": "Bu token zaten ekli"}), 400
    with tok_path.open("a", encoding="utf-8") as f:
        if existing and not existing.endswith("\n"):
            f.write("\n")
        f.write(f"{token} {channel_id}\n")
    return jsonify({"ok": True, "message": "Hesap tokens.txt dosyasına eklendi. Botu yeniden başlatınca aktif olur."})

@app.route("/login", methods=["GET", "POST"])
def login_page():
    _ensure_default_user()
    if request.method == "GET":
        if session.get("user"):
            return redirect(url_for("dashboard_page"))
        return render_template("login.html", error=None)

    ip = _client_ip()
    locked, rem = _is_ip_locked(ip)
    if locked:
        return render_template("login.html", error=t("web.login_locked", sec=rem)), 429

    username = (request.form.get("username") or "").strip()
    pw = request.form.get("password") or ""
    users = _load_users()
    user_rec = users.get(username)
    if not user_rec or not check_password_hash(user_rec.get("password_hash", ""), pw):
        fails, _ = _LOGIN_FAILS_V2.get(ip, (0, 0))
        _LOGIN_FAILS_V2[ip] = (fails + 1, time.time())
        _log_login(username or "?", False, ip)
        return render_template("login.html", error=t("web.login_err")), 401

    _LOGIN_FAILS_V2.pop(ip, None)
    _log_login(username, True, ip)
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
        "language": get_language(),
        "bots": [
            {
                "idx": i,
                "name": getattr(b, "username", None) or getattr(getattr(b, "user", None), "name", None) or f"Bot #{i+1}",
            }
            for i, b in enumerate(bot_clients)
        ],
        "active_bot_idx": bot_clients.index(bot) if bot in bot_clients else 0,
        "online": online,
        "username": getattr(bot, "username", None) or (getattr(getattr(bot, "user", None), "name", None) if bot else None) or "Bağlı değil",
        "channel_id": str(getattr(bot, "channel_id", 0)) if bot else "0",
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
            "channel_id": str(cmds.get("curse", {}).get("customChannel", {}).get("channelId") or cmds.get("pray", {}).get("customChannel", {}).get("channelId") or 0),
            "channel_enabled": bool(cmds.get("curse", {}).get("customChannel", {}).get("enabled") or cmds.get("pray", {}).get("customChannel", {}).get("enabled")),
            "user_id": str((cmds.get("curse", {}).get("userid") or cmds.get("pray", {}).get("userid") or [""])[0]),
            "count_enabled": bool(cmds.get("pray", {}).get("count") or cmds.get("curse", {}).get("count")),
            "counts": pc_counts,
            "channel_name": _resolve_discord_channel_name(cmds.get("curse", {}).get("customChannel", {}).get("channelId") or cmds.get("pray", {}).get("customChannel", {}).get("channelId") or 0),
            "user_name": _resolve_discord_user_name((cmds.get("curse", {}).get("userid") or cmds.get("pray", {}).get("userid") or [""])[0]),
            "count_names": {str(k): _resolve_discord_channel_name(k) for k in (pc_counts or {}).keys()},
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
@app.route("/api/pray/history", methods=["GET"])
@_login_required_api
def api_pray_history():
    it = _read_json(PRAYLOG_FILE, [])
    return jsonify({"ok": True, "items": list(reversed(it[-500:])) if isinstance(it, list) else []})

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
        kind = str(body.get("kind", "pray")).strip().lower()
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
        counts.setdefault(cid, {})
        counts[cid][kind] = val
        _write_json(PRAYCOUNT_FILE, counts)
        for b in bot_clients:
            looper = b.get_cog("Looper")
            if looper:
                if hasattr(looper, "pc_counts") and isinstance(looper.pc_counts, dict):
                    looper.pc_counts.setdefault(cid, {})[kind] = val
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
@app.route("/api/config/export")
def api_config_export():
    if "user" not in session:
        return jsonify({"ok": False, "error": "Unauthorized"}), 401
    p = Path("config/settings.json")
    data = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    return app.response_class(
        response=json.dumps(data, indent=4, ensure_ascii=False) + "\n",
        status=200,
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=ridowo_settings_backup.json"},
    )

@app.route("/api/config/import", methods=["POST"])
def api_config_import():
    if "user" not in session:
        return jsonify({"ok": False, "error": "Unauthorized"}), 401
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "commands" not in data or not isinstance(data.get("commands"), dict):
        return jsonify({"ok": False, "error": "Invalid settings schema (missing commands)"}), 400
    Path("config/settings.json").write_text(
        json.dumps(data, indent=4, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    reloaded = _reload_settings_in_memory()
    return jsonify({"ok": True, "reloaded": reloaded, "message": "Settings imported and reloaded." if reloaded else "Settings imported. Restart bot if needed."})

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


# --- RIDOWO_NAME_AND_CHANNELS ---
SAVED_CHANNELS_FILE = os.path.join("utils", "data", "saved_channels.json")
_NAME_CACHE = {"ch": {}, "usr": {}}

def _resolve_discord_channel_name(cid):
    s = str(cid or "").strip()
    if not s.isdigit() or s == "0":
        return ""
    now = time.time()
    cached = _NAME_CACHE["ch"].get(s)
    if cached and (now - cached[1]) < (600 if cached[0] else 60):
        return cached[0]
    name = ""
    for b in bot_clients:
        try:
            ch = b.get_channel(int(s))
            if ch and getattr(ch, "name", None):
                name = "#" + ch.name
                break
            if hasattr(b, "loop") and b.loop.is_running():
                fut = asyncio.run_coroutine_threadsafe(b.fetch_channel(int(s)), b.loop)
                ch = fut.result(timeout=2.0)
                if ch and getattr(ch, "name", None):
                    name = "#" + ch.name
                    break
        except Exception:
            pass
    _NAME_CACHE["ch"][s] = (name, now)
    return name

def _resolve_discord_user_name(uid):
    s = str(uid or "").strip().strip("<@!>")
    if not s.isdigit() or s == "0":
        return ""
    now = time.time()
    cached = _NAME_CACHE["usr"].get(s)
    if cached and (now - cached[1]) < (600 if cached[0] else 60):
        return cached[0]
    name = ""
    for b in bot_clients:
        try:
            u = b.get_user(int(s))
            if not u and hasattr(b, "loop") and b.loop.is_running():
                fut = asyncio.run_coroutine_threadsafe(b.fetch_user(int(s)), b.loop)
                u = fut.result(timeout=2.0)
            if u:
                nm = getattr(u, "display_name", None) or getattr(u, "name", "")
                if nm:
                    name = "@" + nm
                    break
        except Exception:
            pass
    _NAME_CACHE["usr"][s] = (name, now)
    return name

def _load_channels_store():
    d = _read_json(SAVED_CHANNELS_FILE, {"saved": [], "recent": []})
    if not isinstance(d, dict):
        d = {"saved": [], "recent": []}
    d.setdefault("saved", [])
    d.setdefault("recent", [])
    return d

def _record_recent_channel(cid):
    s = str(cid or "").strip()
    if not s.isdigit() or s == "0":
        return
    store = _load_channels_store()
    nm = _resolve_discord_channel_name(s)
    recent = [x for x in store["recent"] if str(x.get("id")) != s]
    recent.insert(0, {"id": s, "name": nm, "ts": int(time.time())})
    store["recent"] = recent[:10]
    _write_json(SAVED_CHANNELS_FILE, store)

@app.route("/api/channels", methods=["GET", "POST"])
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


# --- RIDOWO_V2_FEATURES ---
LOGIN_HISTORY_FILE = os.path.join("utils", "data", "login_history.json")
SLEEP_SCHED_FILE = os.path.join("utils", "data", "sleep_schedule.json")
_LOGIN_FAILS_V2 = {}
_AUTO_SLEEP_STATE = {"active": False, "last_captcha_ts": None, "prev_captcha": False}

def _client_ip():
    return (request.headers.get("CF-Connecting-IP") or request.headers.get("X-Forwarded-For", "").split(",")[0].strip() or request.remote_addr or "unknown")

def _is_ip_locked(ip):
    rec = _LOGIN_FAILS_V2.get(ip)
    if not rec:
        return False, 0
    fails, ts = rec
    rem = int(60 - (time.time() - ts))
    if fails >= 5 and rem > 0:
        return True, rem
    if rem <= 0:
        _LOGIN_FAILS_V2.pop(ip, None)
    return False, 0

def _log_login(user, ok, ip):
    hist = _read_json(LOGIN_HISTORY_FILE, [])
    if not isinstance(hist, list):
        hist = []
    hist.insert(0, {"user": str(user), "ok": bool(ok), "ip": str(ip), "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
    _write_json(LOGIN_HISTORY_FILE, hist[:20])

def _in_time_window(now_hm, start_hm, end_hm):
    if start_hm == end_hm:
        return False
    if start_hm < end_hm:
        return start_hm <= now_hm < end_hm
    return now_hm >= start_hm or now_hm < end_hm

def _sleep_scheduler_loop():
    while True:
        try:
            cfg = _read_json(SLEEP_SCHED_FILE, {"enabled": False, "start": "03:00", "end": "08:00"})
            if cfg.get("enabled") and bot_clients:
                now_hm = datetime.now().strftime("%H:%M")
                should = _in_time_window(now_hm, cfg.get("start", "03:00"), cfg.get("end", "08:00"))
                if should and not _AUTO_SLEEP_STATE["active"]:
                    for b in bot_clients:
                        st = getattr(getattr(b, "ch", None), "command_handler_status", None)
                        if st and not st.sleep:
                            st.sleep = True
                    _AUTO_SLEEP_STATE["active"] = True
                elif not should and _AUTO_SLEEP_STATE["active"]:
                    for b in bot_clients:
                        st = getattr(getattr(b, "ch", None), "command_handler_status", None)
                        if st:
                            st.sleep = False
                    _AUTO_SLEEP_STATE["active"] = False
        except Exception:
            pass
        time.sleep(30)

threading.Thread(target=_sleep_scheduler_loop, daemon=True).start()

@app.route("/api/security", methods=["GET"])
@_login_required_api
def api_security():
    hist = _read_json(LOGIN_HISTORY_FILE, [])
    return jsonify({"ok": True, "history": hist if isinstance(hist, list) else []})

@app.route("/api/security/logout_all", methods=["POST"])
@_login_required_api
def api_logout_all():
    new_key = secrets.token_hex(32)
    os.makedirs(os.path.dirname(SECRET_FILE), exist_ok=True)
    with open(SECRET_FILE, "w", encoding="utf-8") as f:
        f.write(new_key)
    app.secret_key = new_key
    session.clear()
    return jsonify({"ok": True, "message": "Tum oturumlar kapatildi."})

@app.route("/api/schedule", methods=["GET", "POST"])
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

@app.route("/api/stats", methods=["GET"])
@_login_required_api
def api_stats():
    counts = {"hunt": 0, "battle": 0, "pray": 0, "curse": 0, "gamble": 0}
    hourly = [0] * 24
    for entry in list(website_logs):
        txt = str(entry).lower()
        hit = False
        if "hunt" in txt and "huntbot" not in txt:
            counts["hunt"] += 1; hit = True
        elif "battle" in txt:
            counts["battle"] += 1; hit = True
        elif "pray" in txt:
            counts["pray"] += 1; hit = True
        elif "curse" in txt:
            counts["curse"] += 1; hit = True
        elif any(k in txt for k in ("coinflip", "slots", "blackjack")):
            counts["gamble"] += 1; hit = True
        if hit:
            import re as _re
            m = _re.search(r"\b([01]\d|2[0-3]):[0-5]\d", txt)
            if m:
                hourly[int(m.group(1))] += 1
    bot = _get_bot()
    us = getattr(bot, "user_status", None) if bot else None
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


# --- RIDOWO_UPGRADES_V3 ---
_LOG_SUBSCRIBERS = []
_LOG_SUB_LOCK = threading.Lock()
DB_FILE = os.path.join("utils", "data", "db.sqlite")

_orig_website_append = website_append
def website_append(content):
    _orig_website_append(content)
    with _LOG_SUB_LOCK:
        dead = []
        for q in _LOG_SUBSCRIBERS:
            try:
                q.put_nowait(content)
            except Exception:
                dead.append(q)
        for q in dead:
            _LOG_SUBSCRIBERS.remove(q)

@app.route("/api/logs/clear", methods=["POST"])
@_login_required_api
def api_logs_clear():
    website_logs.clear()
    return jsonify({"ok": True})

@app.route("/api/logs/download")
@_login_required_api
def api_logs_download():
    lines = [_strip_html(x) for x in list(website_logs)]
    body = "\n".join(lines) + "\n"
    return Response(
        body,
        mimetype="text/plain; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=ridowo_logs.txt"},
    )

@app.route("/api/logs/stream")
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
    return Response(gen(), mimetype="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

@app.route("/api/bots/select", methods=["POST"])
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

@app.route("/api/stats/db", methods=["GET"])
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


# --- RIDOWO_RELAY_SETTINGS ---
RELAY_FILE = os.path.join("utils", "data", "relay.json")

@app.route("/api/relay", methods=["GET", "POST"])
@_login_required_api
def api_relay():
    default_url = "wss://ridowo-relay.yilmazridvan010.workers.dev/_relay/ws"
    data = _read_json(RELAY_FILE, {})
    if not isinstance(data, dict):
        data = {}
    if request.method == "GET":
        key = str(data.get("device_key") or "")
        return jsonify({
            "ok": True,
            "username": str(data.get("username") or ""),
            "relay_url": str(data.get("relay_url") or default_url),
            "local_port": int(data.get("local_port") or 1200),
            "device_key_set": bool(key),
            "device_key_preview": (key[:6] + "…") if len(key) > 6 else "",
        })
    body = request.get_json(silent=True) or {}
    username = str(body.get("username", data.get("username", ""))).strip().lower()
    relay_url = str(body.get("relay_url", data.get("relay_url", default_url))).strip()
    if not relay_url.startswith(("ws://", "wss://")):
        return jsonify({"ok": False, "error": "Relay URL ws:// veya wss:// ile baslamali."}), 400
    try:
        local_port = int(body.get("local_port", data.get("local_port", 1200)))
    except Exception:
        return jsonify({"ok": False, "error": "Gecersiz port."}), 400
    key = str(data.get("device_key") or "")
    if body.get("regen_key") or len(key) < 16:
        key = secrets.token_hex(24)
    new_cfg = {
        "username": username,
        "relay_url": relay_url,
        "local_port": local_port,
        "device_key": key,
    }
    _write_json(RELAY_FILE, new_cfg)
    return jsonify({
        "ok": True,
        "username": username,
        "relay_url": relay_url,
        "local_port": local_port,
        "device_key_preview": key[:6] + "…",
        "message": "Relay ayarlari kaydedildi (yeni ayarlar sonraki baglantida aktif olur).",
    })


# --- RIDOWO_WEBHOOK_FEED ---
website_webhooks = []

def website_append_webhook(payload):
    if not isinstance(payload, dict):
        entry = {"title": "Webhook", "body": _strip_html(str(payload)), "ts": datetime.now().strftime("%H:%M:%S")}
    else:
        title = ""
        body_parts = []
        color = ""
        embeds = payload.get("embeds") or []
        if embeds and isinstance(embeds, list) and isinstance(embeds[0], dict):
            e0 = embeds[0]
            title = _strip_html(str(e0.get("title") or ""))
            desc = _strip_html(str(e0.get("description") or ""))
            if desc:
                body_parts.append(desc)
            for f in (e0.get("fields") or []):
                if isinstance(f, dict):
                    fn = _strip_html(str(f.get("name") or ""))
                    fv = _strip_html(str(f.get("value") or ""))
                    if fn or fv:
                        body_parts.append(f"{fn}: {fv}" if fn else fv)
            cval = e0.get("color")
            if isinstance(cval, int):
                color = f"#{cval:06x}"
        content = _strip_html(str(payload.get("content") or ""))
        if content:
            body_parts.insert(0, content)
        entry = {
            "title": title or "Webhook",
            "body": " · ".join(body_parts)[:500],
            "color": color,
            "ts": datetime.now().strftime("%H:%M:%S"),
        }
    website_webhooks.append(entry)
    if len(website_webhooks) > 100:
        website_webhooks.pop(0)

@app.route("/api/webhooks")
@_login_required_api
def api_webhooks():
    return jsonify({"ok": True, "items": list(reversed(website_webhooks[-60:]))})

@app.route("/api/webhooks/clear", methods=["POST"])
@_login_required_api
def api_webhooks_clear():
    website_webhooks.clear()
    return jsonify({"ok": True})


# --- RIDOWO_BROWSER_BRIDGE ---
BRIDGE_FILE = os.path.join("utils", "data", "bridge.json")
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

@app.route("/api/bridge/info", methods=["GET"])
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

@app.route("/api/bridge/state", methods=["GET"])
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

@app.route("/api/bridge/heartbeat", methods=["POST"])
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
        if "website_append_webhook" in globals():
            website_append_webhook({"embeds": [{"title": "⚠️ Captcha (Browser Bridge)", "description": "Tarayıcı oturumunda captcha algılandı.", "color": 0xef4444}]})
    bot = _get_bot()
    st = getattr(getattr(bot, "ch", None), "command_handler_status", None) if bot else None
    return jsonify({
        "ok": True,
        "state": {
            "sleep": bool(getattr(st, "sleep", False)) if st else False,
            "pray_sleep": bool(getattr(st, "pray_sleep", False)) if st else False,
            "captcha": bool(getattr(st, "captcha", False)) if st else False,
            "language": get_language(),
        }
    })


# --- RIDOWO_BRIDGE_DYNAMIC_INSTALLER ---
@app.route("/bridge/install.user.js")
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


# --- RIDOWO_BRIDGE_SESSION ---
@app.route("/api/bridge/session", methods=["POST"])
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


# --- RIDOWO_PUBLIC_USERSCRIPT_PAGE ---
@app.route("/tampermonkey")
@app.route("/install")
def tampermonkey_page():
    return render_template("tampermonkey.html")


@app.route("/channels")
@_login_required_page
def channels_page():
    return render_template("channels.html", active="channels")

@app.route("/api/channel_switcher", methods=["GET", "POST"])
@_login_required_api
def api_channel_switcher():
    gp = os.path.join("config", "global_settings.json")
    gc = _read_json(gp, {})
    cs = gc.setdefault("channelSwitcher", {"enabled": False, "allUsers": {"channels": []}, "users": [], "interval": [20, 40]})
    if request.method == "POST":
        b = request.get_json(silent=True) or {}
        cs["enabled"] = bool(b.get("enabled", cs.get("enabled", False)))
        iv = b.get("interval")
        if isinstance(iv, list) and len(iv) == 2:
            a, c = max(1, int(iv[0])), max(1, int(iv[1])); cs["interval"] = [min(a, c), max(a, c)]
        if "channels" in b:
            cs.setdefault("allUsers", {})["channels"] = [int(x) for x in b["channels"] if str(x).strip().isdigit()]
        _write_json(gp, gc); _reload_settings_in_memory()
    return jsonify({"ok": True, "channelSwitcher": cs})
