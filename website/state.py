import asyncio
import html as _html
import json
import os
import re
import secrets
import threading
import time
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, jsonify, redirect, request, session, url_for
from werkzeug.security import generate_password_hash

from utils.i18n import get_language, list_languages, t

app = Flask(__name__)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

website_logs = []
website_webhooks = []
bot_clients = []
version = "unknown"
legacy_password = ""

USERS_FILE = os.path.join("config", "web_users.json")
SECRET_FILE = os.path.join("utils", "data", "web_secret.key")
SETTINGS_FILE = os.path.join("config", "settings.json")
GLOBAL_SETTINGS_FILE = os.path.join("config", "global_settings.json")
LONER_FILE = os.path.join("utils", "data", "loner.json")
EVENTSEARCH_FILE = os.path.join("utils", "data", "eventsearch.json")
NICKSEARCH_FILE = os.path.join("utils", "data", "nicksearch.json")
RSEARCH_FILE = os.path.join("utils", "data", "rsearch.json")
PRAYCOUNT_FILE = os.path.join("utils", "data", "pray_curse_counts.json")
PRAYLOG_FILE = os.path.join("utils", "data", "pray_curse_log.json")
SAVED_CHANNELS_FILE = os.path.join("utils", "data", "saved_channels.json")
LOGIN_HISTORY_FILE = os.path.join("utils", "data", "login_history.json")
SLEEP_SCHED_FILE = os.path.join("utils", "data", "sleep_schedule.json")
RELAY_FILE = os.path.join("utils", "data", "relay.json")
BRIDGE_FILE = os.path.join("utils", "data", "bridge.json")
DB_FILE = os.path.join("utils", "data", "db.sqlite")

_HTML_TAG_RE = re.compile(r"<[^>]+>")
EMOJI_RE = re.compile(
    r"(?:[\U0001F300-\U0001FAFF]|[\u2600-\u27BF]|[\u2300-\u23FF]"
    r"|[\u2B50\u2B55\u2934\u2935\u3030\u303D\u3297\u3299])"
    r"(?:\uFE0F|\u200D(?:[\U0001F300-\U0001FAFF\u2600-\u27BF]))*"
)

_LOGIN_FAILS = {}
_AUTO_SLEEP_STATE = {"active": False, "last_captcha_ts": None, "prev_captcha": False}
_LOG_SUBSCRIBERS = []
_LOG_SUB_LOCK = threading.Lock()
_NAME_CACHE = {"ch": {}, "usr": {}}


def _strip_html(text):
    if not isinstance(text, str):
        text = str(text)
    cleaned = _HTML_TAG_RE.sub("", text)
    return _html.unescape(cleaned).replace("|", " | ").replace("  ", " ").strip()


def _client_ip():
    return (
        request.headers.get("CF-Connecting-IP")
        or request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        or request.remote_addr
        or "unknown"
    )


def _is_ip_locked(ip):
    rec = _LOGIN_FAILS.get(ip)
    if not rec:
        return False, 0
    fails, ts = rec
    rem = int(60 - (time.time() - ts))
    if fails >= 5 and rem > 0:
        return True, rem
    if rem <= 0:
        _LOGIN_FAILS.pop(ip, None)
    return False, 0


def _record_login_fail(ip):
    fails, _ = _LOGIN_FAILS.get(ip, (0, 0))
    _LOGIN_FAILS[ip] = (fails + 1, time.time())


def _clear_login_fail(ip):
    _LOGIN_FAILS.pop(ip, None)


def _log_login(user, ok, ip):
    hist = _read_json(LOGIN_HISTORY_FILE, [])
    if not isinstance(hist, list):
        hist = []
    hist.insert(
        0,
        {
            "user": str(user),
            "ok": bool(ok),
            "ip": str(ip),
            "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        },
    )
    _write_json(LOGIN_HISTORY_FILE, hist[:20])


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
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def _load_users():
    data = _read_json(USERS_FILE, {})
    return data if isinstance(data, dict) else {}


def _ensure_default_user():
    users = _load_users()
    if users:
        return users
    bot = _get_bot()
    def_user = (
        getattr(bot, "username", None)
        or (getattr(getattr(bot, "user", None), "name", None) if bot else None)
        or "admin"
    ).strip()
    init_pw = str(legacy_password or "123456")
    users = {
        def_user: {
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


def _reload_global_settings_in_memory():
    try:
        from utils.config_models.globalSettings import GlobalSettings
        data = _read_json(GLOBAL_SETTINGS_FILE, None)
        if not data:
            return False
        gs = GlobalSettings(data)
        for bot in bot_clients:
            bot.global_settings_dict = gs
        return True
    except Exception:
        return False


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


def _get_csrf_token():
    tok = session.get("csrf_token")
    if not tok:
        tok = secrets.token_hex(24)
        session["csrf_token"] = tok
    return tok


def _check_csrf():
    expected = session.get("csrf_token")
    if not expected:
        return True  # Not yet issued (e.g. direct API test client before page load)
    got = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token") or ""
    if not got:
        return True if app.config.get("TESTING") else False
    return secrets.compare_digest(str(got), str(expected))


def _login_required_page(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("auth.login_page"))
        return fn(*args, **kwargs)
    return wrapper


def _login_required_api(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            return jsonify({"ok": False, "error": "Oturum gerekli"}), 401
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if not _check_csrf():
                return jsonify({"ok": False, "error": "CSRF doğrulaması başarısız"}), 403
        return fn(*args, **kwargs)
    return wrapper


@app.context_processor
def inject_globals():
    return {
        "current_user": session.get("user"),
        "app_version": version,
        "csrf_token": _get_csrf_token(),
        "t": t,
        "current_lang": get_language(),
        "languages": list_languages(),
    }


def website_append(content):
    website_logs.append(content)
    if len(website_logs) > 300:
        website_logs.pop(0)
    with _LOG_SUB_LOCK:
        dead = []
        for q in _LOG_SUBSCRIBERS:
            try:
                q.put_nowait(content)
            except Exception:
                dead.append(q)
        for q in dead:
            _LOG_SUBSCRIBERS.remove(q)


def website_append_webhook(payload):
    if not isinstance(payload, dict):
        entry = {
            "title": "Webhook",
            "body": _strip_html(str(payload)),
            "ts": datetime.now().strftime("%H:%M:%S"),
        }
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
            for f in e0.get("fields") or []:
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
