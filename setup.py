import shutil as _shutil
from pathlib import Path as _Path
for _src_name, _dst_name in (
    ("global_settings.example.json", "global_settings.json"),
    ("settings.example.json", "settings.json"),
    ("captcha.example.toml", "captcha.toml"),
):
    _dst = _Path("config") / _dst_name
    _src = _Path("config") / _src_name
    if not _dst.exists() and _src.exists():
        _shutil.copy2(_src, _dst)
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

import subprocess
import sys
import tomllib

import utils.system as syst
from utils.colors import COLORS
from utils.i18n import list_languages, set_language, t

def _select_language():
    langs = list_languages()
    if not langs:
        return "en"
    print(f"{COLORS.BOLD_RED}Select language / Dil seçin:{COLORS.RESET}")
    for idx, item in enumerate(langs, 1):
        default_mark = " (default)" if item["code"] == "en" else ""
        print(f"{idx}) {item['native_name']} [{item['code'].upper()}]{default_mark}")
    while True:
        raw = input(": ").strip()
        if raw == "":
            set_language("en", persist=True)
            return "en"
        if raw.isdigit() and 1 <= int(raw) <= len(langs):
            chosen = langs[int(raw) - 1]["code"]
            set_language(chosen, persist=True)
            return chosen
        print(f"{COLORS.BOLD_YELLOW}[!] {t('lang.invalid_choice')}{COLORS.RESET}")


try:
    syst.system.clear()
except Exception:
    pass


def load_json_dict(file_path="config/captcha.toml"):
    with open(file_path, "rb") as config_file:
        return tomllib.load(config_file)


cap_cnf_dict = load_json_dict()

_select_language()
print(f"{COLORS.BOLD_RED}{t('setup.welcome')}{COLORS.RESET}")

# initial choice for setup type
while True:
    choice = input(
        f"{COLORS.BOLD_RED}{t('setup.mode_prompt')}{COLORS.RESET}"
    ).strip()
    if choice in ["1", "2"]:
        break
    else:
        print(f"{COLORS.BOLD_YELLOW}{t('setup.mode_invalid')}{COLORS.RESET}")

scratchSetup = choice == "1"

if scratchSetup:
    # ---INSTALL REQUIREMENTS--- #
    print(f"{COLORS.BOLD_YELLOW}{t('setup.installing_req')}{COLORS.RESET}")
    try:
        try:
            syst.system.install_package("-r", "requirements.txt")
        except Exception:
            if syst.system.on_mobile:
                print(
                    f"{COLORS.BOLD_YELLOW}[0]attempting to retry installing requirements.txt, after ensuring pkgs are uptodate{COLORS.RESET}"
                )
                subprocess.check_call(["pkg", "update", "-y"])
                subprocess.check_call(["pkg", "upgrade", "-y"])
                syst.system.install_package("-r", "requirements.txt")
            else:
                raise
        print(
            f"{COLORS.BOLD_YELLOW}{t('setup.req_installed')}{COLORS.RESET}"
        )
        print(f"{COLORS.BOLD_YELLOW}{t('setup.installing_np_pil')}{COLORS.RESET}")
        if syst.system.on_mobile:
            # Termux
            print(f"{COLORS.BOLD_YELLOW}{t('setup.installing_termux')}{COLORS.RESET}")
            print()
            print(
                f"{COLORS.BOLD_YELLOW}{t('setup.termux_info')}{COLORS.RESET}"
            )
            print()

            # Numpy Installation
            if not syst.system.install_termux_package("python-numpy", "numpy"):
                raise RuntimeError("Failed to install numpy")

            # PIL Installation
            if not syst.system.install_termux_package("python-pillow", "PIL"):
                raise RuntimeError("Failed to install PIL")

            # Termux-api installation
            if not syst.system.install_termux_package("termux-api"):
                raise RuntimeError("Failed to install termux-api")

            if cap_cnf_dict["image_solver"]["enabled"]:
                if not syst.system.install_termux_package(
                    "python-onnxruntime", "onnxruntime"
                ):
                    raise RuntimeError("Failed to install onnxruntime")

        else:
            print(f"{COLORS.BOLD_YELLOW}{t('setup.installing_normal')}{COLORS.RESET}")
            packages = [
                "numpy",
                "pillow",
                "playsound3",
                "plyer",
                "psutil",
            ]
            if cap_cnf_dict["image_solver"]["enabled"]:
                packages.append("onnxruntime")

            try:
                syst.system.install_package(*packages)
                print(
                    f"{COLORS.BOLD_YELLOW}{t('setup.normal_installed')}{COLORS.RESET}"
                )
            except Exception as e:
                print(
                    f"{COLORS.BOLD_RED}[x]Error when trying to install numpy and PIL: {e}{COLORS.RESET}"
                )

    except Exception as e:
        print(
            f"{COLORS.BOLD_RED}[x]error when trying to install requirements:-\n {e}{COLORS.RESET}"
        )

    print()
    print()

