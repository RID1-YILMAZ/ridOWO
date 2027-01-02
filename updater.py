from utils.i18n import t
# This file is part of owo-dusk.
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

import json
import os
import subprocess
from time import sleep

from rich.console import Console

console = Console()

CONFIG_FILES = [
    "config/settings.json",
    "config/global_settings.json",
    "config/misc.json",
    "config/web_users.json",
]

prev_config = {}
for path in CONFIG_FILES:
    try:
        with open(path, "r", encoding="utf-8") as f:
            prev_config[path] = json.load(f)
    except FileNotFoundError:
        prev_config[path] = {}


def read_tokens_file():
    try:
        with open("tokens.txt", "r", encoding="utf-8") as tokens_file:
            return tokens_file.read()
    except FileNotFoundError:
        return ""


def write_tokens_file(content):
    with open("tokens.txt", "w", encoding="utf-8") as tokens_file:
        tokens_file.write(content)


def deep_merge(old, new):
    """
    This one merges based on on type of each items, unlike default merge this is much safer.
    """
    result = {}
    for key, new_value in new.items():
        if key in old:
            old_value = old[key]
            if isinstance(old_value, dict) and isinstance(new_value, dict):
                # Recursive
                result[key] = deep_merge(old_value, new_value)
            elif type(old_value) is type(new_value):
                result[key] = old_value
            else:
                result[key] = new_value
        else:
            result[key] = new_value
    return result


def merge_json_carry_over(path, prev_dict):
    import shutil
    from datetime import datetime
    os.makedirs("backup", exist_ok=True)
    if os.path.isfile(path):
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(path, os.path.join("backup", f"{os.path.basename(path)}.{ts}.bak"))
    if os.path.basename(path) == "web_users.json" and prev_dict:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(prev_dict, f, indent=4, ensure_ascii=False)
        return
    with open(path, "r", encoding="utf-8") as f:
        main_data = json.load(f)

    updated_data = deep_merge(prev_dict, main_data)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(updated_data, f, indent=4, ensure_ascii=False)


def ensure_git_safe_directory():
    repo_path = os.path.abspath(".")
    subprocess.run(
        ["git", "config", "--global", "--add", "safe.directory", repo_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def merge_custom_user_settings():
    """
    Merge each <user_id>.settings.json with the new base settings.json.
    Keeps user overrides, adopts new defaults.
    """
    base_path = "config/settings.json"
    try:
        with open(base_path, "r", encoding="utf-8") as f:
            base_settings = json.load(f)
    except FileNotFoundError:
        # This shouldn't happen since settings.json should always be there in config folder
        console.log("[red]Base settings.json not found, skipping user settings merge.")
        return

    for filename in os.listdir("config"):
        if filename.endswith(".settings.json") and filename != "settings.json":
            user_path = os.path.join("config", filename)
            try:
                with open(user_path, "r", encoding="utf-8") as uf:
                    user_data = json.load(uf)
                console.log(
                    f"[cyan]Merging custom config {filename} with new settings.json..."
                )
                merged_data = deep_merge(user_data, base_settings)
                with open(user_path, "w", encoding="utf-8") as out:
                    json.dump(merged_data, out, indent=4)
            except Exception as e:
                console.log(f"[red]{t('misc.upd_merge_fail', file=filename, err=e)}")


def _backup_runtime_files():
    import shutil
    from datetime import datetime
    os.makedirs("backup", exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    preserved = {}
    targets = [
        "config/captcha.toml",
        "utils/data/web_secret.key",
        "utils/data/relay.json",
        "utils/data/bridge.json",
        "utils/data/saved_channels.json",
        "utils/data/login_history.json",
        "utils/data/sleep_schedule.json",
        "utils/data/pray_curse_counts.json",
        "utils/data/pray_curse_log.json",
        "utils/data/loner.json",
        "utils/data/eventsearch.json",
        "utils/data/nicksearch.json",
        "utils/data/rsearch.json",
    ]
    for p in targets:
        if os.path.isfile(p):
            with open(p, "rb") as f:
                preserved[p] = f.read()
            shutil.copy2(p, os.path.join("backup", f"{os.path.basename(p)}.{ts}.bak"))
    return preserved


def _restore_runtime_files(preserved):
    for p, content in preserved.items():
        os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
        with open(p, "wb") as f:
            f.write(content)


def pull_latest_changes_git():
    ensure_git_safe_directory()
    previous_tokens = read_tokens_file()
    preserved_runtime = _backup_runtime_files()
    repo_dir = "."
    os.chdir(repo_dir)

    # Check for uncommitted changes
    with console.status("[bold green]Checking for uncommitted changes..."):
        status_result = subprocess.run(
            ["git", "status", "--porcelain"], capture_output=True, text=True
        )

    if status_result.stdout:
        console.log("[yellow]Uncommitted changes detected. Stashing changes...")
        with console.status("[bold yellow]Stashing changes..."):
            subprocess.run(["git", "stash"])
            sleep(1)

    with console.status("[bold green]Pulling the latest changes from main branch..."):
        subprocess.run(["git", "checkout", "main"])
        subprocess.run(["git", "pull", "origin", "main"])
        sleep(1)

    console.log("[bold green]Update complete!")
    for path in CONFIG_FILES:
        console.log(f"[bold green]Merging previous config into {path}...")
        merge_json_carry_over(path, prev_config.get(path, {}))

    merge_custom_user_settings()
    _restore_runtime_files(preserved_runtime)

    write_tokens_file(previous_tokens)
    console.log("[bold green]Previous tokens and runtime data restored!")


# Start
pull_latest_changes_git()
