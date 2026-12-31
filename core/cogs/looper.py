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

import asyncio
import heapq
import itertools
import json
import os
import re
import random
import string
import time

from discord.ext import commands, tasks
from discord.ext.commands import ExtensionNotLoaded

from core.cogs._BASE import BaseCog

"""
These commands: owo, pray, curse, level - can simply be send at specific intervals
"""

"""
TASK:

handle pray/curse enabled at same times

"""

LOOPABLE_COMMANDS = ["owo", "pray", "curse", "level"]


def generate_random_string(min, max):
    """something like a list?"""
    characters = string.ascii_lowercase + " "
    length = random.randint(min, max)
    random_string = "".join(random.choice(characters) for _ in range(length))
    return random_string


async def fetch_quotes(session):
    quotes_url = "https://favqs.com/api/qotd"
    async with session.get(quotes_url) as response:
        if response.status == 200:
            data = await response.json()
            # quote = data["quote"]["body"]
            if data.get("quote"):
                return data["quote"].get("body", None)


def pray_cmd_argument(userid, ping):
    if userid:
        return f"<@{random.choice(userid)}>" if ping else random.choice(userid)
    else:
        return ""


class Looper(BaseCog):
    def __init__(self, bot):
        super().__init__(bot)
        self.startup = True
        self.counter = itertools.count()  # for tie-breaking
        self.schedule_heap = []  # heap we are going to use
        self.pray_counter = itertools.count(start=1)
        self.curse_counter = itertools.count(start=1)
        self.pc_counts_file = os.path.join("utils", "data", "pray_curse_counts.json")
        self.pc_counts = self._load_pc_counts()
        self._pending_pc = {}  # {channel_id: (cmd_name, target_id, sent_ts)}

        # For making code easier to read, last_ran will be connected
        # to `heap_settings` property
        self.last_ran = {"owo": 0, "pray": 0, "curse": 0, "level": 0}

    @property
    def owo_settings(self):
        return self.bot.settings_dict.commands.owo

    @property
    def pray_settings(self):
        return self.bot.settings_dict.commands.pray

    @property
    def curse_settings(self):
        return self.bot.settings_dict.commands.curse

    @property
    def reaction_bot_settings(self):
        return self.bot.settings_dict.cooldowns.reactionBot

    @property
    def is_enabled_dict(self):
        pray_curse_reaction = self.reaction_bot_settings.prayAndCurse
        return {
            "owo": (
                self.owo_settings.enabled
                and not self.reaction_bot_settings.owo
                and not self.bot.trio_mode_active
            ),
            "level": self.level_settings.enabled,
            "pray": self.pray_settings.enabled and not pray_curse_reaction,
            "curse": self.curse_settings.enabled and not pray_curse_reaction,
        }

    def _load_pc_counts(self):
        try:
            if os.path.exists(self.pc_counts_file):
                with open(self.pc_counts_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception:
            pass
        return {}

    def _save_pc_counts(self):
        try:
            os.makedirs(os.path.dirname(self.pc_counts_file), exist_ok=True)
            tmp = self.pc_counts_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.pc_counts, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.pc_counts_file)
        except Exception:
            pass

    def _get_pc_count(self, channel_id: int, cmd_name: str, target_id: str) -> int:
        ch_map = self.pc_counts.get(str(channel_id), {})
        return int(ch_map.get(f"{cmd_name}:{target_id}", 0))

    def _inc_pc_count(self, channel_id: int, cmd_name: str, target_id: str) -> int:
        ch_key = str(channel_id)
        item_key = f"{cmd_name}:{target_id}"
        self.pc_counts.setdefault(ch_key, {})
        new_val = int(self.pc_counts[ch_key].get(item_key, 0)) + 1
        self.pc_counts[ch_key][item_key] = new_val
        self._save_pc_counts()
        return new_val

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.id != self.bot.owo_bot_id:
            return
        ch_id = message.channel.id
        pending = self._pending_pc.get(ch_id)
        if not pending:
            return
        cmd_name, target_id, sent_ts = pending
        if time.time() - sent_ts > 45:
            self._pending_pc.pop(ch_id, None)
            return

        txt = (message.content or "").lower()
        if any(bad in txt for bad in ("slow down", "please wait", "cooldown", "already", "couldn't find", "cannot")):
            return

        is_pray_ok = cmd_name == "pray" and any(k in txt for k in ("prayed for", "prays for", "blesses", "luck!"))
        is_curse_ok = cmd_name == "curse" and any(k in txt for k in ("cursed", "puts a curse", "curses", "cursed for"))
        if is_pray_ok or is_curse_ok:
            # Sadece ilgili kullanıcı adı/ID veya bizim gönderdiğimiz pray/curse onayı
            new_count = self._inc_pc_count(ch_id, cmd_name, target_id)
            self._pending_pc.pop(ch_id, None)
            ch_name = getattr(message.channel, "name", str(ch_id))
            await self.bot.log(
                f"[pray/curse] #{ch_name} ({target_id}) başarılı {cmd_name} -> x{new_count}",
                "#52b179",
            )

    def get_pray_curse_settings(self, cmd):
        # temporary, look if something like to_dict exists for objects
        if cmd == "pray":
            return self.pray_settings
        else:  # Please don't accidentally misspell lol
            return self.curse_settings

    @property
    def level_settings(self):
        return self.bot.settings_dict.commands.lvlGrind

    def heap_settings(self, cmd):
        now = time.monotonic()
        enabled = self.is_enabled_dict
        return {
            "owo": {
                "enabled": enabled["owo"],
                "next_run": now + self.owo_settings.get_cd(),
                "send": self.send_owo,
                "id": "owo",
            },
            "level": {
                "enabled": enabled["level"],
                "next_run": now + self.level_settings.get_cd(),
                "send": self.send_level,
                "id": "level",
            },
            # This is soo cool, wrapping function in another function (lambda)
            # also owo's cd being used here is intentional but temporary btw
            # i mean it just does what its supposed to do: send command first!
            "pray": {
                "enabled": enabled["pray"],
                "next_run": now
                + (
                    self.pray_settings.get_cd()
                    if not self.startup
                    else self.owo_settings.get_cd()
                ),
                "send": lambda: self.send_pray_curse("pray"),
                "id": "pray",
            },
            "curse": {
                "enabled": enabled["curse"]
                and not enabled["pray"],  # Temporary fix, needs to be removed!
                "next_run": now
                + (
                    self.curse_settings.get_cd()
                    if not self.startup
                    else self.owo_settings.get_cd()
                ),
                "send": lambda: self.send_pray_curse("curse"),
                "id": "curse",
            },
        }[cmd]

    def append_heap(self, cmd_name):
        settings = self.heap_settings(cmd_name)
        if settings["enabled"]:
            heapq.heappush(
                self.schedule_heap, (settings["next_run"], next(self.counter), settings)
            )

    def try_append_all(self):
        # sometimes I love how references work in Python
        # sometimes I hate them.... ;<
        ids = LOOPABLE_COMMANDS.copy()
        for _, _, settings in self.schedule_heap:
            if settings["id"] in ids:
                ids.remove(settings["id"])
        for cmd in ids:
            self.append_heap(cmd)

    def check(self, message, content, channel_id=None):
        return (
            message.author.id == self.bot.user.id
            and message.channel.id == (channel_id if channel_id else self.bot.cm.id)
            and message.content == content
        )

    async def block_till_send(self, content, channel_id=None):
        try:
            await self.bot.wait_for(
                "message",
                check=lambda m: self.check(m, content, channel_id),
                timeout=30.0,
            )
        except asyncio.TimeoutError:
            print(
                f"Block till send got timeout error, likely network issue! (looper) - {content}"
            )

    async def send_owo(self):
        cmd = {
            "cmd_name": self.bot.alias["owo"]["normal"],
            "prefix": False,
            "checks": False,
            "id": "owo",
        }

        # We are using quick for OwO for faster leaderboard progression and accuracy
        await self.bot.ch.put_queue(cmd, quick=self.owo_settings.prioritise)
        await self.block_till_send(cmd["cmd_name"])

    async def send_pray_curse(self, cmd_name):
        cnf = self.get_pray_curse_settings(cmd_name)
        for cmd in {"pray", "curse"}:
            quest_cnf = self.bot.quest_help_request[cmd]
            if quest_cnf["enabled"]:
                break

        quest_help_arg = None
        channel = None
        if quest_cnf["enabled"]:
            quest_help_arg = f"<@{quest_cnf['userid']}>"
            channel = quest_cnf["channel"]
        cmd = {
            "cmd_name": cmd_name,
            "cmd_arguments": str(pray_cmd_argument(cnf.user_id, cnf.ping_user))
            if not quest_help_arg
            else quest_help_arg,
            "prefix": True,
            "checks": False,
            "id": "pray",  # pray will be utilised as id for curse as well
            "channel": None
            if not cnf.custom_channel.enabled
            else cnf.custom_channel.channel,
        }
        if channel:
            cmd["channel"] = channel

        target_ch_id = cmd.get("channel") or getattr(self.bot, "channel_id", 0)
        id_match = re.search(r"\d+", cmd["cmd_arguments"] or "")
        if id_match and getattr(self, f"{cmd_name}_settings").count:
            target_id = id_match.group(0)
            current_cnt = self._get_pc_count(target_ch_id, cmd_name, target_id)
            cmd["cmd_arguments"] = f"{cmd['cmd_arguments']} x{current_cnt + 1}"
            self._pending_pc[int(target_ch_id)] = (cmd_name, target_id, time.time())

        await self.bot.ch.put_queue(cmd)
        self.startup = False
        full_content = self.bot.settings_dict.prefix + cmd["cmd_name"]
        if cmd["cmd_arguments"]:
            full_content += f" {cmd['cmd_arguments']}"

        await self.block_till_send(full_content, channel_id=cmd.get("channel"))

        if quest_cnf["enabled"]:
            self.bot.quest_help_request[cmd_name]["till"] -= 1
            current, completed = await self.bot.quest_handler.qh.update_progress(
                self.bot.user.id, cnf["userid"], "battle_friend"
            )
            if current is not None:
                await self.bot.quest_handler.sync_progress(cmd_name, current, completed)

            if completed or self.bot.quest_help_request[cmd_name]["till"] <= 0:
                # reset
                self.bot.quest_help_request[cmd_name] = {
                    "till": 0,
                    "enabled": False,
                    "userid": 0,
                    "channel": 0,
                }

    async def send_level(self):
        if (
            self.level_settings.useQuote
            and self.bot.danger_settings_dict["allow_quotes"]
        ):
            msg = await fetch_quotes(self.bot.session)
        else:
            msg = generate_random_string(
                self.level_settings.minLength, self.level_settings.maxLength
            )
        cmd = {
            "cmd_name": msg,
            "prefix": False,
            "checks": False,
            "id": "level",
        }

        await self.bot.ch.put_queue(cmd)
        await self.block_till_send(cmd["cmd_name"])

    @tasks.loop()
    async def initiate_loop(self):
        self.try_append_all()

        if not self.schedule_heap:
            # weird why the code would'nt stop
            await asyncio.sleep(1)
            return

        next_run, _, settings = self.schedule_heap[0]
        sleep_for = next_run - time.monotonic()
        if sleep_for > 0:
            # Guard against incase a command already finished its wait time
            # Iam curious how .sleep handles negatives 0o
            await asyncio.sleep(sleep_for)
        heapq.heappop(self.schedule_heap)
        await settings["send"]()
        self.append_heap(settings["id"])

    """gets executed when the cog is first loaded"""

    async def cog_load(self):
        should_run = False
        for item in LOOPABLE_COMMANDS:
            if self.is_enabled_dict[item]:
                should_run = True

        if not should_run:
            try:
                asyncio.create_task(self.bot.unload_cog("core.cogs.looper"))
            except ExtensionNotLoaded:
                pass
        else:
            if (
                self.level_settings.useQuote
                and not self.bot.danger_settings_dict["allow_quotes"]
            ):
                await self.bot.log(
                    "For level grind, quotes are disabled unless manually enabled through `ridOWO/config/danger.toml` file due to risks. Please give the file a read and enable it after considering those risks",
                    "#e6e65a",
                )
            if self.pray_settings.enabled and self.curse_settings.enabled:
                await self.bot.log(
                    "Both pray and curse are enabled. In this case, curse will be disabled. On a later date, I will make it possible to use both pray and curse at the same time, this is a temp fix till then",
                    "#e6e65a",
                )

            self.initiate_loop.start()

    async def cog_unload(self):
        # if not self.initiate_loop.done():
        self.initiate_loop.cancel()


