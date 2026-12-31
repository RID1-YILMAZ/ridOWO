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

won_pattern = r"you won \*\*<:cowoncy:\d+> ([\d,]+)"
lose_pattern = r"spent \*\*<:cowoncy:\d+> ([\d,]+)"


class Coinflip(BaseCog):
    def __init__(self, bot):
        super().__init__(bot)
        self.cmd = {
            "cmd_name": self.bot.alias["coinflip"]["normal"],
            "cmd_arguments": None,
            "prefix": True,
            "checks": True,
            "id": "coinflip",
        }
        self.turns_lost = 0
        self.exceeded_max_amount = False
        self.test = self.bot.settings_dict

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
        return self.bot.settings_dict.gamble.coinflip

    @property
    def cooldowns(self):
        return self.bot.settings_dict.cooldowns

    async def cog_load(self):
        if not self.settings.enabled:
            try:
                asyncio.create_task(self.bot.unload_cog("core.cogs.coinflip"))
            except ExtensionNotLoaded as e:
                print(e)
            except Exception as e:
                print(e)
        else:
            asyncio.create_task(self.start_cf(startup=True))

    async def cog_unload(self):
        await self.bot.ch.remove_queue(id="coinflip")

    async def start_cf(self, startup=False):
        goal_system = self.gamble_settings.goals
        try:
            if startup:
                await self.bot.sleep_till(self.cooldowns.briefCooldown)
            else:
                await self.bot.ch.remove_queue(id="coinflip")
                await self.bot.sleep(self.settings.get_cd())

            amount_to_gamble = int(
                self.settings.startValue * (self.settings.multiplier**self.turns_lost)
            )

            # Goal system check
            if goal_system.enabled and self.bot.stats.gain_or_lose > goal_system.amount:
                if not self.gamble_flags["goal_reached"]:
                    self.gamble_flags["goal_reached"] = True
                    await self.bot.log(
                        t("games.goal_reached", cur=self.bot.stats.gain_or_lose, target=goal_system.amount, game="coinflip"),
                        "#4a270c",
                    )
                    notify(
                        t("games.goal_reached", cur=self.bot.stats.gain_or_lose, target=goal_system.amount, game="coinflip"),
                        "Coinflip - Goal reached",
                    )

                await self.bot.sleep_till(self.cooldowns.moderateCooldown)
                return await self.start_cf()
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
                        t("games.exceeds_balance", amt=amount_to_gamble, bal=self.bot.stats.balance, game="coinflip"),
                        "#4a270c",
                    )
                    notify(
                        t("games.exceeds_balance", amt=amount_to_gamble, bal=self.bot.stats.balance, game="coinflip"),
                        "Coinflip - Insufficient balance",
                    )

                await self.bot.sleep_till(self.cooldowns.moderateCooldown)
                return await self.start_cf()
            elif self.gamble_flags["no_balance"]:
                await self.bot.log(
                    t("games.balance_regained", bal=self.bot.stats.balance, game="coinflip"),
                    "#4a270c",
                )
                self.gamble_flags["no_balance"] = False

            # Allotted value check
            allottedAmount = self.gamble_settings.allottedAmount
            if self.bot.stats.gain_or_lose + (allottedAmount - amount_to_gamble) <= 0:
                if not self.gamble_flags["amount_exceeded"]:
                    self.gamble_flags["amount_exceeded"] = True
                    await self.bot.log(
                        t("games.allotted_exceeded", amt=allottedAmount, game="coinflip"),
                        "#4a270c",
                    )
                    notify(
                        f"Alloted value ({allottedAmount}) exceeded, stopping coinflip!",
                        "Coinflip - Alloted value exceeded",
                    )

                await self.bot.sleep_till(self.cooldowns.moderateCooldown)
                return await self.start_cf()
            elif self.gamble_flags["amount_exceeded"]:
                self.gamble_flags["amount_exceeded"] = False

            if amount_to_gamble > 250000:
                await self.bot.log(
                    t("games.threshold_exceeded", amt=amount_to_gamble, game="coinflip"),
                    "#4a270c",
                )
                notify(
                    t("games.threshold_exceeded", amt=amount_to_gamble, game="coinflip"),
                    "Coinflip - Exceeded 250k limit",
                )
                self.exceeded_max_amount = True
            else:
                self.cmd["cmd_arguments"] = str(amount_to_gamble)
                option = self.settings.options.random_choice()

                if option == "h":
                    option = ""

                self.cmd["cmd_arguments"] += f" {option}".rstrip()
                await self.bot.ch.put_queue(self.cmd)

        except Exception as e:
            await self.bot.log(t("games.err", err=e, game="coinflip", fn="start_cf"), "#c25560")

    @commands.Cog.listener()
    async def on_message_edit(self, before, after):
        if before.author.id != 408785106942164992:
            return
        if before.channel.id != self.bot.channel_id:
            return
        if self.exceeded_max_amount:
            return

        nick = self.bot.get_nick(before)

        if nick not in after.content:
            return

        if "chose" in after.content.lower():
            try:
                if "and you lost it all... :c" in after.content.lower():
                    self.turns_lost += 1
                    match = int(
                        re.search(lose_pattern, after.content).group(1).replace(",", "")
                    )

                    self.bot.update_cash(match, reduce=True)
                    self.bot.stats.gain_or_lose -= match

                    await self.bot.log(
                        t("games.lost", amt=match, game="coinflip", net=self.bot.stats.gain_or_lose),
                        "#993f3f",
                    )
                    await self.start_cf()
                    self.bot.db.update_gamble_db("losses")
                else:
                    won_match = int(
                        re.search(won_pattern, after.content).group(1).replace(",", "")
                    )
                    lose_match = int(
                        re.search(lose_pattern, after.content).group(1).replace(",", "")
                    )
                    self.turns_lost = 0
                    profit = won_match - lose_match

                    self.bot.update_cash(profit)
                    self.bot.stats.gain_or_lose += profit

                    await self.bot.log(
                        t("games.won", amt=won_match, game="coinflip", net=self.bot.stats.gain_or_lose),
                        "#536448",
                    )
                    await self.start_cf()
                    self.bot.db.update_gamble_db("wins")
            except Exception as e:
                await self.bot.log(
                    t("games.err", err=e, game="coinflip", fn="on_message_edit"), "#c25560"
                )


async def setup(bot):
    await bot.add_cog(Coinflip(bot))
