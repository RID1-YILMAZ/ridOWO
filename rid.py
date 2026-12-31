# This file is part of ridOWO.
#
# Copyright (c) 2024-present EchoQuill
#
# Portions of this file are based on code by EchoQuill, licensed under the
# GNU General Public License v3.0 (GPL-3.0).
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

# Standard Library
import argparse
import os
import signal
import sys
import threading

# Third-Party Libraries
import discord
from discord import SyncWebhook

import core.client as client

# Local
import utils.system as syst
from core.bot_runner import fetch_json, run_bots
from utils.captcha_solver.yescaptcha import captchaClient
from utils.constants import owo_dusk_api, owo_panel, version
from utils.i18n import t
from utils.database import create_database
from utils.errors import suppress_and_log, suppress_and_log_block
from utils.loader import (
    captcha_settings_dict,
    global_settings_dict,
    misc_dict,
)
from utils.quest_helper.quest import QuestHandler
from utils.runtime_handler import start_runtime_loop
from utils.webhook import webhookSender
from website import web_start



def _startup_healthcheck_and_backup():
    import json as _json, shutil as _shutil
    from datetime import datetime as _dt
    from pathlib import Path as _Path

    cfg_files = [
        "config/settings.json",
        "config/global_settings.json",
        "config/misc.json",
        "config/web_users.json",
    ]
    for fp in cfg_files:
        p = _Path(fp)
        if not p.is_file():
            continue
        try:
            _json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[HEALTHCHECK] BOZUK JSON: {fp} -> {e}")

    tok_p = _Path("tokens.txt")
    if not tok_p.is_file():
        print("[HEALTHCHECK] UYARI: tokens.txt bulunamadi!")
    else:
        valid = 0
        for idx, line in enumerate(tok_p.read_text(encoding="utf-8").splitlines(), 1):
            ln = line.strip()
            if not ln or ln.startswith("#"):
                continue
            parts = ln.split()
            if len(parts) < 2 or len(parts[0]) < 20 or not parts[1].isdigit():
                print(f"[HEALTHCHECK] UYARI: tokens.txt satir {idx} hatali formatta.")
            else:
                valid += 1
        if valid == 0:
            print("[HEALTHCHECK] UYARI: tokens.txt icinde gecerli hesap bulunamadi!")

    bdir = _Path("backup")
    bdir.mkdir(exist_ok=True)
    ts = _dt.now().strftime("%Y%m%d_%H%M%S")
    targets = ["config/settings.json", "config/global_settings.json", "config/web_users.json", "utils/data/db.sqlite"]
    for fp in targets:
        src = _Path(fp)
        if not src.is_file():
            continue
        dst = bdir / f"{src.name}.{ts}.bak"
        try:
            _shutil.copy2(src, dst)
            old_baks = sorted(bdir.glob(f"{src.name}.*.bak"), key=lambda x: x.stat().st_mtime, reverse=True)
            for ob in old_baks[5:]:
                try:
                    ob.unlink()
                except Exception:
                    pass
        except Exception as e:
            print(f"[BACKUP] {fp} yedeklenemedi: {e}")

def handle_sigint(signal_number, frame):
    print("\nCtrl+C detected. stopping code!")
    os._exit(0)


@suppress_and_log("Setup Service")
def setup_and_start_services():
    # clear console
    syst.system.clear()

    if not misc_dict["console"]["compactMode"]:
        syst.system.console.print(owo_panel)
        syst.system.console.rule(f"[bold red]{t('errors.version_label', ver=version)}", style="red")

    # Sets up CTRL+C detection
    signal.signal(signal.SIGINT, handle_sigint)

    # Start battery check service
    syst.battery.start_battery_check()

    _startup_healthcheck_and_backup()

    # Create database or modify if required
    create_database()

    # Weekly runtime thread
    start_runtime_loop()

    # Start website if enabled
    if global_settings_dict.website.enabled:
        # Start website
        web_thread = threading.Thread(
            target=web_start,
            args=(
                global_settings_dict.website.port,
                global_settings_dict.website.enableHost,
                version,
                global_settings_dict.website.password,
            ),
        )
        web_thread.start()
        # get ip
        ip = syst.system.get_local_ip()
        syst.system.print_box(
            t("startup.dashboard_label", ip=ip, port=global_settings_dict.website.port).center(
                syst.system.console_width - 2
            ),
            "red",
        )


@suppress_and_log("Version Check")
def notify_version_changes():
    if not owo_dusk_api:
        return
    # Detect updates and notify
    version_json = fetch_json(f"{owo_dusk_api}/version.json", "version info")
    if syst.system.compare_versions(version, version_json["version"]):
        syst.system.print_box(
            f"""Update Detected - {version_json["version"]}
    Changelog:
        {version_json["changelog"]}""",
            "bold gold3",
        )
        syst.notification.notify(
            f"Content: {version_json['changelog']}",
            f"New Update detected: {version_json['version']}",
        )
        if version_json["important_update"]:
            syst.system.print_box(
                "It is recommended to update....", "bold light_yellow3"
            )


@suppress_and_log("Ask To Star Repo")
def ask_to_star_repo():
    syst.system.console.print(
        "",
        style="navajo_white1",
    )

    if global_settings_dict.webhook.enabled:
        from utils.i18n import t as _t_wh
        webhook = SyncWebhook.from_url(global_settings_dict.webhook.webhookUrl)

        color = discord.Color(0xC48DC3)
        emb = discord.Embed(
            title=_t_wh("webhook.startup_title"),
            description=_t_wh("webhook.startup_desc"),
            color=color,
        )
        emb.set_thumbnail(
            url="https://cdn.discordapp.com/emojis/723856770249916447.gif"
        )

        webhook.send(embed=emb, username="ridOWO")