async def setup(bot):
    await bot.add_cog(Looper(bot))


    # --- RIDOWO_PRAY_RETRY ---
    @commands.Cog.listener()
    async def on_message(self, message):
        try:
            # Kendi son pray/curse mesajimizi takip et
            if message.author.id == self.bot.user.id:
                txt = (message.content or "").strip().lower()
                pfx = str(self.bot.settings_dict.prefix or "").lower()
                for kind in ("pray", "curse"):
                    if txt.startswith(f"{pfx}{kind}") or txt.startswith(f"owo {kind}"):
                        self._last_pc_msg = (kind, message, time.monotonic())
                        break
                return

            # Sadece OwO botunun basarisiz pray/curse yanitlarini yakala
            if message.author.id != getattr(self.bot, "owo_bot_id", 408785106942164992):
                return
            last = getattr(self, "_last_pc_msg", None)
            if not last:
                return
            kind, sent_msg, sent_ts = last
            if (time.monotonic() - sent_ts) > 20 or message.channel.id != sent_msg.channel.id:
                return

            low = (message.content or "").lower()
            is_fail = any(k in low for k in ("slow down", "please wait", "try again in", "you can pray again", "you can curse again", "must wait"))
            if not is_fail:
                return

            # Sadece kendi hesabimiza yonelik yanitsa
            uname = str(getattr(self.bot, "username", "")).lower()
            if uname and (uname not in low) and (str(self.bot.user.id) not in low) and ("you" not in low):
                return

            self._last_pc_msg = None

            # 1) Basarisiz mesaji sil
            try:
                await sent_msg.delete()
                await self.bot.log(f"[{kind}] Basarisiz mesaj silindi.", "#f59e0b")
            except Exception:
                pass

            # 2) Kalan sureyi hesapla
            wait_s = 0
            m_min = re.search(r"(\d+)\s*m(?:in(?:ute)?s?)?", low)
            m_sec = re.search(r"(\d+)\s*s(?:ec(?:ond)?s?)?", low)
            if m_min:
                wait_s += int(m_min.group(1)) * 60
            if m_sec:
                wait_s += int(m_sec.group(1))
            if wait_s <= 0:
                wait_s = 15
            retry_in = wait_s + random.uniform(4, 7)

            # 3) Sayaci 1 geri al (bosa artmasin)
            if getattr(self, f"{kind}_settings").count:
                cur_next = next(self.__dict__[f"{kind}_counter"])
                self.__dict__[f"{kind}_counter"] = itertools.count(start=max(1, cur_next - 1))

            await self.bot.log(f"[{kind}] Cooldown algilandi — {retry_in:.1f} sn sonra tekrar denenecek.", "#fbbf24")
            asyncio.create_task(self._retry_pray_curse(kind, retry_in))
        except Exception:
            pass

    async def _retry_pray_curse(self, kind, delay_s):
        await asyncio.sleep(delay_s)
        try:
            st = getattr(getattr(self.bot, "ch", None), "command_handler_status", None)
            if st and (st.captcha or st.pray_sleep):
                return
            await self.send_pray_curse(kind)
        except Exception:
            pass