try:
    import asyncio

    import discord
except ImportError:
    print(
        f"{COLORS.BOLD_RED}{t('setup.modules_missing')}{COLORS.RESET}"
    )
    sys.exit(1)


async def collect_tokens(token_count):
    async def validate_token(token, channelinput):
        try:
            client = discord.Client()
            result = {
                "valid": False,
                "channel_found": False,
                "channel": None,
            }

            @client.event
            async def on_ready():
                print(
                    f"{COLORS.BOLD_GREEN}[✓] Received token for - {client.user.name} ({client.user.id}){COLORS.RESET}"
                )
                try:
                    channel = client.get_channel(channelinput)
                    result["valid"] = True
                    if channel:
                        result["channel_found"] = True
                        result["channel"] = channel
                except Exception as e:
                    print(
                        f"{COLORS.BOLD_RED}[x] An error occurred while checking the channel:\n{e}{COLORS.RESET}"
                    )
                finally:
                    await asyncio.sleep(0.1)
                    await client.close()

            await client.start(token)

            return result["valid"], (
                result["channel_found"],
                result["channel"],
            )

        except discord.LoginFailure:
            print(
                f"{COLORS.BOLD_RED}[x] Invalid token provided. Please check and try again.{COLORS.RESET}"
            )
            return False, (False, None)
        except Exception as e:
            print(f"{COLORS.BOLD_RED}[x] An error occurred:\n{e}{COLORS.RESET}")
            return False, (False, None)

    collected = []
    for i in range(token_count):
        while True:
            print(f"{COLORS.BOLD_YELLOW}[0]token [{i + 1}/{token_count}]{COLORS.RESET}")

            while True:
                tokeninput = (
                    input(
                        f"{COLORS.BOLD_YELLOW}please enter your token for account #{i + 1}\n(guide on how to get your token: https://gist.github.com/nil-san/8ab7ff588412ee84a0391d493eaeaf43) :\n{COLORS.RESET}"
                    )
                    .strip()
                    .strip('"')
                    .strip("'")
                )
                if "." in tokeninput:
                    break
                else:
                    print(f"{COLORS.BOLD_RED}{t('setup.invalid_token')}{COLORS.RESET}")

            while True:
                channelinput = (
                    input(
                        f"{COLORS.BOLD_YELLOW}please enter channel id for account #{i + 1} :\n{COLORS.RESET}"
                    )
                    .strip()
                    .strip('"')
                    .strip("'")
                )
                try:
                    channelinput = int(channelinput)
                except ValueError:
                    print(
                        f"{COLORS.BOLD_YELLOW}[!]please enter a valid integer for channelid{COLORS.RESET}"
                    )
                    continue
                except Exception as e:
                    print(
                        f"{COLORS.BOLD_RED}[x]error while attempting to retrieve channel id -\n{e}{COLORS.RESET}"
                    )
                    continue

                validtoken = False
                validchannel = (False, None)
                try:
                    validtoken, validchannel = await validate_token(
                        tokeninput, channelinput
                    )
                except Exception as e:
                    print(
                        f"{COLORS.BOLD_RED}[x] Error validating token for account #{i + 1}:\n{e}{COLORS.RESET}"
                    )

                if not validtoken:
                    break
                if validchannel[0]:
                    print(
                        f"{COLORS.BOLD_GREEN}[✓]valid channel with name {validchannel[1]}{COLORS.RESET}"
                    )
                    break
                else:
                    print(
                        f"{COLORS.BOLD_RED}[x]Failed to get channel id, please try again.{COLORS.RESET}"
                    )

            if validtoken and validchannel[0]:
                collected.append((tokeninput, channelinput))
                break
            else:
                print(
                    f"{COLORS.BOLD_RED}[x]Invalid token, please re-enter details for this account.{COLORS.RESET}"
                )

    return collected


