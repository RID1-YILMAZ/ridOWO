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
import re

from discord.ext import commands
from discord.ext.commands import ExtensionNotLoaded

from core.cogs._BASE import BaseCog
from utils.system.notification import notify

won_pattern = r"and won <:cowoncy:\d+> ([\d,]+)"
lose_pattern = r"bet <:cowoncy:\d+> ([\d,]+)"

"""
NOTE:
fix it spamming "won nothing"
"""


class Slots(BaseCog):
    def __init__(self, bot):
        super().__init__(bot)
        self.cmd = {
            "cmd_name": self.bot.alias["slots"]["normal"],
            "cmd_arguments": None,
            "prefix": True,
            "checks": True,
            "id": "slots",
        }
        self.turns_lost = 0
        self.exceeded_max_amount = False

        self.gamble_flags = {
            "goal_reached": False,
            "amount_exceeded": False,
            "no_balance": False,
        }

    @property
    def gamble_settings(self):
        return self.bot.settings_dict.gamble

    @property
    def settings(self):
        return self.bot.settings_dict.gamble.slots

    @property
    def cooldowns(self):
        return self.bot.settings_dict.cooldowns

    async def cog_load(self):
        if not self.settings.enabled:
            try:
                asyncio.create_task(self.bot.unload_cog("core.cogs.slots"))
            except ExtensionNotLoaded:
                pass
        else:
            asyncio.create_task(self.start_slots(startup=True))

    async def cog_unload(self):
        await self.bot.ch.remove_queue(id="slots")

    async def start_slots(self, startup=False):
        goal_settings = self.gamble_settings.goals
        try:
            if startup:
                await self.bot.sleep_till(self.cooldowns.briefCooldown)
            else:
                await self.bot.ch.remove_queue(id="slots")
                await self.bot.sleep(self.settings.get_cd())

            amount_to_gamble = int(
                self.settings.startValue * (self.settings.multiplier**self.turns_lost)
            )

            # Goal system check
            if (
                goal_settings.enabled
                and self.bot.stats.gain_or_lose > goal_settings.amount
            ):
                if not self.gamble_flags["goal_reached"]:
                    self.gamble_flags["goal_reached"] = True
                    await self.bot.log(
                        t("games.goal_reached", cur=self.bot.stats.gain_or_lose, target=goal_settings.amount, game="slots"),
                        "#4a270c",
                    )
                    notify(
                        t("games.goal_reached", cur=self.bot.stats.gain_or_lose, target=goal_settings.amount, game="slots"),
                        "Slots - Goal reached",
                    )

                await self.bot.sleep_till(self.cooldowns.moderateCooldown)
                return await self.start_slots()
            elif self.gamble_flags["goal_reached"]:
                self.gamble_flags["goal_reached"] = False

            # Balance check
            if (
                amount_to_gamble > self.bot.stats.balance
                and self.bot.stats.has_updated_balance
            ):
                if not self.gamble_flags["no_balance"]:
                    self.gamble_flags["no_balance"] = True
                    await self.bot.log(
                        t("games.exceeds_balance", amt=amount_to_gamble, bal=self.bot.stats.balance, game="slots"),
                        "#4a270c",
                    )
                    notify(
                        t("games.exceeds_balance", amt=amount_to_gamble, bal=self.bot.stats.balance, game="slots"),
                        "Slots - Insufficient balance",
                    )

                await self.bot.sleep_till(self.cooldowns.moderateCooldown)
                return await self.start_slots()
            elif self.gamble_flags["no_balance"]:
                await self.bot.log(
                    t("games.balance_regained", bal=self.bot.stats.balance, game="slots"),
                    "#4a270c",
                )
                self.gamble_flags["no_balance"] = False

            allottedAmount = self.gamble_settings.allottedAmount
            # Allotted value check
            if self.bot.stats.gain_or_lose + (allottedAmount - amount_to_gamble) <= 0:
                if not self.gamble_flags["amount_exceeded"]:
                    self.gamble_flags["amount_exceeded"] = True
                    await self.bot.log(
                        t("games.allotted_exceeded", amt=allottedAmount, game="slots"),
                        "#4a270c",
                    )
                    notify(
                        t("games.allotted_exceeded", amt=allottedAmount, game="slots"),
                        "Slots - Alloted value exceeded",
                    )

                await self.bot.sleep_till(self.cooldowns.moderateCooldown)
                return await self.start_slots()
            elif self.gamble_flags["amount_exceeded"]:
                self.gamble_flags["amount_exceeded"] = False

            if amount_to_gamble > 250000:
                await self.bot.log(
                    t("games.threshold_exceeded", amt=amount_to_gamble, game="slots"),
                    "#4a270c",
                )
                notify(
                    t("games.threshold_exceeded", amt=amount_to_gamble, game="slots"),
                    "Slots - Exceeded 250k limit",
                )
                self.exceeded_max_amount = True
            else:
                self.cmd["cmd_arguments"] = str(amount_to_gamble)
                await self.bot.ch.put_queue(self.cmd)

        except Exception as e:
            await self.bot.log(t("games.err", err=e, game="slots", fn="start_slots"), "#c25560")

    @commands.Cog.listener()
    async def on_message_edit(self, before, after):
        if before.author.id != 408785106942164992:
            return
        if before.channel.id != self.bot.channel_id:
            return
        if self.exceeded_max_amount:
            return
        nick = self.bot.get_nick(before.guild.me)

        if nick not in after.content:
            return

        if "slots" in after.content.lower():
            if "and won nothing... :c" in after.content:
                """Lose cash"""
                match = int(
                    re.search(lose_pattern, after.content).group(1).replace(",", "")
                )

                self.bot.update_cash(match, reduce=True)
                self.bot.stats.gain_or_lose -= match

                self.turns_lost += 1
                await self.bot.log(
                    t("games.lost", amt=match, game="slots", net=self.bot.stats.gain_or_lose),
                    "#993f3f",
                )
                await self.start_slots()
                self.bot.db.update_gamble_db("losses")
            else:
                if (
                    "<:eggplant:417475705719226369>" in after.content.lower()
                    and "and won" in after.content.lower()
                ):
                    """Didn't lose case but earned nothing"""
                    await self.bot.log(t("games.draw", game="slots"), "#ffafaf")
                    await self.start_slots()

                elif "and won" in after.content.lower():
                    """won cash"""
                    won_match = int(
                        re.search(won_pattern, after.content).group(1).replace(",", "")
                    )
                    lose_match = int(
                        re.search(lose_pattern, after.content).group(1).replace(",", "")
                    )
                    profit = won_match - lose_match

                    self.bot.update_cash(profit)
                    self.bot.stats.gain_or_lose += profit

                    self.turns_lost = 0
                    await self.bot.log(
                        t("games.won", amt=won_match, game="slots", net=self.bot.stats.gain_or_lose),
                        "#536448",
                    )
                    await self.start_slots()
                    self.bot.db.update_gamble_db("wins")


async def setup(bot):
    await bot.add_cog(Slots(bot))
