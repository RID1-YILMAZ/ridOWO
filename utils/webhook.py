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
import threading
from queue import Queue

import aiohttp


def _record_to_web(data):
    try:
        from website import website as _web
        if hasattr(_web, "website_append_webhook"):
            _web.website_append_webhook(data)
    except Exception:
        pass


class webhookSender:
    def __init__(self, webhook_url):
        self.webhook_url = webhook_url
        self.queue = Queue()
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.start_loop, daemon=True)
        self.thread.start()

    def start_loop(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self.worker())

    def send(self, data):
        # Put data to the queue, passed from webhookHandler() function.
        _record_to_web(data)
        self.queue.put(data)

    async def custom_send(self, data, webhook):
        # Task: create queue for this as well in case
        # Task 2: Reuse session
        _record_to_web(data)
        async with aiohttp.ClientSession() as session:
            async with session.post(
                webhook,
                json=data,
                headers={"Content-Type": "application/json"},
            ) as resp:
                _ = await resp.text()
                # Task 3: handle webhook rate limits

    async def worker(self):
        async with aiohttp.ClientSession() as session:
            while True:
                data = await self.loop.run_in_executor(None, self.queue.get)
                try:
                    if not self.webhook_url:
                        continue
                    for _attempt in range(2):
                        async with session.post(
                            self.webhook_url,
                            json=data,
                            headers={"Content-Type": "application/json"},
                        ) as resp:
                            if resp.status == 429:
                                wait_s = 1.5
                                try:
                                    body = await resp.json()
                                    wait_s = float(body.get("retry_after", wait_s))
                                except Exception:
                                    ra = resp.headers.get("Retry-After")
                                    if ra:
                                        try:
                                            wait_s = float(ra)
                                        except Exception:
                                            pass
                                await asyncio.sleep(min(max(wait_s, 0.5), 10.0))
                                continue
                            break
                except Exception:
                    pass
                finally:
                    self.queue.task_done()
                    await asyncio.sleep(0.1)
