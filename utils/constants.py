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

from rich.align import Align
from rich.panel import Panel

version = "1.0.0"
database_version = "2.6.8"
owo_dusk_api = ""

owo_art = r"""
      _     _  ___  __      _____
 _ __(_) __| |/ _ \ \ \    / / _ \
| '__| |/ _` | | | | \ \/\/ / | | |
| |  | | (_| | |_| |  \_/\_/| |_| |
|_|  |_|\__,_|\___/          \___/
"""
owo_panel = Panel(Align.center(owo_art), style="bold red", highlight=False)
