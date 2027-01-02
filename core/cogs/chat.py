from utils.i18n import available_codes, get_language, list_languages, set_language, t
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
import json
import os
import shlex
import time
import unicodedata
from datetime import datetime, timedelta

from discord.ext import commands

from core.cogs._BASE import BaseCog


EVENT_EMOJI_RE = re.compile(
    r"(?:[\U0001F300-\U0001FAFF]|[\u2600-\u27BF]|[\u2300-\u23FF]|[\u2B50\u2B55\u2934\u2935\u3030\u303D\u3297\u3299])(?:\uFE0F|\u200D(?:[\U0001F300-\U0001FAFF\u2600-\u27BF]))*"
)


CFG_ALIASES = {
    "prefix": "setprefix",
    "slash": "useSlashCommands",
    "mail": "claimMail",
    "daily": "autoDaily",
    "cashcheck": "cashCheck",
    "hunt": "commands.hunt.enabled",
    "battle": "commands.battle.enabled",
    "streakconsole": "commands.battle.showStreakInConsole",
    "streaknotify": "commands.battle.notifyStreakLoss",
    "owo": "commands.owo.enabled",
    "pray": "commands.pray.enabled",
    "prayping": "commands.pray.pingUser",
    "praycount": "commands.pray.count",
    "curse": "commands.curse.enabled",
    "curseping": "commands.curse.pingUser",
    "lottery": "commands.lottery.enabled",
    "lotteryamount": "commands.lottery.amount",
    "lvlgrind": "commands.lvlGrind.enabled",
    "cookie": "commands.cookie.enabled",
    "shop": "commands.shop.enabled",
    "huntbot": "commands.autoHuntBot.enabled",
    "huntbotcash": "commands.autoHuntBot.cashToSpend",
    "pup": "commands.pup.enabled",
    "piku": "commands.piku.enabled",
    "run": "commands.run.enabled",
    "army": "commands.army.enabled",
    "sell": "animal.sell.enabled",
    "sac": "animal.sac.enabled",
    "gambleamount": "gamble.allottedAmount",
    "gamblegoal": "gamble.goalSystem.amount",
    "coinflip": "gamble.coinflip.enabled",
    "slots": "gamble.slots.enabled",
    "blackjack": "gamble.blackjack.enabled",
    "boss": "bossBattle.enabled",
    "giveaway": "giveawayJoiner.enabled",
    "autosleep": "sleep.enabled",
    "sleepfreq": "sleep.frequencyPercentage",
    "misspell": "misspell.enabled",
    "quest": "autoQuest.enabled",
    "gems": "autoUse.gems.enabled",
    "lootbox": "autoUse.autoLootbox",
    "crate": "autoUse.autoCrate",
    "rb.hunt": "defaultCooldowns.reactionBot.huntAndBattle",
    "rb.owo": "defaultCooldowns.reactionBot.owo",
    "rb.pray": "defaultCooldowns.reactionBot.prayAndCurse",
}


