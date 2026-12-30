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