def resolve_channel_override():
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument(
        "-c",
        "--channel",
        dest="channel_id",
        default=None,
        help="tokens.txt dosyasını değiştirmeden kullanılacak Discord kanal ID'si",
    )
    parser.add_argument(
        "--no-prompt",
        action="store_true",
        help="Başlangıçta kanal ID sorma, doğrudan tokens.txt değerini kullan",
    )
    args, _ = parser.parse_known_args()

    raw_channel = args.channel_id or os.environ.get("OWO_CHANNEL_ID")

    if raw_channel is not None:
        raw_channel = raw_channel.strip()
        if raw_channel and not raw_channel.isdigit():
            syst.system.print_box(
                f"Geçersiz kanal ID: '{raw_channel}'. Sadece rakam girin.",
                "bold red",
            )
            sys.exit(1)
        return raw_channel or None

    if not args.no_prompt and sys.stdin.isatty():
        try:
            entered = input(
                "Kanal ID girin (tokens.txt dosyasındakini kullanmak için Enter): "
            ).strip()
        except EOFError:
            return None

        if not entered:
            return None
        while not entered.isdigit():
            print("Geçersiz kanal ID. Sadece rakam girin (veya varsayılan için Enter).")
            try:
                entered = input("Kanal ID: ").strip()
            except EOFError:
                return None
            if not entered:
                return None
        return entered

    return None


def load_tokens_and_channels(channel_override=None):
    tokens_and_channels = []
    with open("tokens.txt", "r", encoding="utf-8") as f:
        for line in f:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            parts = stripped.split()
            token = parts[0]
            default_channel = parts[1] if len(parts) > 1 else None
            channel_id = channel_override if channel_override else default_channel
            if not channel_id:
                syst.system.print_box(
                    "Kanal ID bulunamadı. --channel ile verin veya tokens.txt dosyasına ekleyin.",
                    "bold red",
                )
                sys.exit(1)
            tokens_and_channels.append([token, channel_id])
    return tokens_and_channels


def start_owodusk():
    syst.notification.notify(
        t("startup.starting_body"),
        t("startup.starting_title"),
    )
    # Start up tasks and services
    setup_and_start_services()

    # Version Check
    notify_version_changes()

    channel_override = resolve_channel_override()
    tokens_and_channels = load_tokens_and_channels(channel_override)
    token_len = len(tokens_and_channels)

    if channel_override:
        syst.system.print_box(
            f"-{token_len} token yüklendi. (Aktif kanal ID: {channel_override})".center(
                syst.system.console_width - 2
            ),
            "bold red",
        )
    else:
        syst.system.print_box(
            f"-{token_len} token yüklendi.".center(syst.system.console_width - 2),
            "bold red",
        )

    if misc_dict["news"] and owo_dusk_api:
        with suppress_and_log_block("Fetch News"):
            news_json = fetch_json(f"{owo_dusk_api}/news.json", "news")
            if news_json.get("available"):
                syst.system.print_box(
                    f"{news_json.get('content', 'no content found..? this is an error! should be safe to ignore')}".center(
                        syst.system.console_width - 2
                    ),
                    f"bold {news_json.get('color', 'white')}",
                    title=news_json.get("title", "???"),
                )

    if not misc_dict["console"]["hideStarRepoMessage"]:
        ask_to_star_repo()

    syst.system.console.rule(style="navy_blue")

    client.webhook_handler = webhookSender(global_settings_dict.webhook.webhookUrl)
    client.global_quest_handler = QuestHandler(api=global_settings_dict.ocrApi)
    client.hcaptcha_solver = None
    if (
        captcha_settings_dict["image_solver"]["enabled"]
        or captcha_settings_dict["hcaptcha_solver"]["enabled"]
    ):
        syst.system.console.print(
            "Be Warned, Captcha solving is not well tested.. You are using on your own risk..",
            style="orange_red1",
        )
        if captcha_settings_dict["hcaptcha_solver"]["enabled"]:
            # Setup hcaptcha solver..
            client.hcaptcha_solver = captchaClient(
                captcha_settings_dict["hcaptcha_solver"]["api_key"]
            )
            if client.hcaptcha_solver.balance == 0:
                syst.system.console.print(
                    "Yescaptcha API has no balance...",
                    style="orange_red1",
                )
                os._exit(0)
            else:
                bal = client.hcaptcha_solver.balance
                syst.system.console.print(
                    f"Yescaptcha API has a balance of {bal}, which is approximately {round(bal / 30)} hcaptcha solves.",
                    style="tan",
                )

    if (
        global_settings_dict.captcha.toastOrPopup
        and not syst.system.on_mobile
        and not misc_dict["hostMode"]
    ):
        # In MacOS, for Popup to work correctly, it must be ran through
        # The main loop. For that reason, `run_bots` are ran through a thread
        from utils.system.popup import popup_main_loop

        bot_threads = threading.Thread(target=run_bots, args=(tokens_and_channels,))
        bot_threads.daemon = True
        bot_threads.start()

        popup_main_loop()
    else:
        run_bots(tokens_and_channels)


if __name__ == "__main__":
    start_owodusk()
