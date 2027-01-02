import logging
import sys
import threading
import time
from datetime import datetime

from website import state as _state
from website.routes_auth import auth_bp
from website.routes_bot import bot_bp
from website.routes_bridge import bridge_bp
from website.state import (
    _AUTO_SLEEP_STATE,
    SLEEP_SCHED_FILE,
    _ensure_default_user,
    _load_or_create_secret,
    _read_json,
    app,
    bot_clients,
    register_bot,
    website_append,
    website_append_webhook,
)

if "auth" not in app.blueprints:
    app.register_blueprint(auth_bp)
if "bot" not in app.blueprints:
    app.register_blueprint(bot_bp)
if "bridge" not in app.blueprints:
    app.register_blueprint(bridge_bp)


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


_SCHED_STARTED = False


def web_start(port, should_host, ver, paswd):
    global _SCHED_STARTED
    _state.legacy_password = paswd
    _state.version = ver
    app.secret_key = _load_or_create_secret()
    _ensure_default_user()

    if not _SCHED_STARTED:
        _SCHED_STARTED = True
        threading.Thread(target=_sleep_scheduler_loop, daemon=True).start()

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


__all__ = [
    "app",
    "bot_clients",
    "register_bot",
    "web_start",
    "website_append",
    "website_append_webhook",
]