# ---EDIT TOKENS.TXT--- #
try:
    if scratchSetup:
        # Warn and confirm before wiping
        print(
            f"{COLORS.BOLD_RED}{t('setup.wipe_warn')}{COLORS.RESET}"
        )
        while True:
            confirm = input(
                f"{COLORS.BOLD_YELLOW}{t('setup.wipe_confirm')}{COLORS.RESET}"
            ).lower()
            if confirm in ["1", "y", "yes", "e", "evet"]:
                break
            elif confirm in ["2", "n", "no", "h", "hayir", "hayır"]:
                print(
                    f"{COLORS.BOLD_YELLOW}{t('setup.wipe_cancelled')}{COLORS.RESET}"
                )
                sys.exit(0)
            else:
                print(f"{COLORS.BOLD_YELLOW}{t('setup.mode_invalid')}{COLORS.RESET}")

        # Wipe tokens.txt
        with open("tokens.txt", "w", encoding="utf-8") as tok_f:
            pass
        print(f"{COLORS.BOLD_YELLOW}{t('setup.wipe_done')}{COLORS.RESET}")
    else:
        print(
            f"{COLORS.BOLD_YELLOW}{t('setup.adding_existing')}{COLORS.RESET}"
        )

    while True:
        token_count = input(
            f"{COLORS.BOLD_YELLOW}{t('setup.how_many_accounts')}{COLORS.RESET}"
        )
        try:
            token_count = int(token_count)
            if token_count <= 0:
                print(
                    f"{COLORS.BOLD_RED}{t('setup.min_one_account')}{COLORS.RESET}"
                )
                continue
            break
        except ValueError:
            print(f"{COLORS.BOLD_RED}{t('setup.invalid_integer')}{COLORS.RESET}")
        except Exception as e:
            print(f"{COLORS.BOLD_RED}[x]An error occurred:-\n {e}{COLORS.RESET}")

    collected_tokens = asyncio.run(collect_tokens(token_count))

    existing_tokens = set()
    try:
        with open("tokens.txt", "r", encoding="utf-8") as t:
            for line in t:
                line = line.strip()
                if line:
                    existing_tokens.add(line.split()[0])
    except FileNotFoundError:
        pass

    duplicates = 0
    for tokeninput, channelinput in collected_tokens:
        if tokeninput in existing_tokens:
            print(
                f"{COLORS.BOLD_YELLOW}{t('setup.token_exists')}{COLORS.RESET}"
            )
            duplicates += 1
            continue
        with open("tokens.txt", "a", encoding="utf-8") as tok_f:
            tok_f.write(f"{tokeninput} {channelinput}\n")

    written = len(collected_tokens) - duplicates

    print("\n\n")
    print(
        f"{COLORS.BOLD_YELLOW}{t('setup.accounts_written', written=written, total=len(collected_tokens))}{COLORS.RESET}"
    )
    print(
        f"{COLORS.BOLD_GREEN}{t('setup.basic_done')}{COLORS.RESET}"
    )

except Exception as e:
    print(
        f"{COLORS.BOLD_RED}[x]error when attempting to edit tokens.txt - {e}{COLORS.RESET}"
    )

print()
print(
    f"{COLORS.BOLD_MAGENTA}ridOWO kurulumu tamamlandı, iyi kullanımlar!\nGüncellemeler: https://github.com/RID1-YILMAZ/ridOWO{COLORS.RESET}"
)

