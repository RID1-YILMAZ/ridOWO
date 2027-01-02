import json
from types import SimpleNamespace

import pytest
from werkzeug.security import generate_password_hash

from website import state as web_state
from website.website import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir(parents=True)
    (tmp_path / "utils" / "data").mkdir(parents=True)

    (tmp_path / "config" / "web_users.json").write_text(
        json.dumps({"tester": {"password_hash": generate_password_hash("secret123")}}),
        encoding="utf-8",
    )
    (tmp_path / "config" / "settings.json").write_text(
        json.dumps({
            "commands": {
                "pray": {"enabled": True, "userid": [777], "customChannel": {"enabled": False, "channelId": 0}, "count": True},
                "curse": {"enabled": False, "userid": [777], "customChannel": {"enabled": False, "channelId": 0}, "count": False},
                "battle": {"notifyStreakLoss": True},
                "autoHuntBot": {"cashToSpend": 1000},
            }
        }),
        encoding="utf-8",
    )
    (tmp_path / "config" / "global_settings.json").write_text(
        json.dumps({"channelSwitcher": {"enabled": False, "allUsers": {"channels": []}, "users": [], "interval": [20, 40]}}),
        encoding="utf-8",
    )

    fake_status = SimpleNamespace(sleep=False, pray_sleep=False, captcha=False)
    fake_bot = SimpleNamespace(
        username="tester_bot",
        channel_id=123456789,
        stats=SimpleNamespace(net_earnings=420, balance=15000),
        ch=SimpleNamespace(command_handler_status=fake_status),
        get_cog=lambda name: None,
        get_channel=lambda cid: SimpleNamespace(name="owo-grind") if cid == 123456789 else None,
        get_user=lambda uid: SimpleNamespace(display_name="TargetUser", name="target"),
    )

    web_state.bot_clients.clear()
    web_state.bot_clients.append(fake_bot)
    web_state._LOGIN_FAILS.clear()
    app.config["TESTING"] = True
    app.secret_key = "test-secret-key"

    with app.test_client() as c:
        yield c

    web_state.bot_clients.clear()


def test_login_and_status_and_stats(client):
    res = client.get("/api/status")
    assert res.status_code == 401

    bad = client.post("/login", data={"username": "tester", "password": "wrong"})
    assert bad.status_code == 401

    ok = client.post("/login", data={"username": "tester", "password": "secret123"}, follow_redirects=False)
    assert ok.status_code == 302

    st = client.get("/api/status").get_json()
    assert st["ok"] is True
    assert st["channel_name"] == "#owo-grind"

    stats = client.get("/api/stats").get_json()
    assert stats["net_earnings"] == 420
    assert stats["balance"] == 15000


def test_control_pray_and_config_validation(client):
    client.post("/login", data={"username": "tester", "password": "secret123"})

    r1 = client.post("/api/control", json={"action": "main_toggle"}).get_json()
    assert r1["sleep"] is True

    r2 = client.post("/api/bots/control_all", json={"action": "wake_all"}).get_json()
    assert r2["sleep"] is False

    pr = client.post("/api/pray", json={"action": "set_count", "channel_id": "123456789", "kind": "pray", "value": 12}).get_json()
    assert pr["ok"] is True
    assert pr["counts"]["123456789"]["pray:777"] == 12

    bad_cfg = client.post("/api/config", json={"key": "commands.autoHuntBot.cashToSpend", "value": -5})
    assert bad_cfg.status_code == 400
