import os
import secrets
from datetime import datetime
from pathlib import Path

from flask import (
    Blueprint,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from utils.constants import DEFAULT_RELAY_WS_URL
from utils.i18n import get_language, list_languages, set_language, t
from website.state import (
    LOGIN_HISTORY_FILE,
    RELAY_FILE,
    SECRET_FILE,
    USERS_FILE,
    _check_csrf,
    _clear_login_fail,
    _client_ip,
    _ensure_default_user,
    _is_ip_locked,
    _load_users,
    _log_login,
    _login_required_api,
    _read_json,
    _record_login_fail,
    _write_json,
    app,
)

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/api/language", methods=["GET", "POST"])
def api_language():
    if request.method == "POST":
        if not session.get("user"):
            return jsonify({"ok": False, "error": "Oturum gerekli"}), 401
        if not _check_csrf():
            return jsonify({"ok": False, "error": "CSRF doğrulaması başarısız"}), 403
        data = request.get_json(silent=True) or {}
        code = str(data.get("language", "")).strip().lower()
        if not set_language(code, persist=True):
            return jsonify({"ok": False, "error": f"Unknown language: {code}"}), 400
        return jsonify({"ok": True, "language": get_language(), "languages": list_languages()})
    return jsonify({"ok": True, "language": get_language(), "languages": list_languages()})


@auth_bp.route("/api/accounts/add", methods=["POST"])
@_login_required_api
def api_accounts_add():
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


@auth_bp.route("/login", methods=["GET", "POST"])
def login_page():
    _ensure_default_user()
    if request.method == "GET":
        if session.get("user"):
            return redirect(url_for("bot.dashboard_page"))
        return render_template("login.html", error=None)

    ip = _client_ip()
    locked, rem = _is_ip_locked(ip)
    if locked:
        return render_template("login.html", error=t("web.login_locked", sec=rem)), 429

    username = (request.form.get("username") or "").strip()
    pw = request.form.get("password") or ""
    users = _load_users()
    user_rec = users.get(username)
    pw_hash = user_rec.get("password_hash", "") if isinstance(user_rec, dict) else str(user_rec or "")
    if not user_rec or not pw_hash or not check_password_hash(pw_hash, pw):
        _record_login_fail(ip)
        _log_login(username or "?", False, ip)
        return render_template("login.html", error=t("web.login_err")), 401

    _clear_login_fail(ip)
    _log_login(username, True, ip)
    session["user"] = username
    return redirect(url_for("bot.dashboard_page"))


@auth_bp.route("/logout")
def logout_page():
    session.clear()
    return redirect(url_for("auth.login_page"))


@auth_bp.route("/tampermonkey")
@auth_bp.route("/install")
def tampermonkey_page():
    return render_template("tampermonkey.html")


@auth_bp.route("/api/account", methods=["POST"])
@_login_required_api
def api_account():
    body = request.get_json(silent=True) or {}
    cur_user = session.get("user")
    old_pw = body.get("old_password") or ""
    new_user = (body.get("new_username") or cur_user).strip()
    new_pw = body.get("new_password") or ""

    users = _load_users()
    rec = users.get(cur_user)
    rec_hash = rec.get("password_hash", "") if isinstance(rec, dict) else str(rec or "")
    if not rec or not rec_hash or not check_password_hash(rec_hash, old_pw):
        return jsonify({"ok": False, "error": "Mevcut şifre yanlış."}), 400
    if not new_user:
        return jsonify({"ok": False, "error": "Kullanıcı adı boş olamaz."}), 400
    if len(new_pw) > 0 and len(new_pw) < 4:
        return jsonify({"ok": False, "error": "Yeni şifre en az 4 karakter olmalı."}), 400

    pw_hash = generate_password_hash(new_pw) if new_pw else rec_hash
    if new_user != cur_user:
        users.pop(cur_user, None)
    users[new_user] = {
        "password_hash": pw_hash,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    _write_json(USERS_FILE, users)
    session["user"] = new_user
    return jsonify({"ok": True, "username": new_user})


@auth_bp.route("/api/security", methods=["GET"])
@_login_required_api
def api_security():
    hist = _read_json(LOGIN_HISTORY_FILE, [])
    return jsonify({"ok": True, "history": hist if isinstance(hist, list) else []})


@auth_bp.route("/api/security/logout_all", methods=["POST"])
@_login_required_api
def api_logout_all():
    new_key = secrets.token_hex(32)
    os.makedirs(os.path.dirname(SECRET_FILE), exist_ok=True)
    with open(SECRET_FILE, "w", encoding="utf-8") as f:
        f.write(new_key)
    app.secret_key = new_key
    session.clear()
    return jsonify({"ok": True, "message": "Tüm oturumlar kapatıldı."})


@auth_bp.route("/api/relay", methods=["GET", "POST"])
@_login_required_api
def api_relay():
    data = _read_json(RELAY_FILE, {})
    if not isinstance(data, dict):
        data = {}
    if request.method == "GET":
        key = str(data.get("device_key") or "")
        return jsonify({
            "ok": True,
            "username": str(data.get("username") or ""),
            "relay_url": str(data.get("relay_url") or DEFAULT_RELAY_WS_URL),
            "local_port": int(data.get("local_port") or 1200),
            "device_key_set": bool(key),
            "device_key_preview": (key[:6] + "…") if len(key) > 6 else "",
        })
    body = request.get_json(silent=True) or {}
    username = str(body.get("username", data.get("username", ""))).strip().lower()
    relay_url = str(body.get("relay_url", data.get("relay_url", DEFAULT_RELAY_WS_URL))).strip()
    if not relay_url.startswith(("ws://", "wss://")):
        return jsonify({"ok": False, "error": "Relay URL ws:// veya wss:// ile baslamali."}), 400
    try:
        local_port = int(body.get("local_port", data.get("local_port", 1200)))
    except Exception:
        return jsonify({"ok": False, "error": "Gecersiz port."}), 400
    if not (1 <= local_port <= 65535):
        return jsonify({"ok": False, "error": "Port 1-65535 arasinda olmali."}), 400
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