def _setup_web_and_webhook():
    import getpass
    import json
    from pathlib import Path
    from utils.i18n import t

    gs_path = Path("config/global_settings.json")
    gs = {}
    if gs_path.is_file():
        try:
            gs = json.loads(gs_path.read_text(encoding="utf-8"))
        except Exception:
            gs = {}

    # Web Panel
    print(f"\n{COLORS.BOLD_RED}{t('setup.web_title')}{COLORS.RESET}")
    ans = input(f"{COLORS.BOLD_RED}{t('setup.web_enable')}{COLORS.RESET}").strip().lower()
    web_enabled = ans not in ("n", "no", "h", "hayir", "hayır", "0", "false")
    web_cfg = gs.setdefault("website", {})
    web_cfg["enabled"] = web_enabled

    if web_enabled:
        cur_port = web_cfg.get("port", 1200)
        port_raw = input(f"{COLORS.BOLD_RED}{t('setup.web_port')}{COLORS.RESET}").strip()
        port = int(port_raw) if port_raw.isdigit() else int(cur_port)
        web_cfg["port"] = port

        user_raw = input(f"{COLORS.BOLD_RED}{t('setup.web_user')}{COLORS.RESET}").strip()
        username = user_raw or "admin"

        pw = ""
        while True:
            pw_in = getpass.getpass(f"{COLORS.BOLD_RED}{t('setup.web_pass')}{COLORS.RESET}").strip()
            if not pw_in:
                break
            if len(pw_in) < 6:
                print(f"{COLORS.BOLD_YELLOW}{t('setup.web_pass_short')}{COLORS.RESET}")
                continue
            pw = pw_in
            break

        if pw:
            from datetime import datetime as _dt
            web_cfg["password"] = ""
            users_path = Path("config/web_users.json")
            users_path.parent.mkdir(parents=True, exist_ok=True)
            users = {}
            if users_path.is_file():
                try:
                    users = json.loads(users_path.read_text(encoding="utf-8"))
                except Exception:
                    users = {}
            if not isinstance(users, dict):
                users = {}
            try:
                from werkzeug.security import generate_password_hash
                pw_hash = generate_password_hash(pw)
            except Exception:
                import hashlib
                pw_hash = hashlib.sha256(pw.encode("utf-8")).hexdigest()
            users[username] = {
                "password_hash": pw_hash,
                "created_at": _dt.now().isoformat(timespec="seconds"),
            }
            users_path.write_text(json.dumps(users, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")

        tun_ans = input(f"{COLORS.BOLD_RED}{t('setup.web_tunnel')}{COLORS.RESET}").strip().lower()
        enable_tunnel = tun_ans not in ("n", "no", "h", "hayir", "hayır", "0", "false")
        web_cfg["enableTunnel"] = enable_tunnel
        import shutil
        if enable_tunnel:
            if not shutil.which("cloudflared") and getattr(syst.system, "on_mobile", False):
                syst.system.install_termux_package("cloudflared")
            print(f"{COLORS.BOLD_GREEN}{t('setup.web_tunnel_on')}{COLORS.RESET}")
        else:
            print(f"{COLORS.BOLD_YELLOW}{t('setup.web_tunnel_off')}{COLORS.RESET}")
        print(f"{COLORS.BOLD_GREEN}{t('setup.web_saved', port=port, user=username)}{COLORS.RESET}")
    else:
        print(f"{COLORS.BOLD_YELLOW}{t('setup.web_disabled')}{COLORS.RESET}")

    # Webhook & Alert Ping
    print(f"\n{COLORS.BOLD_RED}{t('setup.wh_title')}{COLORS.RESET}")
    wh_ans = input(f"{COLORS.BOLD_RED}{t('setup.wh_enable')}{COLORS.RESET}").strip().lower()
    wh_cfg = gs.setdefault("webhook", {})
    if wh_ans in ("n", "no", "h", "hayir", "hayır", "0", "false"):
        wh_cfg["enabled"] = False
    elif wh_ans in ("y", "yes", "e", "evet", "1", "true", ""):
        wh_cfg["enabled"] = True
        url_in = input(f"{COLORS.BOLD_RED}{t('setup.wh_url')}{COLORS.RESET}").strip()
        if url_in:
            wh_cfg["webhookUrl"] = url_in
        ping_in = input(f"{COLORS.BOLD_RED}{t('setup.wh_ping')}{COLORS.RESET}").strip()
        if ping_in:
            wh_cfg["webhookUserIdToPingOnCaptcha"] = ping_in
    print(f"{COLORS.BOLD_GREEN}{t('setup.wh_saved')}{COLORS.RESET}")

    if gs_path.is_file():
        gs_path.write_text(json.dumps(gs, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"\n{COLORS.BOLD_GREEN}{t('setup.start_hint')}{COLORS.RESET}")

_setup_web_and_webhook()

sys.exit(0)
