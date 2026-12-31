<div align="center">

# 🦉 ridOWO `v1.1.0`

**Multi-language Discord OwO automation with a web dashboard you can use from any device.**

[![Release](https://img.shields.io/github/v/release/RID1-YILMAZ/ridOWO)](https://github.com/RID1-YILMAZ/ridOWO/releases)
[![License](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)
![Platforms](https://img.shields.io/badge/platform-Termux%20%7C%20Linux%20%7C%20macOS%20%7C%20Windows-success)

**English** · [Türkçe](README.tr.md)

[Install](#-one-command-install) · [First run](#-first-run) · [Features](#-features) · [Commands](#-commands) · [Troubleshooting](#-troubleshooting)

</div>

> [!WARNING]
> Automating a user account violates Discord's Terms of Service and OwO's rules. Your account may be banned. Use at your own risk.

## 📖 What is it?

ridOWO runs **on your own device** and sends OwO commands for you. You control it from a browser. No rented server, port forwarding or `cloudflared` is needed.

| Panel | Address | When to use |
| :--- | :--- | :--- |
| Local | `http://127.0.0.1:1200` | On the device running the bot |
| Remote | https://ridowo.tasarliyo.com.tr | From any other device |

## 🚀 One-command install

<details open>
<summary><b>📱 Android (Termux), recommended</b></summary>

First install **Termux** and **Termux:API** from **F-Droid** (not Google Play), enable notifications and set battery usage to **Unrestricted**.

```bash
termux-setup-storage && pkg update -y && pkg install -y git python && git clone https://github.com/RID1-YILMAZ/ridOWO.git && cd ridOWO && bash install.sh && python3 setup.py && bash start.sh
```
</details>

<details>
<summary><b>🐧 Linux</b></summary>

Requires `git` and `python3`.

```bash
git clone https://github.com/RID1-YILMAZ/ridOWO.git && cd ridOWO && bash install.sh && python3 setup.py && bash start.sh
```
</details>

<details>
<summary><b>🍎 macOS</b></summary>

Requires `git` and `python3`.

```bash
git clone https://github.com/RID1-YILMAZ/ridOWO.git && cd ridOWO && bash install.sh && python3 setup.py && bash start.sh
```
</details>

<details>
<summary><b>🪟 Windows (PowerShell)</b></summary>

Requires [Git](https://git-scm.com) and [Python](https://python.org) (tick **Add to PATH**).

```powershell
git clone https://github.com/RID1-YILMAZ/ridOWO.git; cd ridOWO; .\install.bat; python setup.py; python rid.py
```

For the remote panel, open a second terminal in the same folder:

```powershell
python utils/relay_client.py your_username
```
</details>

### Starting again later

| System | Command |
| :--- | :--- |
| Termux / Linux / macOS | `cd ridOWO && bash start.sh` |
| Windows | `cd ridOWO; python rid.py` |

## 🧭 First run

**1. Answer the setup wizard** (`setup.py`):

- Language (`EN` / `TR`)
- Modules to enable
- Discord token(s) and default channel ID
- Panel port, username and password
- Optional webhook URL and ping ID

**2. Choose a unique relay username** (for remote access):

```bash
python3 utils/relay_client.py your_unique_name
```

**3. Open the panel**, enter the relay username (remote only), then sign in with your panel username and password. The default username is `by_egoist`.

> [!IMPORTANT]
> Never share your Discord token, `tokens.txt` or `utils/data/relay.json`.

## ✨ Features

### Automation
Hunt, Battle, Pray/Curse, Gambling, HuntBot, Gems, AutoDaily, quest help, giveaways and boss rules. Each can be configured separately.

### Dashboard

| Feature | What you get |
| :--- | :--- |
| 🎨 Themes | 9 presets and a 5-color custom builder, Dark/Light |
| 📜 Live logs | Collapsible sidebar on screens ≥ 900px |
| 🏷️ Names | IDs shown as `#channel` / `@user`, tap to copy |
| 📌 Channels | Saved (with labels) and recent channels |
| 🙏 Counter | Editable pray/curse count, retries after cooldown |
| 📊 Daily summary | Command counts, net profit, last captcha, 24h chart |
| 😴 Auto-sleep | Optional, off by default |
| 🚨 Captcha alert | Full-screen banner linking to https://owobot.com/captcha |
| 📲 PWA | Add to your home screen |

<details>
<summary><b>🔧 Advanced settings</b></summary>

Under **Detailed Settings** in the panel: HuntBot traits and weights, gem tiers, animal rarities, shop rings, coinflip sides, boss rules, giveaway channels, quest help, anti-ban timings and reactionBot. Settings support **JSON export/import**.
</details>

<details>
<summary><b>🔐 Security</b></summary>

- Passwords are stored hashed (`config/web_users.json`)
- Each device has its own `device_key`; a wrong key gets `403`
- 5 failed logins lock the IP for 60 seconds
- Login history and **Log Out All Sessions**
</details>

<details>
<summary><b>⚙️ How remote access works</b></summary>

`Browser → Cloudflare Workers + Durable Objects → your device`

Your device connects outward over WebSocket, so no port needs to be opened. The local panel keeps working without the relay.
</details>

<details>
<summary><b>🩹 Fixes over upstream</b></summary>

- Webhook messages no longer trigger notification loops
- The misspell rate now follows `frequencyPercentage`
</details>


## 🧩 Tampermonkey (Browser Bridge — Optional)

Connect an already logged-in `discord.com` browser tab directly to your `ridOWO` web panel without editing `tokens.txt`.

### 1. Pick a supported browser
- **Android (recommended):** **Lemur Browser** or **Firefox** *(standard Chrome does not support extensions)*
- **Desktop (PC):** Chrome, Edge, or Firefox

### 2. Install the Tampermonkey extension
- **Lemur Browser (Android):** Menu → **Extensions** → install **Tampermonkey** from the Chrome Web Store.
- **Firefox (Android):** Menu → **Extensions** → add **Tampermonkey**.
- **Chrome / Edge (PC):** Install **Tampermonkey** from the extension store. *(On Chrome/Edge, open `Extensions → Tampermonkey → Details` and enable **Allow User Scripts**.)*

### 3. Install the script
- **Without a token ([Login Page](https://ridowo-relay.yilmazridvan010.workers.dev/login) or [Local](http://127.0.0.1:1200/login)):** Tap **🧩 Install Tampermonkey Script** right on the login page and confirm **Install**.
- **From the panel (pre-filled):** Open **Account** ([https://ridowo-relay.yilmazridvan010.workers.dev/account](https://ridowo-relay.yilmazridvan010.workers.dev/account)) and tap **⬇️ Install Script** ([https://ridowo-relay.yilmazridvan010.workers.dev/bridge/install.user.js](https://ridowo-relay.yilmazridvan010.workers.dev/bridge/install.user.js)); your panel URL, **Bridge Key**, and language are pre-filled—just confirm **Install**.

### 4. Connect & use
1. Open `https://discord.com/app` in the same browser.
2. If needed, open **ridOWO Bridge → ⚙️ Setup** at the bottom-right to enter your panel URL and **Bridge Key**.
3. Use the **TR / EN** toggle on the widget to switch UI, status, and error messages between Turkish and English.
4. Any browser with a configured Bridge Key gets a **🟢 Enter Panel via Tampermonkey** button on [https://ridowo-relay.yilmazridvan010.workers.dev/login](https://ridowo-relay.yilmazridvan010.workers.dev/login); other devices keep using the standard username/password form.
5. On mobile, toggle **🔇 Wake → 🔊 Active** *(silent audio keep-alive)* and set browser battery usage to **Unrestricted**.

| Issue | Fix |
| :--- | :--- |
| `Bridge Key missing` | Copy the key from **Account** and paste it in **⚙️ Setup** |
| `Disconnected` | Make sure the panel is running (`bash start.sh`) and remove any trailing `/` from the URL |
| Widget not visible | Check that **ridOWO Browser Bridge** is enabled in Tampermonkey and refresh the tab |
| Stops in background (mobile) | Enable **🔊 Active** (Wake) and set browser battery usage to **Unrestricted** |

## 💬 Commands

| Command | Description |
| :--- | :--- |
| `.help` | List commands |
| `.web` | Panel URLs and relay username |
| `.status` / `.ozet` | Status summary |
| `.stop` / `.start` | Pause / resume automation |
| `.stop pray` / `.start pray` | Pause / resume pray and curse |
| `.pray channel <id>` | Set pray/curse channel |
| `.pray user <id>` | Set pray/curse target |
| `.praycount` | Toggle pray/curse counting |
| `.loner` | Alert when someone speaks in your channel |
| `.eventsearch` | Track event emojis |
| `.nicksearch` | Alert when your nicknames are mentioned |
| `.streaknotify` | Toggle streak-loss alerts |
| `.lang [en\|tr\|list]` | Switch or list languages |
| `.cfg` | View or change settings |

## 🛠 Troubleshooting

| Problem | Solution |
| :--- | :--- |
| Bot stops in the background (Android) | Set Termux battery usage to **Unrestricted** |
| No notifications | Install Termux:API and allow notifications |
| `403 Invalid device key` | That relay username belongs to another device; pick a different one |
| Remote panel unreachable | Use the local panel, or the backup URL shown by `.web` |
| Captcha appeared | Solve it at https://owobot.com/captcha |

## 🌍 Adding a language

1. Copy `utils/locales/en.json` to `utils/locales/<code>.json` and translate the values.
2. Copy `config/webhookContent.en.json` to `config/webhookContent.<code>.json` and translate.

No code changes are needed. See `utils/locales/README.md`.

## 🔒 Private files

Ignored by Git: `tokens.txt`, `.env`, `config/web_users.json`, `config/global_settings.json`, `config/settings.json`, `config/captcha.toml`, `utils/data/*.json`, `*.key`, `*.sqlite*`, `*.log`, `error.svg`

## 📄 License & credits

[GPL-3.0](LICENSE). Built on [owo-dusk](https://github.com/owo-dusk/owo-dusk) by echoquill.