class Chat(BaseCog):
    def __init__(self, bot):
        super().__init__(bot)
        self.timed_task = None  # track active timed task so we can cancel it
        self.loop_task = None  # track active channel loop task
        self.loop_channels = []  # ordered list of channel IDs for .loopchannels
        self.loop_index = 0
        self.loop_interval = None  # seconds between switches for .looptime
        self.rsearch_file = os.path.join("utils", "data", "rsearch.json")
        self.rsearch_terms = []  # searched keywords/emojis for .rsearch
        self.rsearch_must_contain = []  # optional filter words before '|'
        self._load_rsearch()
        self.loner_file = os.path.join("utils", "data", "loner.json")
        self.loner_enabled = True
        self.loner_allow_ids = set()
        self._load_loner()
        self._alert_cooldowns = {}  # {(tur, ch_id, author_id): last_ts}
        self._alert_cooldown_sec = 25
        self.eventsearch_expires_at = None
        self.eventsearch_file = os.path.join("utils", "data", "eventsearch.json")
        self.eventsearch_emojis = []
        self._load_eventsearch()
        self.nicksearch_file = os.path.join("utils", "data", "nicksearch.json")
        self.nicksearch_names = []
        self._load_nicksearch()

    @property
    def settings(self):
        return self.bot.global_settings_dict.textCommands

    @property
    def webhook_settings(self):
        return self.bot.global_settings_dict.webhook

    def cog_unload(self):
        if self.timed_task and not self.timed_task.done():
            self.timed_task.cancel()
        if self.loop_task and not self.loop_task.done():
            self.loop_task.cancel()

    def parse_seconds(self, text: str):
        """
        parse a duration string from the end of a command
        supports plain seconds (30) or suffixed (30s, 2m, 1h)
        returns float seconds or None if not parseable
        """
        text = text.strip()
        if not text:
            return None
        try:
            multipliers = {"s": 1, "m": 60, "h": 3600}
            if text[-1].lower() in multipliers:
                return float(text[:-1]) * multipliers[text[-1].lower()]
            return float(text)
        except ValueError:
            return None

    async def handle_webhook(self, new_channel):
        if not (
            self.webhook_settings.enabled
            and self.webhook_settings.others.logChannelSwitch
        ):
            return

        await self.bot.send_webhook(
            "on_channel_switch",
            new_channel_name=new_channel.name,
            new_channel_id=new_channel.id,
            new_channel_guild=new_channel.guild,
        )

    async def _switch_to_channel_id(self, channel_id: int, source: str = "switch"):
        try:
            new_channel = await self.bot.fetch_channel(channel_id)
            if new_channel:
                await self.bot.empty_checks_and_switch(new_channel)
                await self.handle_webhook(new_channel)
                await self.bot.log(
                    f"[{source}] Kanal değiştirildi -> {new_channel.id}",
                    "#87875f",
                )
                return True
        except Exception as e:
            await self.bot.log(
                f"[{source}] Kanal değiştirilemedi ({channel_id}): {e}",
                "#c25560",
            )
        return False

    def _stop_loop_task(self):
        if self.loop_task and not self.loop_task.done():
            self.loop_task.cancel()
        self.loop_task = None

    def _restart_loop_task(self):
        self._stop_loop_task()
        if self.loop_channels and self.loop_interval and self.loop_interval > 0:
            self.loop_task = asyncio.create_task(self._channel_loop_runner())

    async def _channel_loop_runner(self):
        try:
            while self.loop_channels and self.loop_interval and self.loop_interval > 0:
                target_id = self.loop_channels[self.loop_index]
                if getattr(self.bot, "channel_id", None) != target_id:
                    await self._switch_to_channel_id(target_id, source="loopchannels")

                await asyncio.sleep(self.loop_interval)

                if not self.loop_channels:
                    break
                self.loop_index = (self.loop_index + 1) % len(self.loop_channels)
        except asyncio.CancelledError:
            return

    def _load_rsearch(self):
        try:
            if os.path.exists(self.rsearch_file):
                with open(self.rsearch_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                terms = data.get("terms", [])
                must = data.get("must_contain", [])
                if isinstance(terms, list):
                    self.rsearch_terms = [str(x).strip() for x in terms if str(x).strip()]
                if isinstance(must, list):
                    self.rsearch_must_contain = [str(x).strip() for x in must if str(x).strip()]
        except Exception:
            pass

    def _save_rsearch(self):
        try:
            os.makedirs(os.path.dirname(self.rsearch_file), exist_ok=True)
            with open(self.rsearch_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "terms": self.rsearch_terms,
                        "must_contain": self.rsearch_must_contain,
                    },
                    f,
                    indent=2,
                    ensure_ascii=False,
                )
        except Exception:
            pass

    def _extract_message_text(self, message) -> str:
        parts = []
        if getattr(message, "content", None):
            parts.append(message.content)
        for embed in getattr(message, "embeds", []) or []:
            if embed.title:
                parts.append(embed.title)
            if embed.description:
                parts.append(embed.description)
            for field in getattr(embed, "fields", []) or []:
                if field.name:
                    parts.append(field.name)
                if field.value:
                    parts.append(field.value)
        return "\n".join(parts)

    def _load_loner(self):
        try:
            if os.path.exists(self.loner_file):
                with open(self.loner_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.loner_enabled = bool(data.get("enabled", True))
                self.loner_allow_ids = {int(x) for x in data.get("allow_ids", []) if str(x).isdigit()}
        except Exception:
            pass

    def _save_loner(self):
        try:
            os.makedirs(os.path.dirname(self.loner_file), exist_ok=True)
            with open(self.loner_file, "w", encoding="utf-8") as f:
                json.dump(
                    {"enabled": self.loner_enabled, "allow_ids": sorted(self.loner_allow_ids)},
                    f, indent=2, ensure_ascii=False,
                )
        except Exception:
            pass

    def _is_on_alert_cooldown(self, kind: str, channel_id: int, author_id: int) -> bool:
        now = time.monotonic()
        key = (kind, int(channel_id), int(author_id))
        last = self._alert_cooldowns.get(key, 0.0)
        if now - last < self._alert_cooldown_sec:
            return True
        self._alert_cooldowns[key] = now
        return False

    @staticmethod
    def _parse_event_end_time(text: str):
        m = re.search(r"saat\s*(\d{1,2})[.:](\d{2})", text, re.IGNORECASE)
        if not m:
            m = re.search(r"(\d{1,2})[.:](\d{2})\s*(?:'?[dt][ae]\s*bit|bit|kadar)", text, re.IGNORECASE)
        if not m:
            return None
        hh, mm = int(m.group(1)), int(m.group(2))
        if not (0 <= hh <= 23 and 0 <= mm <= 59):
            return None
        now = datetime.now()
        target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        return target.timestamp()

    def _load_eventsearch(self):
        try:
            if os.path.exists(self.eventsearch_file):
                with open(self.eventsearch_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data.get("emojis", []), list):
                    self.eventsearch_emojis = [str(x).strip() for x in data["emojis"] if str(x).strip()]
                exp = data.get("expires_at")
                self.eventsearch_expires_at = float(exp) if exp else None
        except Exception:
            pass

    def _save_eventsearch(self):
        try:
            os.makedirs(os.path.dirname(self.eventsearch_file), exist_ok=True)
            with open(self.eventsearch_file, "w", encoding="utf-8") as f:
                json.dump({"emojis": self.eventsearch_emojis, "expires_at": self.eventsearch_expires_at}, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    @staticmethod
    def _extract_unicode_emojis(text: str):
        cleaned = re.sub(r"<a?:\w+:\d+>", " ", text)
        cleaned = re.sub(r"https?://\S+", " ", cleaned)
        cleaned = re.sub(r"[\U0001F1E6-\U0001F1FF]+", " ", cleaned)
        paren = []
        for g in re.findall(r"\(([^)]+)\)", cleaned):
            found = EVENT_EMOJI_RE.findall(g)
            if len(found) >= 2:
                paren.extend(found)
        raw = paren if paren else EVENT_EMOJI_RE.findall(cleaned)
        seen, res = set(), []
        for e in raw:
            n = e.replace("\ufe0f", "")
            if n not in seen:
                seen.add(n)
                res.append(e)
        return res

    async def _handle_eventsearch_match(self, message):
        if not self.eventsearch_emojis:
            return
        if self.eventsearch_expires_at and time.time() >= self.eventsearch_expires_at:
            self.eventsearch_emojis = []
            self.eventsearch_expires_at = None
            self._save_eventsearch()
            msg = "Etkinlik süresi dolduğu için emoji araması otomatik kapatıldı."
            await self.bot.log(f"[eventsearch] {msg}", "#87875f")
            await self._send_info_webhook("Event Search Süresi Doldu", msg)
            return
        if message.author.id == self.bot.user.id:
            return
        if message.channel.id != getattr(self.bot, "channel_id", None):
            return
        last_sw = getattr(self.bot, "last_channel_switch_time", 0.0)
        if last_sw and (time.monotonic() - last_sw) < 60:
            return
        haystack = self._extract_message_text(message)
        if not haystack:
            return
        hn = haystack.replace("\ufe0f", "")
        matched = [e for e in self.eventsearch_emojis if e.replace("\ufe0f", "") in hn]
        if not matched:
            return
        ms = " ".join(matched)
        author_name = getattr(message.author, "display_name", None) or str(message.author)
        preview = haystack.replace("\n", " ").strip()[:250]
        try:
            import utils.system as syst
            syst.notification.notify(f"Eşleşen: {ms} | {preview[:120]}".replace("'", ""), "Event Search Eşleşmesi!")
        except Exception as e:
            await self.bot.log(f"[eventsearch] Bildirim gönderilemedi: {e}", "#c25560")
        if self.webhook_settings.enabled:
            try:
                await self.bot.send_webhook(
                    "on_event_search",
                    pingid=self.webhook_settings.pingUserId or str(self.bot.user.id),
                    matched_emojis=ms, author_name=author_name,
                    channel_id=message.channel.id, message_url=getattr(message, "jump_url", ""),
                    message_preview=preview or "(boş mesaj)",
                )
            except Exception as e:
                await self.bot.log(f"[eventsearch] Webhook gönderilemedi: {e}", "#c25560")
        await self.bot.log(f"[eventsearch] Eşleşme ({ms}) -> {getattr(message, 'jump_url', message.channel.id)}", "#52b179")

    def _resolve_alert_audio_path(self, path: str):
        for c in (os.path.join(os.getcwd(), "audio", path), os.path.join(os.getcwd(), path)):
            if os.path.isfile(c):
                return c
        return None

    def _load_nicksearch(self):
        try:
            if os.path.exists(self.nicksearch_file):
                with open(self.nicksearch_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data.get("names", []), list):
                    self.nicksearch_names = [str(x).strip() for x in data["names"] if str(x).strip()]
        except Exception:
            pass

    def _save_nicksearch(self):
        try:
            os.makedirs(os.path.dirname(self.nicksearch_file), exist_ok=True)
            with open(self.nicksearch_file, "w", encoding="utf-8") as f:
                json.dump({"names": self.nicksearch_names}, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    @staticmethod
    def _normalize_turkish(text: str) -> str:
        tr = str.maketrans({"İ":"i","I":"i","ı":"i","Ş":"s","ş":"s","Ğ":"g","ğ":"g","Ü":"u","ü":"u","Ö":"o","ö":"o","Ç":"c","ç":"c"})
        folded = text.translate(tr).lower()
        return "".join(ch for ch in unicodedata.normalize("NFKD", folded) if not unicodedata.combining(ch))

    def _find_matched_nicks(self, text: str):
        if not self.nicksearch_names or not text:
            return []
        nt = self._normalize_turkish(text)
        out = []
        for name in self.nicksearch_names:
            nn = self._normalize_turkish(name)
            if nn and re.search(rf"(?<!\w){re.escape(nn)}(?!\w)", nt):
                out.append(name)
        return out

    async def _captcha_style_fx(self, toast_text: str, tag: str):
        try:
            from utils.system.system import on_mobile, run_system_command
            cap = self.bot.global_settings_dict.captcha
            if cap.playAudio.enabled:
                ap = self._resolve_alert_audio_path(cap.playAudio.path)
                if ap:
                    if on_mobile:
                        run_system_command(f"termux-media-player play {ap}", timeout=5, retry=True)
                    else:
                        from playsound3 import playsound
                        playsound(ap, block=False)
            if on_mobile:
                if cap.toast.enabled:
                    t = cap.toast.termuxToast
                    run_system_command(f"termux-toast -c {t.textColour} -b {t.backgroundColour} -g {t.position} '{toast_text.replace(chr(39), '')}'", timeout=5, retry=True)
                v_ms = int((cap.termux.vibrate.time if cap.termux.vibrate.enabled and cap.termux.vibrate.time else 5) * 1000)
                run_system_command(f"termux-vibrate -f -d {v_ms}", timeout=5, retry=True)
        except Exception as e:
            await self.bot.log(f"[{tag}] Uyarı efekti hatası: {e}", "#c25560")

    async def _handle_mention_alert(self, message):
        # Webhook ve kendi ridOWO bildirimlerini asla etiket sayma
        if getattr(message, "webhook_id", None):
            return
        if getattr(message.author, "bot", False) and str(getattr(message.author, "name", "")).lower() == "ridowo":
            return
        if self._is_on_alert_cooldown("mention", message.channel.id, message.author.id):
            return
        preview = (message.content or "").replace("\n", " ").strip()[:250] or "(ek/boş)"
        author = getattr(message.author, "display_name", None) or str(message.author)
        ch = getattr(message.channel, "name", str(message.channel.id))
        await self.bot.log(f"[etiket] {author} #{ch}: {preview}", "#cf5319")
        try:
            import utils.system as syst
            syst.notification.notify(f"{author} (#{ch}): {preview[:120]}".replace("'", ""), f"Etiket - {self.bot.username}!")
        except Exception:
            pass
        await self._captcha_style_fx(f"{author} (#{ch}) seni etiketledi!", "etiket")
        if self.webhook_settings.enabled:
            await self.bot.send_webhook(
                "on_mention_alert",
                pingid=self.webhook_settings.pingUserId or str(self.bot.user.id),
                author_name=author, author_id=message.author.id,
                channel_id=message.channel.id, message_url=getattr(message, "jump_url", ""),
                message_preview=preview,
            )

    async def _handle_nicksearch_alert(self, message, matched):
        if self._is_on_alert_cooldown("nick", message.channel.id, message.author.id):
            return
        preview = (message.content or "").replace("\n", " ").strip()[:250] or "(boş)"
        author = getattr(message.author, "display_name", None) or str(message.author)
        ch = getattr(message.channel, "name", str(message.channel.id))
        ms = ", ".join(matched)
        await self.bot.log(f"[nicksearch] {author} #{ch} ({ms}): {preview}", "#cf5319")
        try:
            import utils.system as syst
            syst.notification.notify(f"{author} (#{ch}) [{ms}]: {preview[:120]}".replace("'", ""), f"Nick Algılandı - {self.bot.username}!")
        except Exception:
            pass
        await self._captcha_style_fx(f"{author} (#{ch}) ismini yazdı: {ms}", "nicksearch")
        if self.webhook_settings.enabled:
            await self.bot.send_webhook(
                "on_nick_search",
                pingid=self.webhook_settings.pingUserId or str(self.bot.user.id),
                matched_nicks=ms, author_name=author, author_id=message.author.id,
                channel_id=message.channel.id, message_url=getattr(message, "jump_url", ""),
                message_preview=preview,
            )

    async def _handle_channel_message_alert(self, message):
        if message.author.id in self.loner_allow_ids:
            return
        if self._is_on_alert_cooldown("loner", message.channel.id, message.author.id):
            return
        preview = (message.content or "").replace("\n", " ").strip()[:250]
        if not preview:
            preview = f"({len(message.attachments)} ek)" if getattr(message, "attachments", None) else "(boş)"
        author = getattr(message.author, "display_name", None) or str(message.author)
        ch = getattr(message.channel, "name", str(message.channel.id))
        await self.bot.log(f"[uyarı] {author} #{ch}: {preview}", "#e03131")
        try:
            import utils.system as syst
            syst.notification.notify(f"{author} (#{ch}): {preview[:120]}".replace("'", ""), "Kanalda Mesaj Uyarısı!")
        except Exception:
            pass
        if self.webhook_settings.enabled:
            await self.bot.send_webhook(
                "on_channel_message_alert",
                pingid=self.webhook_settings.pingUserId or str(self.bot.user.id),
                author_name=author, author_id=message.author.id,
                channel_id=message.channel.id, message_url=getattr(message, "jump_url", ""),
                message_preview=preview,
            )

    async def _send_info_webhook(self, title: str, body: str):
        if not self.webhook_settings.enabled:
            return
        try:
            await self.bot.send_webhook(
                "on_command_info",
                info_title=title,
                info_body=body,
            )
        except Exception as e:
            await self.bot.log(f"[webhook] Bilgi gönderilemedi: {e}", "#c25560")

    async def _handle_reaction_search_match(self, message):
        if not self.rsearch_terms:
            return
        if message.author.id != self.bot.reaction_bot_id:
            return

        haystack = self._extract_message_text(message)
        if not haystack:
            return
        haystack_lower = haystack.lower()
        if self.rsearch_must_contain and not all(
            w.lower() in haystack_lower for w in self.rsearch_must_contain
        ):
            return
        matched = [t for t in self.rsearch_terms if t.lower() in haystack_lower]
        if not matched:
            return

        if self.rsearch_must_contain:
            matched_str = (
                f"Filtre: {', '.join(self.rsearch_must_contain)} | "
                f"Eşleşen: {', '.join(matched)}"
            )
        else:
            matched_str = ", ".join(matched)
        preview = haystack.replace("\n", " ").strip()
        if len(preview) > 250:
            preview = preview[:247] + "..."

        # Termux / sistem bildirimi
        try:
            import utils.system as syst

            safe_terms = matched_str.replace("'", "")
            safe_preview = preview[:120].replace("'", "")
            syst.notification.notify(
                f"Eşleşen: {safe_terms} | {safe_preview}",
                "Reaction Search Eşleşmesi",
            )
        except Exception as e:
            await self.bot.log(f"[rsearch] Bildirim gönderilemedi: {e}", "#c25560")

        # Webhook bildirimi
        if self.webhook_settings.enabled:
            try:
                ping_id = self.webhook_settings.pingUserId or str(self.bot.user.id)
                jump_url = getattr(message, "jump_url", "")
                await self.bot.send_webhook(
                    "on_reaction_search",
                    pingid=ping_id,
                    matched_terms=matched_str,
                    channel_id=message.channel.id,
                    message_url=jump_url,
                    message_preview=preview or "(boş mesaj)",
                )
            except Exception as e:
                await self.bot.log(f"[rsearch] Webhook gönderilemedi: {e}", "#c25560")

        await self.bot.log(
            f"[rsearch] Eşleşme bulundu ({matched_str}) -> {getattr(message, 'jump_url', message.channel.id)}",
            "#52b179",
        )

    def _parse_cash_amount(self, text: str, current: int):
        s = text.strip().lower().replace(",", "").replace("_", "")
        if not s:
            return None
        relative = 0
        if s[0] in ("+", "-"):
            relative = 1 if s[0] == "+" else -1
            s = s[1:].strip()
        if not s:
            return None
        mult = 1
        if s.endswith("k"):
            mult = 1_000
            s = s[:-1].strip()
        elif s.endswith("m"):
            mult = 1_000_000
            s = s[:-1].strip()
        try:
            val = int(round(float(s) * mult))
        except ValueError:
            return None
        if val < 0:
            return None
        if relative != 0:
            return max(1, current + relative * val)
        return val if val > 0 else None

    def _save_huntbot_cash(self, amount: int):
        cfg_path = os.path.join("config", "settings.json")
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        cfg["commands"]["autoHuntBot"]["cashToSpend"] = int(amount)
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=4, ensure_ascii=False)

    def _save_pray_channel(self, channel_id: int, enabled: bool = True):
        cfg_path = os.path.join("config", "settings.json")
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        for cmd_name in ("pray", "curse"):
            if cmd_name in cfg.get("commands", {}):
                cfg["commands"][cmd_name].setdefault("customChannel", {})
                cfg["commands"][cmd_name]["customChannel"]["enabled"] = bool(enabled)
                cfg["commands"][cmd_name]["customChannel"]["channelId"] = int(channel_id)
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=4, ensure_ascii=False)
            f.write("\n")

    def _save_pray_count(self, enabled: bool):
        cfg_path = os.path.join("config", "settings.json")
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        for cmd_name in ("pray", "curse"):
            if cmd_name in cfg.get("commands", {}):
                cfg["commands"][cmd_name]["count"] = bool(enabled)
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=4, ensure_ascii=False)
            f.write("\n")

    def _save_pray_user(self, user_id: int):
        cfg_path = os.path.join("config", "settings.json")
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        for cmd_name in ("pray", "curse"):
            if cmd_name in cfg.get("commands", {}):
                cfg["commands"][cmd_name]["userid"] = [int(user_id)]
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=4, ensure_ascii=False)
            f.write("\n")

    @staticmethod
    def _parse_cfg_value(raw: str):
        low = raw.strip().lower()
        if low in ("true", "on", "ac", "aç", "aktif"):
            return True
        if low in ("false", "off", "kapat", "dur", "pasif"):
            return False
        if (raw.startswith("[") and raw.endswith("]")) or (raw.startswith("{") and raw.endswith("}")):
            return json.loads(raw)
        if re.fullmatch(r"-?\d+", raw):
            return int(raw)
        if re.fullmatch(r"-?\d+\.\d+", raw):
            return float(raw)
        return raw

    @staticmethod
    def _flatten_cfg(obj, prefix=""):
        items = []
        for k, v in obj.items():
            path = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                items.extend(Chat._flatten_cfg(v, path))
            else:
                items.append((path, v))
        return items

    def _reload_settings_in_memory(self):
        try:
            from utils.config_models.settings import Settings
            cfg_path = os.path.join("config", "settings.json")
            with open(cfg_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.bot.settings_dict = Settings(data)
            return True
        except Exception:
            return False

    def _save_streak_notify(self, enabled: bool):
        cfg_path = os.path.join("config", "settings.json")
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        cfg["commands"]["battle"]["notifyStreakLoss"] = bool(enabled)
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=4, ensure_ascii=False)
            f.write("\n")

    async def timed_reverse(self, seconds: float):
        # sleep then reverse the bot state
        await asyncio.sleep(seconds)
        self.bot.ch.command_handler_status.sleep = False
        await self.bot.log("Uyku bitti — ridOWO devam ediyor.", "#87875f")
        await self._send_info_webhook("Uyku Bitti", "ridOWO tekrar devam ediyor.")

    @commands.Cog.listener()
    async def on_message(self, message):
        stop_cmd = f"{self.settings.prefix}{self.settings.stopCommand}"
        start_cmd = f"{self.settings.prefix}{self.settings.startCommand}"
        sleep_cmd = f"{self.settings.prefix}{self.settings.sleepCommand}"
        restart_cmd = f"{self.settings.prefix}{self.settings.restartCommand}"
        switchchannel_cmd = (
            f"{self.settings.prefix}{self.settings.switchChannelCommand}"
        )
        loopchannels_cmd = f"{self.settings.prefix}loopchannels"
        looptime_cmd = f"{self.settings.prefix}looptime"
        rsearch_cmd = f"{self.settings.prefix}rsearch"
        wah_cmd = f"{self.settings.prefix}wah"
        pray_cmd = f"{self.settings.prefix}pray"
        loner_cmd = f"{self.settings.prefix}loner"
        eventsearch_cmd = f"{self.settings.prefix}eventsearch"
        streak_cmd = f"{self.settings.prefix}streaknotify"
        nicksearch_cmd = f"{self.settings.prefix}nicksearch"
        praycount_cmd = f"{self.settings.prefix}praycount"
        status_cmd = f"{self.settings.prefix}status"
        cfg_cmd = f"{self.settings.prefix}cfg"
        web_cmd = f"{self.settings.prefix}web"
        help_cmd = f"{self.settings.prefix}help"

        # Reaction bot mesajlarını özel .rsearch listesine göre kontrol et
        if message.author.id == self.bot.reaction_bot_id and self.rsearch_terms:
            await self._handle_reaction_search_match(message)

        if self.eventsearch_emojis and message.author.id != self.bot.user.id:
            await self._handle_eventsearch_match(message)

        content = message.content.lower()
        ignored_ids = {self.bot.user.id, self.bot.owo_bot_id, self.bot.reaction_bot_id}
        # Kendi webhook ID'lerini URL'den cekip ignored_ids'e ekle
        _wh_cfg = getattr(self.bot.global_settings_dict, "webhook", None)
        for _u in (getattr(_wh_cfg, "webhookUrl", ""), getattr(_wh_cfg, "webhookCaptchaUrl", "")):
            _m = re.search(r"/webhooks/(\d+)/", str(_u or ""))
            if _m:
                ignored_ids.add(int(_m.group(1)))
        _is_wh = bool(getattr(message, "webhook_id", None)) or (
            getattr(message.author, "bot", False) and str(getattr(message.author, "name", "")).lower() == "ridowo"
        )
        if not _is_wh and message.author.id not in ignored_ids:
            is_mentioned = (
                self.bot.user in getattr(message, "mentions", [])
                or f"<@{self.bot.user.id}>" in message.content
                or f"<@!{self.bot.user.id}>" in message.content
            )
            matched_nicks = self._find_matched_nicks(message.content)
            if is_mentioned:
                await self._handle_mention_alert(message)
            elif matched_nicks:
                await self._handle_nicksearch_alert(message, matched_nicks)
            elif (
                self.loner_enabled
                and message.channel.id == getattr(self.bot, "channel_id", None)
                and not getattr(self.bot.ch.command_handler_status, "sleep", False)
            ):
                await self._handle_channel_message_alert(message)
        if message.author.id in [self.bot.user.id] + self.settings.allowedUsers:
            lang_cmd = f"{self.settings.prefix}lang"
            if content == lang_cmd or content.startswith(lang_cmd + " "):
                arg = content.removeprefix(lang_cmd).strip().lower()
                langs = list_languages()
                names = {l["code"]: l["native_name"] for l in langs}
                if not arg:
                    cur = get_language()
                    msg = t("lang.current", name=names.get(cur, cur.upper()), code=cur) + " | " + t("lang.usage")
                elif arg == "list":
                    msg = ", ".join([f"{l['code']} ({l['native_name']})" for l in langs])
                elif set_language(arg, persist=True):
                    msg = t("lang.changed", name=names.get(arg, arg.upper()), code=arg)
                else:
                    msg = t("lang.unknown", code=arg, available=", ".join(available_codes()))
                await self.bot.log(f"[lang] {msg}", "#ef4444")
                if hasattr(self.bot, "webhook_sender"):
                    try:
                        await self.bot.webhook_sender("on_command_info", description=msg)
                    except Exception:
                        pass
                return
            if content.startswith(stop_cmd):
                after = content.removeprefix(stop_cmd).strip()
                if after in ("pray", "curse", "pray-curse", "pray/curse"):
                    msg = "Pray/Curse duraklatıldı (ana işlevler devam ediyor)."
                    await self.bot.log(msg, "#87875f")
                    self.bot.ch.command_handler_status.pray_sleep = True
                    await self._send_info_webhook("Duraklatıldı (Pray/Curse)", msg)
                else:
                    msg = f"Ana işlevler duraklatıldı (pray/curse devam ediyor. Durdurmak için: `{stop_cmd} pray`)."
                    await self.bot.log(msg, "#87875f")
                    self.bot.ch.command_handler_status.sleep = True
                    await self._send_info_webhook("Duraklatıldı (Ana İşlevler)", msg)

            elif content.startswith(start_cmd):
                after = content.removeprefix(start_cmd).strip()
                if after in ("pray", "curse", "pray-curse", "pray/curse"):
                    msg = "Pray/Curse yeniden başlatıldı."
                    await self.bot.log(msg, "#87875f")
                    self.bot.ch.command_handler_status.pray_sleep = False
                    await self._send_info_webhook("Başlatıldı (Pray/Curse)", msg)
                else:
                    msg = "Ana işlevler yeniden başlatıldı."
                    await self.bot.log(msg, "#87875f")
                    self.bot.ch.command_handler_status.sleep = False
                    await self._send_info_webhook("Başlatıldı (Ana İşlevler)", msg)

            elif content.startswith(sleep_cmd):
                after = content.split(sleep_cmd, 1)[1].strip()  # get text after command
                seconds = self.parse_seconds(after)

                if seconds is None:
                    seconds = (
                        self.settings.defaultSleepDuration
                    )  # fallback to default if no valid duration provided
                    await self.bot.log(
                        f"Uyku komutu için geçersiz/boş süre. Varsayılan {seconds}s kullanılıyor.",
                        "#87875f",
                    )

                if self.timed_task and not self.timed_task.done():
                    self.timed_task.cancel()  # cancel any existing timed task
                await self.bot.log(
                    f"ridOWO {seconds} saniye uyutuluyor...",
                    "#87875f",
                )
                self.bot.ch.command_handler_status.sleep = True
                self.timed_task = asyncio.create_task(self.timed_reverse(seconds))
                await self._send_info_webhook("Uyku Modu", f"ridOWO `{seconds}` saniye uyutuldu.")

        if message.author.id == self.bot.user.id:
            if content.startswith(restart_cmd):
                await self.bot.log(
                    "Captcha sonrası ridOWO devam ettiriliyor...",
                    "#87875f",
                )
                self.bot.ch.command_handler_status.captcha = False
                await self._send_info_webhook("Captcha Devam", "Captcha kilidi kaldırıldı, bot devam ediyor.")
            elif content.startswith(switchchannel_cmd):
                msg = content.removeprefix(switchchannel_cmd).strip()
                match = re.search(r"\d+", msg)
                if not match or " " in msg:
                    await self.bot.log(f"Geçersiz komut kullanıldı - {content}", "#87875f")
                    return

                channel_id = int(match.group(0))
                await self._switch_to_channel_id(channel_id, source="switch_channel")

            elif content.startswith(loopchannels_cmd):
                arg = content.removeprefix(loopchannels_cmd).strip()
                if not arg:
                    status = (
                        "aktif"
                        if self.loop_task and not self.loop_task.done()
                        else "kapalı"
                    )
                    msg = f"Durum: **{status}** | Kanallar: `{self.loop_channels}` | Sıradaki indeks: `{self.loop_index}` | Süre: `{self.loop_interval}s`"
                    await self.bot.log(f"[loopchannels] {msg}", "#87875f")
                    await self._send_info_webhook("Kanal Döngüsü Durumu", msg)
                    return

                if arg in ("stop", "off", "kapat", "dur"):
                    self._stop_loop_task()
                    msg = "Kanal döngüsü durduruldu."
                    await self.bot.log(f"[loopchannels] {msg}", "#87875f")
                    await self._send_info_webhook("Kanal Döngüsü", msg)
                    return

                tokens = arg.split()
                if not all(t.isdigit() for t in tokens):
                    await self.bot.log(
                        f"[loopchannels] Geçersiz kanal ID listesi: {arg}. "
                        f"Örnek: {loopchannels_cmd} 123456789 987654321",
                        "#c25560",
                    )
                    return

                self.loop_channels = [int(t) for t in tokens]
                self.loop_index = 0

                if self.loop_interval is None:
                    self.loop_interval = float(self.settings.defaultSleepDuration)
                    await self.bot.log(
                        f"[loopchannels] {len(self.loop_channels)} kanal sıraya alındı. "
                        f"Süre ayarlanmadığı için varsayılan {self.loop_interval}s kullanılıyor "
                        f"(değiştirmek için: {looptime_cmd} 10m).",
                        "#87875f",
                    )
                else:
                    await self.bot.log(
                        f"[loopchannels] {len(self.loop_channels)} kanal sıraya alındı, "
                        f"her {self.loop_interval}s'de bir geçiş yapılacak.",
                        "#87875f",
                    )

                self._restart_loop_task()
                await self._send_info_webhook(
                    "Kanal Döngüsü Başlatıldı",
                    f"`{len(self.loop_channels)}` kanal sıraya alındı (`{self.loop_interval}s` aralıkla).",
                )

            elif content.startswith(rsearch_cmd):
                raw_arg = message.content[len(rsearch_cmd):].strip()
                if not raw_arg:
                    if self.rsearch_terms:
                        terms_str = ", ".join(self.rsearch_terms)
                        filter_str = (
                            f" | Zorunlu kelime: {', '.join(self.rsearch_must_contain)}"
                            if self.rsearch_must_contain
                            else ""
                        )
                        msg = f"Aktif arama ({len(self.rsearch_terms)}): {terms_str}{filter_str}"
                        await self.bot.log(f"[rsearch] {msg}", "#87875f")
                        await self._send_info_webhook("Reaction Search Listesi", msg)
                    else:
                        msg = f"Arama listesi boş. Örnek: `{rsearch_cmd} kelime1 :emoji:`"
                        await self.bot.log(f"[rsearch] {msg}", "#87875f")
                        await self._send_info_webhook("Reaction Search Listesi", msg)
                    return

                if raw_arg.lower() in ("stop", "off", "kapat", "dur", "clear", "temizle"):
                    self.rsearch_terms = []
                    self.rsearch_must_contain = []
                    self._save_rsearch()
                    msg = "Arama listesi temizlendi ve durduruldu."
                    await self.bot.log(f"[rsearch] {msg}", "#87875f")
                    await self._send_info_webhook("Reaction Search", msg)
                    return

                def _split_terms(text):
                    try:
                        parsed = shlex.split(text)
                    except ValueError:
                        parsed = text.split()
                    return [t.strip() for t in parsed if t.strip()]

                if "|" in raw_arg:
                    left, right = raw_arg.split("|", 1)
                    must_words = _split_terms(left)
                    terms = _split_terms(right)
                else:
                    must_words = []
                    terms = _split_terms(raw_arg)

                if not terms:
                    await self.bot.log(
                        f"[rsearch] Geçerli arama terimi girilmedi. Örnek: {rsearch_cmd} kelime | emoji1 emoji2",
                        "#c25560",
                    )
                    return

                self.rsearch_must_contain = must_words
                self.rsearch_terms = terms
                self._save_rsearch()
                filter_info = (
                    f" (zorunlu: {', '.join(self.rsearch_must_contain)})"
                    if self.rsearch_must_contain
                    else ""
                )
                msg = f"Yeni arama listesi ({len(self.rsearch_terms)}): {', '.join(self.rsearch_terms)}{filter_info}"
                await self.bot.log(f"[rsearch] {msg}", "#52b179")
                await self._send_info_webhook("Reaction Search Güncellendi", msg)

            elif content.startswith(help_cmd):
                help_text = (
                    "**🤖 ridOWO Komut Menüsü**\n\n"
                    "**⏯️ Durdur / Başlat**\n"
                    f"> `{stop_cmd}` — Ana işlevleri duraklatır (pray/curse sürer)\n"
                    f"> `{stop_cmd} pray` — Sadece pray/curse duraklatır\n"
                    f"> `{start_cmd}` — Ana işlevleri başlatır\n"
                    f"> `{start_cmd} pray` — Sadece pray/curse başlatır\n"
                    f"> `{sleep_cmd} 10m` — Süreli uyku (`s`, `m`, `h`)\n"
                    f"> `{restart_cmd}` — Captcha kilidini kaldırıp devam eder\n\n"
                    "**🔀 Kanal & Pray/Curse**\n"
                    f"> `{switchchannel_cmd} <id>` — Aktif kanalı değiştirir\n"
                    f"> `{loopchannels_cmd} <id1> <id2>` — Kanal döngüsü başlatır (`stop`)\n"
                    f"> `{looptime_cmd} 10m` — Döngü geçiş süresini ayarlar\n"
                    f"> `{pray_cmd} channel <id>` — Pray/Curse kanalını kaydeder (`off`)\n"
                    f"> `{pray_cmd} user <id>` — Pray/Curse hedefini kaydeder\n"
                    f"> `{praycount_cmd} [on|off|status|reset]` — x1, x2 sayacını yönetir\n\n"
                    "**🔔 Arama & Uyarılar**\n"
                    f"> `{loner_cmd} [on|off|status|allow <id>|unallow <id>|allowlist]` — Kanalda başkası yazarsa uyarır\n"
                    f"> `{eventsearch_cmd} <mesaj>` — Emojileri çıkarıp arar (`stop`, bitiş saati otomatik)\n"
                    f"> `{nicksearch_cmd} add <isim>` — İsim/varyant uyarısı (`remove`/`list`/`clear`)\n"
                    f"> `{rsearch_cmd} <terim>` — Reaction bot mesajlarında arar (`stop`)\n"
                    f"> `{streak_cmd} [on|off|status]` — Streak kaybı bildirimi\n\n"
                    "**⚙️ Config & Özet**\n"
                    f"> `{cfg_cmd} list [filtre]` — Tüm ayarları / takma adları listeler\n"
                    f"> `{cfg_cmd} get <yol>` — Bir ayarın değerini okur\n"
                    f"> `{cfg_cmd} set <yol> <değer>` — Ayarı canlı değiştirip kaydeder\n"
                    f"> `{cfg_cmd} toggle <yol>` — Açık/kapalı ayarını tersine çevirir\n"
                    f"> `{status_cmd}` (veya `.ozet`) — Tüm ayarların özetini webhook'a atar\n"
                    f"> `{wah_cmd} <miktar>` — HuntBot bütçesi (`10k`, `+500`)\n"
                    f"> `{web_cmd}` — Güncel Cloudflare linkini atar (`pass <şifre>`)\n"
                    f"> `{help_cmd}` — Bu menüyü gösterir\n"
                    "-# Otomatik: Etiket/nick uyarısı captcha tarzı titreşim/ses/bildirim atar (25 sn spam korumalı)."
                )
                try:
                    await message.channel.send(help_text)
                except Exception as e:
                    await self.bot.log(
                        f"[help] Mesaj gönderilemedi ({message.channel.id}): {e}",
                        "#c25560",
                    )

            elif content.startswith(wah_cmd):
                arg = content.removeprefix(wah_cmd).strip()
                hb = self.bot.settings_dict.commands.huntbot
                if not arg:
                    msg = f"Mevcut HuntBot bütçesi (`cashToSpend`): `{hb.cashToSpend}`"
                    await self.bot.log(f"[wah] {msg}", "#87875f")
                    await self._send_info_webhook("HuntBot Bütçesi", msg)
                    return

                new_amount = self._parse_cash_amount(arg, hb.cashToSpend)
                if new_amount is None:
                    await self.bot.log(
                        f"[wah] Geçersiz miktar: '{arg}'. Örnek: {wah_cmd} 6500 | {wah_cmd} 10k | {wah_cmd} +500",
                        "#c25560",
                    )
                    return

                hb.cashToSpend = new_amount
                try:
                    self._save_huntbot_cash(new_amount)
                    msg = f"HuntBot bütçesi `{new_amount}` olarak güncellendi ve kaydedildi."
                    await self.bot.log(f"[wah] {msg}", "#52b179")
                    await self._send_info_webhook("HuntBot Bütçesi Güncellendi", msg)
                except Exception as e:
                    await self.bot.log(
                        f"[wah] Bellekte {new_amount} yapıldı ama dosyaya yazılamadı: {e}",
                        "#c25560",
                    )

            elif content.startswith(pray_cmd):
                parts = content.removeprefix(pray_cmd).strip().split()
                if parts and parts[0] == "user":
                    p_cnf = self.bot.settings_dict.commands.pray
                    c_cnf = self.bot.settings_dict.commands.curse
                    if len(parts) == 1:
                        msg = f"Mevcut hedef — pray: `{p_cnf.user_id}` | curse: `{c_cnf.user_id}`"
                        await self.bot.log(f"[pray] {msg}", "#87875f")
                        await self._send_info_webhook("Pray/Curse Hedefi", msg)
                        return
                    uid_raw = parts[1].strip().strip("<@!>")
                    if not uid_raw.isdigit():
                        await self.bot.log(f"[pray] Geçersiz kullanıcı ID: {parts[1]}", "#c25560")
                        return
                    uid = int(uid_raw)
                    p_cnf.user_id = [uid]
                    c_cnf.user_id = [uid]
                    self._save_pray_user(uid)
                    msg = f"Pray/Curse hedefi <@{uid}> (`{uid}`) olarak güncellendi ve kaydedildi."
                    await self.bot.log(f"[pray] {msg}", "#52b179")
                    await self._send_info_webhook("Pray/Curse Hedefi Güncellendi", msg)
                    return

                if not parts or parts[0] != "channel":
                    await self.bot.log(f"[pray] Kullanım: {pray_cmd} channel <kanal_id|off> | {pray_cmd} user <kullanıcı_id>", "#87875f")
                    return
                pc, cc = self.bot.settings_dict.commands.pray.custom_channel, self.bot.settings_dict.commands.curse.custom_channel
                if len(parts) == 1:
                    msg = f"pray: `{pc.channel}` ({'açık' if pc.enabled else 'kapalı'}) | curse: `{cc.channel}` ({'açık' if cc.enabled else 'kapalı'})"
                    await self.bot.log(f"[pray] {msg}", "#87875f")
                    await self._send_info_webhook("Pray/Curse Kanalı", msg)
                    return
                v = parts[1].strip()
                if v in ("off", "stop", "kapat", "reset", "0"):
                    pc.enabled = cc.enabled = False
                    pc.channel = cc.channel = 0
                    self._save_pray_channel(0, False)
                    msg = "Özel kanal kapatıldı ve kaydedildi."
                    await self.bot.log(f"[pray] {msg}", "#52b179")
                    await self._send_info_webhook("Pray/Curse Kanalı", msg)
                    return
                if not v.isdigit():
                    await self.bot.log(f"[pray] Geçersiz kanal ID: {v}", "#c25560")
                    return
                nid = int(v)
                pc.enabled = cc.enabled = True
                pc.channel = cc.channel = nid
                self._save_pray_channel(nid, True)
                msg = f"Pray/Curse kanalı <#{nid}> (`{nid}`) olarak kaydedildi."
                await self.bot.log(f"[pray] {msg}", "#52b179")
                await self._send_info_webhook("Pray/Curse Kanalı Güncellendi", msg)

            elif content.startswith(loner_cmd):
                arg = content.removeprefix(loner_cmd).strip()
                parts = arg.split()
                if parts and parts[0] in ("allow", "izin"):
                    if len(parts) < 2 or not parts[1].isdigit():
                        await self.bot.log(f"[loner] Kullanım: {loner_cmd} allow <kullanıcı_id>", "#c25560")
                        return
                    uid = int(parts[1])
                    self.loner_allow_ids.add(uid)
                    self._save_loner()
                    msg = f"`{uid}` beyaz listeye eklendi (kanal mesaj uyarısından muaf)."
                    await self.bot.log(f"[loner] {msg}", "#52b179")
                    await self._send_info_webhook("Loner Beyaz Liste", msg)
                    return
                if parts and parts[0] in ("unallow", "remove", "rm", "sil"):
                    if len(parts) < 2 or not parts[1].isdigit():
                        await self.bot.log(f"[loner] Kullanım: {loner_cmd} unallow <kullanıcı_id>", "#c25560")
                        return
                    uid = int(parts[1])
                    self.loner_allow_ids.discard(uid)
                    self._save_loner()
                    msg = f"`{uid}` beyaz listeden çıkarıldı."
                    await self.bot.log(f"[loner] {msg}", "#52b179")
                    await self._send_info_webhook("Loner Beyaz Liste", msg)
                    return
                if arg in ("allowlist", "list", "liste"):
                    lst = ", ".join(f"`{u}`" for u in sorted(self.loner_allow_ids)) or "(boş)"
                    msg = f"Beyaz liste: {lst}"
                    await self.bot.log(f"[loner] {msg}", "#87875f")
                    await self._send_info_webhook("Loner Beyaz Liste", msg)
                    return
                if arg in ("status", "durum"):
                    msg = f"Durum: **{'AÇIK' if self.loner_enabled else 'KAPALI'}** | Beyaz liste: `{len(self.loner_allow_ids)}` kişi"
                    await self.bot.log(f"[loner] {msg}", "#87875f")
                    await self._send_info_webhook("Loner Modu", msg)
                    return
                if arg in ("on", "ac", "aç", "1", "aktif"):
                    self.loner_enabled = True
                elif arg in ("off", "stop", "kapat", "dur", "0", "pasif"):
                    self.loner_enabled = False
                elif not arg:
                    self.loner_enabled = not self.loner_enabled
                else:
                    await self.bot.log(f"[loner] Kullanım: {loner_cmd} [on|off|status|allow <id>|unallow <id>|allowlist]", "#c25560")
                    return
                self._save_loner()
                msg = f"Kanal mesaj uyarısı: **{'AÇIK' if self.loner_enabled else 'KAPALI'}** (kaydedildi)"
                await self.bot.log(f"[loner] {msg}", "#52b179" if self.loner_enabled else "#87875f")
                await self._send_info_webhook("Loner Modu", msg)

            elif content.startswith(eventsearch_cmd):
                raw = message.content[len(eventsearch_cmd):].strip()
                if not raw:
                    msg = f"Aktif ({len(self.eventsearch_emojis)}): {' '.join(self.eventsearch_emojis) or '(boş)'}"
                    await self.bot.log(f"[eventsearch] {msg}", "#87875f")
                    await self._send_info_webhook("Event Search Listesi", msg)
                    return
                if raw.lower() in ("stop", "off", "kapat", "dur", "clear", "temizle"):
                    self.eventsearch_emojis = []
                    self.eventsearch_expires_at = None
                    self._save_eventsearch()
                    msg = "Liste temizlendi ve durduruldu."
                    await self.bot.log(f"[eventsearch] {msg}", "#87875f")
                    await self._send_info_webhook("Event Search", msg)
                    return
                ems = self._extract_unicode_emojis(raw)
                if not ems:
                    msg = "Mesajda aranabilir emoji bulunamadı."
                    await self.bot.log(f"[eventsearch] {msg}", "#c25560")
                    await self._send_info_webhook("Event Search", msg)
                    return
                self.eventsearch_emojis = ems
                self.eventsearch_expires_at = self._parse_event_end_time(raw)
                self._save_eventsearch()
                bitis = f" | Otomatik bitiş: `{datetime.fromtimestamp(self.eventsearch_expires_at).strftime('%H:%M')}`" if self.eventsearch_expires_at else ""
                msg = f"{len(ems)} emoji aramada (aktif kanal + geçişten 1 dk sonra): {' '.join(ems)}{bitis}"
                await self.bot.log(f"[eventsearch] {msg}", "#52b179")
                await self._send_info_webhook("Event Search Güncellendi", msg)

            elif content.startswith(streak_cmd):
                arg = content.removeprefix(streak_cmd).strip()
                bc = self.bot.settings_dict.commands.battle
                if arg in ("status", "durum"):
                    msg = f"Durum: {'AÇIK' if bc.notify_streak_loss else 'KAPALI'}"
                    await self.bot.log(f"[streaknotify] {msg}", "#87875f")
                    await self._send_info_webhook("Streak Bildirimi", msg)
                    return
                if arg in ("on", "ac", "aç", "1", "aktif"):
                    nv = True
                elif arg in ("off", "stop", "kapat", "dur", "0", "pasif"):
                    nv = False
                elif not arg:
                    nv = not bool(bc.notify_streak_loss)
                else:
                    await self.bot.log(f"[streaknotify] Kullanım: {streak_cmd} [on|off|status]", "#c25560")
                    return
                bc.notify_streak_loss = nv
                self._save_streak_notify(nv)
                msg = f"Streak kaybı bildirimi {'AÇIK' if nv else 'KAPALI'} ve kaydedildi."
                await self.bot.log(f"[streaknotify] {msg}", "#52b179" if nv else "#87875f")
                await self._send_info_webhook("Streak Bildirimi", msg)

            elif content.startswith(nicksearch_cmd):
                raw = message.content[len(nicksearch_cmd):].strip()
                if not raw or raw.lower() in ("list", "liste", "status", "durum"):
                    msg = f"Liste ({len(self.nicksearch_names)}): {', '.join(self.nicksearch_names) or '(boş)'}"
                    await self.bot.log(f"[nicksearch] {msg}", "#87875f")
                    await self._send_info_webhook("Nick Search Listesi", msg)
                    return
                parts = raw.split(None, 1)
                act, val = parts[0].lower(), (parts[1].strip() if len(parts) > 1 else "")
                if act in ("clear", "stop", "off", "kapat", "dur", "temizle"):
                    self.nicksearch_names = []
                    self._save_nicksearch()
                    msg = "Liste temizlendi."
                    await self.bot.log(f"[nicksearch] {msg}", "#87875f")
                    await self._send_info_webhook("Nick Search", msg)
                    return
                if act in ("add", "ekle") and val:
                    if self._normalize_turkish(val) not in {self._normalize_turkish(n) for n in self.nicksearch_names}:
                        self.nicksearch_names.append(val)
                        self._save_nicksearch()
                    msg = f"Liste: {', '.join(self.nicksearch_names)}"
                    await self.bot.log(f"[nicksearch] {msg}", "#52b179")
                    await self._send_info_webhook("Nick Search Güncellendi", msg)
                    return
                if act in ("remove", "rm", "del", "sil") and val:
                    nd = self._normalize_turkish(val)
                    self.nicksearch_names = [n for n in self.nicksearch_names if self._normalize_turkish(n) != nd]
                    self._save_nicksearch()
                    msg = f"Kalan: {', '.join(self.nicksearch_names) or '(boş)'}"
                    await self.bot.log(f"[nicksearch] {msg}", "#52b179")
                    await self._send_info_webhook("Nick Search Güncellendi", msg)
                    return
                await self.bot.log(f"[nicksearch] Kullanım: {nicksearch_cmd} add <isim> | remove <isim> | list | clear", "#87875f")

            elif content.startswith(praycount_cmd):
                arg = content.removeprefix(praycount_cmd).strip()
                p_cnf = self.bot.settings_dict.commands.pray
                c_cnf = self.bot.settings_dict.commands.curse
                if arg in ("status", "durum"):
                    cnt_file = os.path.join("utils", "data", "pray_curse_counts.json")
                    ozet = "kayıt yok"
                    if os.path.exists(cnt_file):
                        try:
                            with open(cnt_file, "r", encoding="utf-8") as f:
                                data = json.load(f)
                            lines = [f"<#{cid}>: " + ", ".join(f"{k}=x{v}" for k, v in m.items()) for cid, m in data.items() if m]
                            if lines:
                                ozet = "\n".join(lines)
                        except Exception:
                            pass
                    msg = f"Durum: **{'AÇIK' if (p_cnf.count or c_cnf.count) else 'KAPALI'}**\n{ozet}"
                    await self.bot.log(f"[praycount] {msg}", "#87875f")
                    await self._send_info_webhook("Pray/Curse Sayaç Durumu", msg)
                    return
                if arg in ("reset", "sifirla", "sıfırla", "clear", "temizle"):
                    cnt_file = os.path.join("utils", "data", "pray_curse_counts.json")
                    if os.path.exists(cnt_file):
                        os.remove(cnt_file)
                    looper = self.bot.get_cog("Looper")
                    if looper and hasattr(looper, "pc_counts"):
                        looper.pc_counts = {}
                    msg = "Tüm kanal sayaçları sıfırlandı (sonraki x1'den başlar)."
                    await self.bot.log(f"[praycount] {msg}", "#52b179")
                    await self._send_info_webhook("Pray/Curse Sayaç Sıfırlandı", msg)
                    return
                if arg in ("on", "ac", "aç", "1", "aktif"):
                    nv = True
                elif arg in ("off", "stop", "kapat", "dur", "0", "pasif"):
                    nv = False
                elif not arg:
                    nv = not (bool(p_cnf.count) or bool(c_cnf.count))
                else:
                    await self.bot.log(f"[praycount] Kullanım: {praycount_cmd} [on|off|status|reset]", "#c25560")
                    return
                p_cnf.count = c_cnf.count = nv
                self._save_pray_count(nv)
                msg = f"Pray/Curse sayacı **{'AÇIK' if nv else 'KAPALI'}** ve kaydedildi."
                await self.bot.log(f"[praycount] {msg}", "#52b179" if nv else "#87875f")
                await self._send_info_webhook("Pray/Curse Sayacı", msg)

            elif content.startswith(status_cmd) or content.startswith(f"{self.settings.prefix}ozet"):
                st = self.bot.ch.command_handler_status
                p_cnf = self.bot.settings_dict.commands.pray
                c_cnf = self.bot.settings_dict.commands.curse
                b_cnf = self.bot.settings_dict.commands.battle
                es_exp = ""
                if self.eventsearch_expires_at:
                    es_exp = f" (bitiş `{datetime.fromtimestamp(self.eventsearch_expires_at).strftime('%H:%M')}`)"
                body = (
                    f"**Aktif Kanal:** <#{getattr(self.bot, 'channel_id', 0)}>\n"
                    f"**Ana İşlevler:** {'DURAKLATILDI' if st.sleep else 'AÇIK'} | **Captcha:** {'KİLİTLİ' if st.captcha else 'TEMİZ'}\n"
                    f"**Pray/Curse:** {'DURAKLATILDI' if st.pray_sleep else 'AÇIK'} | **Kanal:** <#{c_cnf.custom_channel.channel or p_cnf.custom_channel.channel}>\n"
                    f"**PrayCount:** {'AÇIK' if (p_cnf.count or c_cnf.count) else 'KAPALI'} | **Streak Bildirimi:** {'AÇIK' if b_cnf.notify_streak_loss else 'KAPALI'}\n"
                    f"**Loner:** {'AÇIK' if self.loner_enabled else 'KAPALI'} (beyaz liste: `{len(self.loner_allow_ids)}`)\n"
                    f"**EventSearch:** {' '.join(self.eventsearch_emojis) or '(boş)'}{es_exp}\n"
                    f"**NickSearch:** {', '.join(self.nicksearch_names) or '(boş)'}\n"
                    f"**Cooldown:** Bildirim spam koruması `{self._alert_cooldown_sec}s`"
                )
                await self.bot.log(f"[status] Özet webhook'a gönderildi.", "#52b179")
                await self._send_info_webhook("📊 Bot Durum Özeti", body)

            elif content.startswith(cfg_cmd):
                raw_arg = message.content[len(cfg_cmd):].strip()
                parts = raw_arg.split(None, 2)
                cfg_path = os.path.join("config", "settings.json")
                with open(cfg_path, "r", encoding="utf-8") as f:
                    cfg_data = json.load(f)

                if not parts or parts[0].lower() in ("list", "liste", "ls"):
                    flt = parts[1].lower() if len(parts) > 1 else ""
                    if not flt:
                        alias_txt = ", ".join(f"`{k}`" for k in sorted(CFG_ALIASES))
                        msg = f"**Kısa takma adlar:**\n{alias_txt}\n\nÖrnekler:\n`{cfg_cmd} list gamble`\n`{cfg_cmd} get hunt`\n`{cfg_cmd} set hunt off`\n`{cfg_cmd} toggle gems`"
                        await self.bot.log("[cfg] Takma ad listesi gönderildi.", "#87875f")
                        await self._send_info_webhook("Config Ayarları (.cfg)", msg)
                        return
                    matches = [(k, v) for k, v in self._flatten_cfg(cfg_data) if flt in k.lower()]
                    if not matches:
                        msg = f"`{flt}` ile eşleşen ayar bulunamadı."
                        await self.bot.log(f"[cfg] {msg}", "#87875f")
                        await self._send_info_webhook("Config Arama", msg)
                        return
                    lines = [f"`{k}` = `{v}`" for k, v in matches[:25]]
                    if len(matches) > 25:
                        lines.append(f"*(+{len(matches) - 25} sonuç daha, filtreyi daralt)*")
                    msg = "\n".join(lines)
                    await self.bot.log(f"[cfg] {len(matches)} ayar bulundu.", "#87875f")
                    await self._send_info_webhook(f"Config Listesi ({flt})", msg)
                    return

                action = parts[0].lower()
                if action in ("get", "oku") and len(parts) >= 2:
                    key_path = CFG_ALIASES.get(parts[1].lower(), parts[1])
                    cur = cfg_data
                    try:
                        for seg in key_path.split("."):
                            cur = cur[seg]
                        msg = f"`{key_path}` = `{cur}`"
                        await self.bot.log(f"[cfg] {msg}", "#87875f")
                        await self._send_info_webhook("Config Değeri", msg)
                    except (KeyError, TypeError):
                        await self.bot.log(f"[cfg] Bulunamadı: {key_path}", "#c25560")
                    return

                if action in ("toggle", "degistir") and len(parts) >= 2:
                    key_path = CFG_ALIASES.get(parts[1].lower(), parts[1])
                    segs = key_path.split(".")
                    cur = cfg_data
                    try:
                        for seg in segs[:-1]:
                            cur = cur[seg]
                        old_v = cur[segs[-1]]
                        if not isinstance(old_v, bool):
                            await self.bot.log(f"[cfg] `{key_path}` boolean değil ({type(old_v).__name__}).", "#c25560")
                            return
                        new_v = not old_v
                        cur[segs[-1]] = new_v
                        with open(cfg_path, "w", encoding="utf-8") as f:
                            json.dump(cfg_data, f, indent=4, ensure_ascii=False)
                            f.write("\n")
                        reloaded = self._reload_settings_in_memory()
                        note = "canlı uygulandı" if reloaded else "yeniden başlatınca aktif olur"
                        msg = f"`{key_path}`: `{old_v}` → **`{new_v}`** ({note})"
                        await self.bot.log(f"[cfg] {msg}", "#52b179")
                        await self._send_info_webhook("Config Güncellendi", msg)
                    except (KeyError, TypeError):
                        await self.bot.log(f"[cfg] Bulunamadı: {key_path}", "#c25560")
                    return

                if action in ("set", "ayarla") and len(parts) == 3:
                    key_path = CFG_ALIASES.get(parts[1].lower(), parts[1])
                    try:
                        new_v = self._parse_cfg_value(parts[2])
                    except Exception as e:
                        await self.bot.log(f"[cfg] Değer okunamadı: {e}", "#c25560")
                        return
                    segs = key_path.split(".")
                    cur = cfg_data
                    try:
                        for seg in segs[:-1]:
                            cur = cur[seg]
                        if segs[-1] not in cur:
                            await self.bot.log(f"[cfg] Anahtar bulunamadı: {key_path}", "#c25560")
                            return
                        old_v = cur[segs[-1]]
                        cur[segs[-1]] = new_v
                        with open(cfg_path, "w", encoding="utf-8") as f:
                            json.dump(cfg_data, f, indent=4, ensure_ascii=False)
                            f.write("\n")
                        reloaded = self._reload_settings_in_memory()
                        note = "canlı uygulandı" if reloaded else "yeniden başlatınca aktif olur"
                        msg = f"`{key_path}`: `{old_v}` → **`{new_v}`** ({note})"
                        await self.bot.log(f"[cfg] {msg}", "#52b179")
                        await self._send_info_webhook("Config Güncellendi", msg)
                    except (KeyError, TypeError):
                        await self.bot.log(f"[cfg] Bulunamadı: {key_path}", "#c25560")
                    return

                await self.bot.log(f"[cfg] Kullanım: {cfg_cmd} list [filtre] | get <yol> | set <yol> <değer> | toggle <yol>", "#87875f")

            elif content.startswith(web_cmd):
                raw_w = message.content[len(web_cmd):].strip()
                w_parts = raw_w.split()
                if w_parts and w_parts[0].lower() in ("pass", "password", "sifre", "şifre"):
                    if len(w_parts) == 2:
                        new_user, new_pw = (getattr(self.bot, "username", None) or getattr(getattr(self.bot, "user", None), "name", None) or "admin"), w_parts[1]
                    elif len(w_parts) >= 3:
                        new_user, new_pw = w_parts[1], w_parts[2]
                    else:
                        await self._send_info_webhook("Web Şifre", f"Kullanım: `{web_cmd} pass <yeni_şifre>` veya `{web_cmd} pass <kullanıcı> <yeni_şifre>`")
                        return
                    if len(new_pw) < 4:
                        await self._send_info_webhook("Web Şifre", "Şifre en az 4 karakter olmalı.")
                        return
                    try:
                        await message.delete()
                    except Exception:
                        pass
                    try:
                        from datetime import datetime as _dt
                        from werkzeug.security import generate_password_hash
                        u_path = os.path.join("config", "web_users.json")
                        users = {}
                        if os.path.isfile(u_path):
                            with open(u_path, "r", encoding="utf-8") as f:
                                users = json.load(f)
                        users[new_user] = {
                            "password_hash": generate_password_hash(new_pw),
                            "updated_at": _dt.now().isoformat(timespec="seconds"),
                        }
                        with open(u_path, "w", encoding="utf-8") as f:
                            json.dump(users, f, indent=4, ensure_ascii=False)
                            f.write("\n")
                        gs_path = os.path.join("config", "global_settings.json")
                        if os.path.isfile(gs_path):
                            with open(gs_path, "r", encoding="utf-8") as f:
                                gs = json.load(f)
                            if gs.get("website", {}).get("password"):
                                gs.setdefault("website", {})["password"] = ""
                                with open(gs_path, "w", encoding="utf-8") as f:
                                    json.dump(gs, f, indent=4, ensure_ascii=False)
                                    f.write("\n")
                        msg = f"`{new_user}` hesabının web panel şifresi güncellendi."
                        await self.bot.log(f"[web] {msg}", "#52b179")
                        await self._send_info_webhook("🔐 Web Şifre Güncellendi", msg)
                    except Exception as e:
                        await self.bot.log(f"[web] Şifre güncellenemedi: {e}", "#c25560")
                    return
                import subprocess
                cf_running = subprocess.run(["pgrep", "-f", "cloudflared tunnel"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
                cf_url = None
                log_path = os.path.join(".", "cloudflared.log") if cf_running else ""
                if os.path.isfile(log_path):
                    try:
                        with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
                            matches = re.findall(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", f.read())
                        if matches:
                            cf_url = matches[-1]
                    except Exception:
                        pass
                port = 1200
                try:
                    with open(os.path.join("config", "global_settings.json"), "r", encoding="utf-8") as f:
                        port = json.load(f).get("website", {}).get("port", 1200)
                except Exception:
                    pass
                if cf_url:
                    msg = f"**Panel (Cloudflare):** {cf_url}\n**Local:** `http://127.0.0.1:{port}`"
                else:
                    try:
                        import json as _rj
                        _rid_u = _rj.load(open("utils/data/relay.json")).get("username", "")
                    except Exception:
                        _rid_u = "—"
                    from utils.constants import DEFAULT_PANEL_URL, DEFAULT_WORKERS_URL
                    msg = f"🌐 **Uzak Panel:** {DEFAULT_PANEL_URL}\n🔗 **Yedek:** {DEFAULT_WORKERS_URL}\n👤 **Kullanıcı:** `{_rid_u}`\n**Local:** `http://127.0.0.1:{port}`"
                await self.bot.log(f"[web] {cf_url or f'http://127.0.0.1:{port}'}", "#a855f7")
                await self._send_info_webhook("🌐 ridOWO Web Panel", msg)

            elif content.startswith(looptime_cmd):
                arg = content.removeprefix(looptime_cmd).strip()
                seconds = self.parse_seconds(arg)
                if seconds is None or seconds <= 0:
                    await self.bot.log(
                        f"[looptime] Geçersiz süre: '{arg}'. Örnek: {looptime_cmd} 10m (s, m, h veya saniye).",
                        "#c25560",
                    )
                    return

                self.loop_interval = seconds
                if self.loop_channels:
                    msg = f"Geçiş süresi `{seconds}s` olarak güncellendi, döngü yeniden başlatıldı."
                    await self.bot.log(f"[looptime] {msg}", "#87875f")
                    self._restart_loop_task()
                    await self._send_info_webhook("Döngü Süresi Güncellendi", msg)
                else:
                    msg = f"Geçiş süresi `{seconds}s` olarak ayarlandı. Başlatmak için: `{loopchannels_cmd} <kanal_id1> <kanal_id2>`"
                    await self.bot.log(f"[looptime] {msg}", "#87875f")
                    await self._send_info_webhook("Döngü Süresi Ayarlandı", msg)


async def setup(bot):
    await bot.add_cog(Chat(bot))
