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

import asyncio
import json
import re

from discord.ext import commands, tasks
from discord.ext.commands import ExtensionNotLoaded

from core.cogs._BASE import BaseCog

try:
    with open("utils/data/emojis.json", "r", encoding="utf-8") as file:
        emoji_dict = json.load(file)
except FileNotFoundError:
    print("The file emojis.json was not found.")
except json.JSONDecodeError:
    print("Failed to decode JSON from the file.")


def get_emoji_cost(text, emoji_dict=emoji_dict):
    pattern = re.compile(
        r"<a:[a-zA-Z0-9_]+:[0-9]+>|:[a-zA-Z0-9_]+:|[\U0001F300-\U0001F6FF\U0001F700-\U0001F77F]"
    )
    emojis = pattern.findall(text)
    emoji_names = [
        emoji_dict[char]["sell_price"] for char in emojis if char in emoji_dict
    ]
    return emoji_names


def get_emoji_values(text):
    emoji_costs = get_emoji_cost(text)
    total_sell_price = 0

    for sell_price in emoji_costs:
        total_sell_price += sell_price

    return total_sell_price


class Hunt(BaseCog):
    def __init__(self, bot):
        super().__init__(bot)
        self.cmd = {
            "cmd_name": "",
            "prefix": True,
            "checks": True,
            "id": "hunt",
            "slash_cmd_name": "hunt",
            "removed": False,
        }
        self.was_recently_disabled = False

    @property
    def settings(self):
        return self.bot.settings_dict.commands.hunt

    @property
    def webhook_settings(self):
        return self.bot.global_settings_dict.webhook

    def find_unknown_custom_emojis(self, text, emoji_dict=emoji_dict):
        """S (Special), P (Patreon) ve bilinmeyen (CP / Custom Patreon) pet emojilerini sınıflandır."""
        patreon_emojis = {
            "<:pbird:449867323990343690>",
            "<:pdolphin:449867323898068992>",
            "<:pogre:449705625681788958>",
            "<:pscorpion:449704671721029632>",
            "<:ptiger:449703897980993545>",
        }
        special_emojis = {
            "<a:2026december_charity:1582084589575471287>",
            "<a:2026december_ChristmasFox:1582084607589875874>",
            "<a:2026december_mountainview:1582084572168851517>",
        }
        skip_names = {
            "blank", "empty", "cowoncy", "dot", "check", "cross",
            "common", "uncommon", "rare", "epic", "mythic", "mythical",
            "gem", "legendary", "fabled", "hidden", "distorted",
            "patreon", "special", "cpatreon",
            "crate", "lootbox", "wcr", "lb", "xp", "streak",
        }
        custom_pattern = re.compile(r"<(a?):([a-zA-Z0-9_]+):([0-9]+)>")
        found = []
        seen = set()
        for match in custom_pattern.finditer(text):
            full = match.group(0)
            animated = match.group(1) == "a"
            name = match.group(2).lower()
            eid = match.group(3)
            if full in seen or full in emoji_dict:
                continue
            if name in skip_names:
                continue
            seen.add(full)
            if full in patreon_emojis:
                continue  # P (Patreon) kapalı
            elif full in special_emojis:
                pet_type = "S"
            else:
                pet_type = "CP"
            ext = "gif" if animated else "png"
            found.append(
                {
                    "emoji": full,
                    "name": match.group(2),
                    "id": eid,
                    "type": pet_type,
                    "url": f"https://cdn.discordapp.com/emojis/{eid}.{ext}",
                }
            )
        return found

    def should_log_emoji(self, emoji_rank):
        return getattr(self.webhook_settings.animalLog.rank, emoji_rank, False)

    def get_emoji_tier(self, text, emoji_dict=emoji_dict):
        # https://emojiapi.dev/api/v1/lady_beetle/100.png
        pattern = re.compile(
            r"<a:[a-zA-Z0-9_]+:[0-9]+>|:[a-zA-Z0-9_]+:|[\U0001F300-\U0001F6FF\U0001F700-\U0001F77F]"
        )
        emojis = pattern.findall(text)

        result_list = []
        webhook_result_list = []

        rank_map = {
            "common": (1, "<:common:416520037713838081>"),
            "uncommon": (2, "<:uncommon:416520056269176842>"),
            "rare": (3, "<:rare:416520066629107712>"),
            "epic": (4, "<:epic:416520722987614208>"),
            "mythical": (5, "<:mythic:416520808501084162>"),
            "gem": (6, "<a:gem:510023576489951232> "),
            "legendary": (7, "<a:legendary:417955061801680909>"),
            "fabled": (8, "<a:fabled:438857004493307907>"),
            "hidden": (9, "<a:hidden:459203677438083074>"),
            "distorted": (10, "<a:distorted:728812986147274835>"),
        }
        highest_rank = {"rarity": "", "emoji": ""}

        for emoji in emojis:
            emoji_data = emoji_dict.get(emoji)

            if emoji_data:
                # if self.should_log_emoji(emoji_data["rank"]):
                if emoji.startswith("<a:"):
                    emoji_id = emoji[3:-1]
                    url = f"https://cdn.discordapp.com/emojis/{emoji_id}.gif"
                else:
                    emoji_id = emoji[1:-1]
                    if "2" in emoji_id:
                        # quick work-around to discord adding 2 at end of emoji names
                        # I guess this should fix invalid id error for all required emojis
                        emoji_id = emoji_id[:-1]
                    url = f"https://emojiapi.dev/api/v1/{emoji_id}/100.png"

                result = {
                    # "name": emoji_id,
                    "rank": emoji_data["rank"],
                    "emoji_url": url,
                    "emoji": emoji,
                }
                result_list.append(result)
                if self.should_log_emoji(emoji_data["rank"]):
                    webhook_result_list.append(result)
                if (
                    rank_map[emoji_data["rank"]][0]
                    > rank_map.get(highest_rank["rarity"], (0, ""))[0]
                ):
                    highest_rank["rarity"] = emoji_data["rank"]
                    highest_rank["emoji"] = rank_map[emoji_data["rank"]][1]

        return result_list, webhook_result_list, highest_rank

    async def _send_trio_cmd(self, cmd_id, cmd_text, slash_cmd_name=None):
        color = self.bot.misc["command_info"][cmd_id]["log_color"]
        await self.bot.ch.upd_cmd_state(cmd_id)
        if self.bot.settings_dict.useSlashCommands and slash_cmd_name:
            await self.bot.slashCommandSender(slash_cmd_name, color, channel=None)
        else:
            await self.bot.send(cmd_text, color)

    @tasks.loop()
    async def trio_loop(self):
        await self.bot.wait_until_ready()
        while self.bot.ch.should_not_send:
            await asyncio.sleep(self.bot.random.uniform(1.0, 2.0))

        prefix = self.bot.settings_dict.prefix
        cmds_cfg = self.bot.settings_dict.commands
        rb_cfg = self.bot.settings_dict.cooldowns.reactionBot

        trio = []
        if not self.bot.hunt_disabled:
            hunt_name = (
                self.bot.alias["hunt"]["shortform"]
                if self.settings.shortform
                else self.bot.alias["hunt"]["normal"]
            )
            trio.append(("hunt", f"{prefix}{hunt_name}", "hunt"))

        if cmds_cfg.battle.enabled and not rb_cfg.huntAndBattle:
            battle_name = (
                self.bot.alias["battle"]["shortform"]
                if cmds_cfg.battle.shortform
                else self.bot.alias["battle"]["normal"]
            )
            trio.append(("battle", f"{prefix}{battle_name}", "battle"))

        if cmds_cfg.owo.enabled and not rb_cfg.owo:
            owo_name = self.bot.alias["owo"]["normal"]
            trio.append(("owo", owo_name, None))

        if not trio:
            await asyncio.sleep(1.0)
            return

        for idx, (cmd_id, cmd_text, slash_name) in enumerate(trio):
            if (
                self.bot.ch.command_handler_status.captcha
                or self.bot.ch.command_handler_status.hold_handler
            ):
                break
            await self._send_trio_cmd(cmd_id, cmd_text, slash_name)
            if idx < len(trio) - 1:
                short_delay = self.bot.random.uniform(0.4, 0.7)
                if self.bot.cm_slowmode_cd > 0:
                    short_delay = max(short_delay, self.bot.cm_slowmode_cd + 0.1)
                await asyncio.sleep(short_delay)

        # Random sleep sadece wh -> wb -> owo üçlüsü bittikten sonra devreye girer
        sleep_obj = self.bot.settings_dict.sleep
        if sleep_obj.enabled and sleep_obj.should_sleep():
            sleep_time = sleep_obj.get_sleep_time()
            await self.bot.log(t("modules.hunt_sleep_start", s=sleep_time), "#87af87")
            await self.bot.ch.set_stat(False)
            await asyncio.sleep(sleep_time)
            await self.bot.ch.set_stat(True)
            await self.bot.log(t("modules.hunt_sleep_end"), "#87af87")

        # Sonraki üçlüye geçmeden önce cooldown bekle
        cd_candidates = [self.settings.get_cd()]
        if cmds_cfg.battle.enabled and not rb_cfg.huntAndBattle:
            cd_candidates.append(cmds_cfg.battle.get_cd())
        await self.bot.sleep(max(cd_candidates))

    async def cog_load(self):
        if (
            not self.settings.enabled
            or self.bot.settings_dict.cooldowns.reactionBot.huntAndBattle
        ):
            try:
                asyncio.create_task(self.bot.unload_cog("core.cogs.hunt"))
            except ExtensionNotLoaded:
                pass
        else:
            self.trio_loop.start()

    async def cog_unload(self):
        if self.trio_loop.is_running():
            self.trio_loop.cancel()
        await self.bot.ch.remove_queue(id="hunt")

    @commands.Cog.listener()
    async def on_message(self, message):
        nick = self.bot.get_nick(message)
        if nick not in message.content:
            return

        if self.bot.hunt_disabled:
            if not self.was_recently_disabled:
                await self.bot.ch.remove_queue(id="hunt")
                self.was_recently_disabled = True
            return
        elif self.was_recently_disabled:
            self.was_recently_disabled = False

        if (
            message.channel.id == self.bot.cm.id
            and message.author.id == self.bot.owo_bot_id
        ):
            if (
                "you found:" in message.content.lower()
                or "caught" in message.content.lower()
            ):
                await self.bot.ch.remove_queue(id="hunt")

                msg_lines = message.content.splitlines()
                msg_line = (
                    msg_lines[0]
                    if "caught" in message.content.lower()
                    else msg_lines[1]
                )

                sell_value = get_emoji_values(msg_line)
                # Wait why are reducing 5 again when we are already reducing that from sell val? check
                self.bot.update_cash(sell_value - 5, assumed=True)
                self.bot.update_cash(5, reduce=True)

                # Get Tiers
                result_list, webhook_result_list, highest_rank = self.get_emoji_tier(
                    msg_line
                )
                if webhook_result_list:
                    # Handle webhook
                    if (
                        self.webhook_settings.enabled
                        and self.webhook_settings.animalLog.enabled
                    ):
                        if len(result_list) > 1:
                            hunt_caught_emojis = ""
                            for item in result_list:
                                hunt_caught_emojis += f"{item['emoji']} "
                            best_catch = highest_rank["emoji"]
                            best_rank = highest_rank["rarity"]

                            ping_ranks = {"gem", "legendary", "fabled", "hidden", "distorted"}
                            ping_id = (
                                (self.webhook_settings.pingUserId or str(self.bot.user.id))
                                if best_rank in ping_ranks
                                else None
                            )
                            await self.bot.send_webhook(
                                "on_multiple_hunt_catch",
                                pingid=ping_id,
                                hunt_caught_emojis=hunt_caught_emojis,
                                best_catch=best_catch,
                                best_rank=best_rank,
                            )
                        else:
                            best_catch = highest_rank["emoji"]
                            best_rank = highest_rank["rarity"]
                            animal_image_url = result_list[0]["emoji_url"]
                            ping_ranks = {"gem", "legendary", "fabled", "hidden", "distorted"}
                            ping_id = (
                                (self.webhook_settings.pingUserId or str(self.bot.user.id))
                                if best_rank in ping_ranks
                                else None
                            )
                            await self.bot.send_webhook(
                                "on_hunt_catch",
                                pingid=ping_id,
                                # hunt_caught_emojis=hunt_caught_emojis,
                                best_catch=best_catch,
                                best_rank=best_rank,
                                animal_image_url=animal_image_url,
                            )
                # emojis.json dışında kalan özel pet türleri (S, CP, P vb.)
                unknown_pets = self.find_unknown_custom_emojis(msg_line)
                if unknown_pets:
                    unknown_str = " ".join(f"[{item['type']}] {item['emoji']}" for item in unknown_pets)
                    pet_types = ", ".join(sorted({item["type"] for item in unknown_pets}))
                    first_url = unknown_pets[0]["url"]
                    try:
                        import utils.system as syst

                        safe_names = ", ".join(f"{item['type']}:{item['name']}" for item in unknown_pets).replace("'", "")
                        syst.notification.notify(
                            f"Özel pet ({pet_types}): {safe_names}",
                            f"{pet_types} Pet Bulundu",
                        )
                    except Exception:
                        pass
                    if self.webhook_settings.enabled:
                        ping_id = self.webhook_settings.pingUserId or str(self.bot.user.id)
                        await self.bot.send_webhook(
                            "on_unknown_pet",
                            pingid=ping_id,
                            pet_types=pet_types,
                            unknown_emojis=unknown_str,
                            emoji_image_url=first_url,
                            message_line=msg_line[:300],
                        )
                    await self.bot.log(
                        t("modules.hunt_pet", types=pet_types, pets=unknown_str),
                        "#FFD43B",
                    )

                # Handle updation of rank held (sell/sac)
                for result in result_list:
                    # Should be okay... hopefully
                    self.bot.animal_rank_in_zoo[result["rank"]] = True

                # Trio loop handles scheduling wh -> wb -> owo and random sleep.


async def setup(bot):
    await bot.add_cog(Hunt(bot))
