&lt;div align=&quot;center&quot;&gt;

# ridOWO `v1.0.0`

**Modern, multi-language, remote-controlled Discord OwO automation with a zero-setup multi-user web dashboard.**

**Modern, çok dilli, sıfır kurulumlu çok kullanıcılı web paneline sahip Discord OwO otomasyon aracı.**

[Version](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2FRID1-YILMAZ%2FridOWO%2Freleases)
[License](https://www.google.com/search?q=LICENSE)
[](#adding-a-new-language-i18n)
[](#quick-install)

[**🇬🇧 English**](#english) &nbsp;·&nbsp; [**🇹🇷 Türkçe**](#türkçe) &nbsp;·&nbsp; [📦 Releases](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2FRID1-YILMAZ%2FridOWO%2Freleases)

&lt;/div&gt;

---

# English

## Quick Overview

**ridOWO** runs quietly on your own device (Android Termux, Linux, Windows, or macOS) and lets you monitor and control your bot from **any phone, tablet, or desktop browser** through a sleek, themed web panel—with **zero server cost**, **zero port forwarding**, and **zero `cloudflared` setup**.

- **Local Panel (always available):** `http://127.0.0.1:1200`
- **Remote Multi-User Panel:** `https://ridowo.tasarliyo.com.tr` *(each user connects only to their own bot using their unique username + auto-generated `device_key`)*
- **Built-in Languages:** English (`en`, default) and Turkish (`tr`), easily extensible by adding a single JSON file.
- **Themes:** 9 ready-made themes + custom 5-color builder, each with **Dark** and **Light** modes.

---

## Quick Install

### Android (Termux) — Recommended

> **Before you start:** Install **Termux** and **Termux:API** from **F-Droid** (not Google Play), then grant **Notifications** and set Battery usage to **Unrestricted** in Android settings for Termux.

```bash
termux-setup-storage && pkg update -y && pkg install -y git python && git clone https://github.com/RID1-YILMAZ/ridOWO.git && cd ridOWO && bash install.sh && python3 setup.py && bash start.sh
```

### Linux / macOS

```bash
git clone https://github.com/RID1-YILMAZ/ridOWO.git && cd ridOWO && bash install.sh && python3 setup.py && bash start.sh
```

### Windows (PowerShell)

```powershell
git clone https://github.com/RID1-YILMAZ/ridOWO.git; cd ridOWO; .\install.bat; python setup.py; python rid.py
```

*(To enable the remote web relay on Windows alongside `rid.py`, open a second terminal and run `python utils/relay_client.py your_username`.)*

### Accessing Your Dashboard

1. Open **`https://ridowo.tasarliyo.com.tr`** from any device *(or `http://127.0.0.1:1200` locally)*.
2. Enter your **relay username** *(default: set via `python3 utils/relay_client.py <username>` or in `utils/data/relay.json`)*.
3. Sign in with your **panel username & password** *(configured during `setup.py`, default username: `by_egoist`)*.

---

## Features at a Glance

| Area | What It Does |
| :--- | :--- |
| **Remote Web Relay** | Multi-user WebSocket relay via Cloudflare Workers + Durable Objects. No `cloudflared`, no open ports, no VPS required. Local access always stays active. |
| **Security & Auth** | Hashed passwords (`config/web_users.json`), per-device `device_key` verification (`403` on mismatch), brute-force lockout (5 fails / 60s per IP), login history, and one-click **Log Out All Sessions**. |
| **9 Themes × Dark/Light** | `crimson` (default), `purple`, `midnight`, `emerald`, `amber`, `carbon`, `discord`, `amoled`, `sakura` + a **custom 5-color builder**, all controlled under **Account**. |
| **Balanced UI & Live Side-Logs** | Centered workspace with no wasted horizontal space and a collapsible live log sidebar across **all tabs** on wide screens (`≥ 900px`). |
| **Smart Channel & User Names** | Resolves numeric Discord IDs to `#channel` and `@user` with tap-to-copy ID chips. Includes **Saved Channels** (with optional labels) and **Recent Channels**. |
| **Editable Pray / Curse Counter** | Adjust any channel's `pray` or `curse` count to match manual casts (e.g., set `255` and the next cast counts `256`). Auto-deletes failed cooldown messages, rolls back the counter, and retries automatically. |
| **Daily Summary & Auto-Sleep** | Daily counts for `hunt`, `battle`, `pray`, `curse`, `gamble`, net profit, last captcha time, and a 24-hour mini bar chart. Optional **Auto-Sleep Scheduler** (disabled by default). |
| **Full-Screen Captcha Banner** | When a captcha triggers, a large red overlay appears on every tab with a direct button and link to `https://owobot.com/captcha`. Clears automatically when OwO's DM confirms completion. |
| **Grouped Config + Details** | Every feature lives in its own collapsible box with plain-language descriptions. Fine-grained settings (HuntBot traits/weights, gem tiers, animal rarities, shop rings, coinflip sides, boss rules, giveaway channels, quest help, anti-ban timings, reactionBot) stay neatly tucked inside closed **Detailed Settings** sub-accordions. Supports **JSON Export / Import**. |
| **PWA Support** | Add the panel to your phone's or tablet's home screen like a native app. |
| **Webhook Self-Loop Fix** | Strictly ignores webhook messages and your own webhook IDs so notifications never trigger mention, nicksearch, or loner loops. |
| **Accurate Misspell Rate** | Fixes the upstream bug where typo simulation ran on 100% of messages regardless of `frequencyPercentage`. Now `%1` genuinely means ~1%. |

---

## Detailed Guides

&lt;details&gt;
&lt;summary&gt;&lt;b&gt;1. Configuration &amp; First Run (&lt;code&gt;setup.py&lt;/code&gt;)&lt;/b&gt;&lt;/summary&gt;

When you run `python3 setup.py`, the interactive wizard walks you through:
- Selecting your language (`EN` / `TR`).
- Copying sanitized `config/*.example.json` templates into active configs if they don't exist yet.
- Enabling/disabling modules (Hunt, Battle, Pray/Curse, Gambling, HuntBot, Gems, AutoDaily, etc.).
- Adding one or more Discord tokens (`tokens.txt`) and default channel IDs.
- Configuring web panel port (`1200`), username, hashed password, and optional webhook URL / ping ID.

All user-specific data stays strictly local and is excluded by `.gitignore`.

&lt;/details&gt;

&lt;details&gt;
&lt;summary&gt;&lt;b&gt;2. Multi-User Relay &amp; Custom Username&lt;/b&gt;&lt;/summary&gt;

To bind your bot to a unique username on `https://ridowo.tasarliyo.com.tr`:

```bash
python3 utils/relay_client.py your_unique_name
```

This creates `utils/data/relay.json` with a randomly generated `device_key` (never share or commit this file). On future runs, simply execute `bash start.sh`—your username and `device_key` persist automatically.

**Backup Relay URL:** If your local ISP DNS is still propagating `ridowo.tasarliyo.com.tr`, you can also use the direct Workers endpoint printed by `.web`.

**Security Note:** Even if another person enters your username in the browser, they only see your Flask login screen. Even if they try running their own bot with your username, the relay rejects them with `403 Invalid device key`.

&lt;/details&gt;

&lt;details&gt;
&lt;summary&gt;&lt;b&gt;3. Bot Chat Commands Reference&lt;/b&gt;&lt;/summary&gt;

| Command | Description |
| :--- | :--- |
| `.web` | Shows remote relay URL, backup URL, relay username, and local URL. |
| `.stop` / `.start` | Pauses or resumes main automation commands. |
| `.stop pray` / `.start pray` | Independently pauses or resumes `pray`/`curse`. |
| `.pray channel <id>` / `.pray user <id>` | Updates the custom pray/curse channel or target user. |
| `.praycount` | Toggles successful pray/curse counting. |
| `.loner` | Alerts when someone speaks in your active channel (supports whitelist & cooldown). |
| `.eventsearch` | Tracks Unicode event emojis with optional end-time expiration. |
| `.nicksearch` | Alerts when specified nicknames appear in messages. |
| `.streaknotify` | Toggles battle streak-loss alerts. |
| `.lang [en\|tr\|list]` | Switches the active language instantly or lists available locales. |
| `.status` / `.ozet` | Displays a live summary of bot states. |
| `.cfg` | Inspects or adjusts settings from chat. |
| `.help` | Lists commands organized by category. |

&lt;/details&gt;

&lt;details&gt;
&lt;summary&gt;&lt;b&gt;4. Termux Android Stability Checklist&lt;/b&gt;&lt;/summary&gt;

- Install **Termux** & **Termux:API** from **F-Droid**.
- Run `termux-setup-storage` once.
- Enable **Notifications** for Termux (for captcha and mention alerts).
- Set **Battery → Unrestricted** for Termux so Android doesn't kill the bot in the background.
- `start.sh` automatically runs `termux-wake-lock` on startup and `termux-wake-unlock` on clean exit.

&lt;/details&gt;

&lt;details&gt;
&lt;summary id=&quot;adding-a-new-language-i18n&quot;&gt;&lt;b&gt;5. Adding a New Language (i18n)&lt;/b&gt;&lt;/summary&gt;

Adding a language requires **zero Python edits**:
1. Copy `utils/locales/en.json` to `utils/locales/<code>.json` (e.g., `de.json`, `es.json`) and translate the values while keeping nested keys intact.
2. Copy `config/webhookContent.en.json` to `config/webhookContent.<code>.json` and translate webhook templates.
3. The new language is auto-discovered by `setup.py`, `.lang`, and the web panel topbar selector.

See `utils/locales/README.md` for full developer conventions.

&lt;/details&gt;

&lt;details&gt;
&lt;summary&gt;&lt;b&gt;6. Files Kept Private (&lt;code&gt;.gitignore&lt;/code&gt;)&lt;/b&gt;&lt;/summary&gt;

The following files are **never** uploaded to GitHub and stay safely on your device:
- `tokens.txt`, `.env`
- `config/web_users.json`, `config/global_settings.json`, `config/settings.json`, `config/captcha.toml`
- `utils/data/*.json`, `utils/data/*.key`, `utils/data/*.sqlite*`
- `cloudflared.log`, `relay.log`, `*.log`, `error.svg`

*(Locale files under `utils/locales/*.json` and `config/*.example.json` are explicitly preserved in Git.)*

&lt;/details&gt;

---

# Türkçe

## Kısa Özet

**ridOWO**, kendi cihazında (Android Termux, Linux, Windows veya macOS) sessizce çalışan ve botunu **herhangi bir telefon, tablet veya bilgisayar tarayıcısından** yönetmeni sağlayan modern bir Discord OwO otomasyon aracıdır — **sunucu maliyeti yok**, **port açma yok**, **`cloudflared` kurulumu yok**.

- **Yerel Panel (her zaman açık):** `http://127.0.0.1:1200`
- **Uzak Çok Kullanıcılı Panel:** `https://ridowo.tasarliyo.com.tr` *(her kullanıcı yalnızca kendi benzersiz kullanıcı adı + otomatik üretilen `device_key` ile kendi botuna bağlanır)*
- **Hazır Diller:** İngilizce (`en`, varsayılan) ve Türkçe (`tr`); tek bir JSON dosyasıyla yeni dil eklenebilir.
- **Temalar:** 9 hazır tema + 5 renk seçicili özel tema oluşturucu; her temanın **Dark** ve **Light** modu vardır.

---

## Hızlı Kurulum

### Android (Termux) — Önerilen

> **Başlamadan önce:** **Termux** ve **Termux:API** uygulamalarını **F-Droid**'den kur (Play Store değil). Ardından Android ayarlarından Termux için **Bildirimleri aç** ve **Pil kullanımını Kısıtsız** yap.

```bash
termux-setup-storage && pkg update -y && pkg install -y git python && git clone https://github.com/RID1-YILMAZ/ridOWO.git && cd ridOWO && bash install.sh && python3 setup.py && bash start.sh
```

### Linux / macOS

```bash
git clone https://github.com/RID1-YILMAZ/ridOWO.git && cd ridOWO && bash install.sh && python3 setup.py && bash start.sh
```

### Windows (PowerShell)

```powershell
git clone https://github.com/RID1-YILMAZ/ridOWO.git; cd ridOWO; .\install.bat; python setup.py; python rid.py
```

*(Windows'ta uzak paneli de açmak için ikinci bir terminalde `python utils/relay_client.py kullanici_adin` çalıştır.)*

### Web Paneline Giriş

1. Herhangi bir cihazdan **`https://ridowo.tasarliyo.com.tr`** *(veya yerel `http://127.0.0.1:1200`)* adresini aç.
2. **Relay kullanıcı adını** yaz *(ilk kez belirlemek için: `python3 utils/relay_client.py <kullanici_adi>`)*.
3. **`setup.py`** sırasında oluşturduğun panel kullanıcı adı ve şifresiyle giriş yap *(varsayılan kullanıcı adı: `by_egoist`)*.

---

## Özellik Özeti

| Alan | Ne Yapar? |
| :--- | :--- |
| **Çok Kullanıcılı Web Relay** | Cloudflare Workers + Durable Objects tabanlı şifreli WebSocket relay. `cloudflared`, VPS veya port açma gerekmez; yerel erişim her zaman açık kalır. |
| **Güvenlik & Kimlik Doğrulama** | Hashli şifreler (`config/web_users.json`), cihaza özel `device_key` koruması (yanlış anahtarda `403`), IP başına brute-force kilidi (5 hatalı denemede 60 sn), giriş geçmişi ve tek tıkla **Tüm Oturumları Kapat**. |
| **9 Tema × Dark/Light** | `crimson` (varsayılan), `purple`, `midnight`, `emerald`, `amber`, `carbon`, `discord`, `amoled`, `sakura` + **5 renkli özel tema oluşturucu** (tümü **Hesap** sekmesinde). |
| **Dengeli Arayüz & Canlı Yan Loglar** | Geniş ekranlarda ölü alan bırakmayan ortalanmış tasarım ve **tüm sekmelerde** açılıp kapatılabilen canlı log kenar çubuğu (`≥ 900px`). |
| **Kanal/Kullanıcı İsimleri & Kısayollar** | ID'ler otomatik `#kanal` ve `@kullanıcı` olarak görünür; dokunarak ID kopyalanır. Etiketli **Kayıtlı Kanallar** ve otomatik **Son Kullanılan Kanallar** kısayolları içerir. |
| **Düzenlenebilir Pray / Curse Sayacı** | Botsuz attığın pray/curse sayılarını istediğin değere çek (ör. `255` yap, sonraki atış `256` devam eder). Başarısız cooldown mesajını siler, sayacı 1 geri alır ve süre dolunca otomatik tekrar dener. |
| **Günlük Özet & Otomatik Uyku** | Günlük `hunt`, `battle`, `pray`, `curse`, `gamble` sayıları, net kâr, son captcha zamanı ve 24 saatlik mini grafik. İsteğe bağlı **Otomatik Uyku Zamanlayıcısı** (varsayılan **kapalı**). |
| **Dev Captcha Uyarı Bandı** | Captcha geldiğinde tüm sekmelerde büyük kırmızı uyarı ve doğrudan `https://owobot.com/captcha` butonu/linki çıkar; OwO DM mesajıyla çözülünce kendiliğinden kapanır. |
| **Gruplandırılmış Detaylı Ayarlar** | Her özellik kendi açılır-kapanır kutusunda, sade açıklamalarla yer alır. İnce ayarlar (HuntBot trait/weight, gem tier'ları, hayvan nadirlikleri, shop yüzükleri, coinflip, boss, giveaway, quest, anti-ban, reactionBot) kapalı **Detaylı Ayarlar** alt kutularında düzenli durur. **JSON Dışa/İçe Aktar** desteklenir. |
| **PWA Desteği** | Paneli telefon/tablet ana ekranına uygulama gibi ekleyebilirsin. |
| **Webhook Döngü Koruması** | Webhook mesajlarını ve kendi webhook ID'lerini yok sayar; etiket/nicksearch/loner bildirimleri asla sonsuz döngüye girmez. |
| **Gerçek Yazım Hatası Oranı** | Orijinal projede `%1` seçili olsa bile her mesajı bozan `misspell` hatası düzeltildi; artık `%1` gerçekten ~%1 ihtimalle çalışır. |

---

## Detaylı Kılavuz

&lt;details&gt;
&lt;summary&gt;&lt;b&gt;1. İlk Kurulum &amp; Yapılandırma (&lt;code&gt;setup.py&lt;/code&gt;)&lt;/b&gt;&lt;/summary&gt;

`python3 setup.py` komutu seni adım adım yönlendirir:
- Dil seçimi (`EN` / `TR`).
- Gerçek ayar dosyaları yoksa `config/*.example.json` şablonlarını otomatik kopyalama.
- Modülleri (Hunt, Battle, Pray/Curse, Kumar, HuntBot, Gem, AutoDaily vb.) açıp kapatma.
- Discord token'larını (`tokens.txt`) ve varsayılan kanal ID'lerini ekleme.
- Web panel portu (`1200`), kullanıcı adı, hashli şifre ve isteğe bağlı webhook ayarları.

Kişisel verilerinin tamamı yerelde kalır ve `.gitignore` ile korunur.

&lt;/details&gt;

&lt;details&gt;
&lt;summary&gt;&lt;b&gt;2. Çok Kullanıcılı Relay &amp; Özel Kullanıcı Adı&lt;/b&gt;&lt;/summary&gt;

Botunu `https://ridowo.tasarliyo.com.tr` üzerinde benzersiz bir kullanıcı adına bağlamak için:

```bash
python3 utils/relay_client.py benzersiz_kullanici_adin
```

Bu komut `utils/data/relay.json` içinde rastgele bir `device_key` üretir (bu dosyayı kimseyle paylaşma, GitHub'a yükleme). Sonraki açılışlarda sadece `bash start.sh` yazman yeterli.

**Güvenlik Notu:** Biri tarayıcıda senin kullanıcı adını yazsa bile yalnızca Flask şifre ekranını görür. Kendi botunu senin kullanıcı adınla bağlamaya çalışsa bile relay **`403 Invalid device key`** hatasıyla reddeder.

&lt;/details&gt;

&lt;details&gt;
&lt;summary&gt;&lt;b&gt;3. Bot Sohbet Komutları&lt;/b&gt;&lt;/summary&gt;

| Komut | Açıklama |
| :--- | :--- |
| `.web` | Uzak relay linki, yedek link, relay kullanıcı adı ve yerel panel adresini verir. |
| `.stop` / `.start` | Ana otomasyon komutlarını duraklatır / devam ettirir. |
| `.stop pray` / `.start pray` | `pray`/`curse` döngüsünü bağımsız olarak duraklatır / başlatır. |
| `.pray channel <id>` / `.pray user <id>` | Özel pray/curse kanalını veya hedef kullanıcıyı günceller. |
| `.praycount` | Başarılı pray/curse sayacını açıp kapatır. |
| `.loner` | Aktif kanalına başkası yazınca uyarır (beyaz liste ve bekleme süresi destekli). |
| `.eventsearch` | Bitiş saatli Unicode etkinlik emojilerini takip eder. |
| `.nicksearch` | Belirlediğin takma adlar geçince bildirim atar. |
| `.streaknotify` | Savaş serisi (streak) kayıp bildirimini açar/kapatır. |
| `.lang [en\|tr\|list]` | Aktif dili anında değiştirir veya yüklü dilleri listeler. |
| `.status` / `.ozet` | Bot durumlarının canlı özetini gösterir. |
| `.cfg` | Ayarları sohbetten görüntüler veya değiştirir. |
| `.help` | Komutları kategorilere göre listeler. |

&lt;/details&gt;

&lt;details&gt;
&lt;summary&gt;&lt;b&gt;4. Termux Android Kararlılık Listesi&lt;/b&gt;&lt;/summary&gt;

- **Termux** ve **Termux:API** uygulamalarını **F-Droid**'den kur.
- Bir kez `termux-setup-storage` çalıştır.
- Captcha ve etiket uyarıları için Termux **Bildirimlerini** aç.
- Arka planda kapanmaması için Termux **Pil Optimizasyonunu Kısıtsız** yap.
- `start.sh` açılışta `termux-wake-lock`, kapanışta `termux-wake-unlock` komutlarını otomatik yönetir.

&lt;/details&gt;

&lt;details&gt;
&lt;summary&gt;&lt;b&gt;5. Yeni Dil Ekleme (i18n)&lt;/b&gt;&lt;/summary&gt;

Python koduna dokunmadan yeni dil ekleyebilirsin:
1. `utils/locales/en.json` dosyasını `utils/locales/<kod>.json` olarak kopyalayıp değerleri çevir.
2. `config/webhookContent.en.json` dosyasını `config/webhookContent.<kod>.json` olarak kopyalayıp çevir.
3. Yeni dil `setup.py`, `.lang` ve web panelinde otomatik görünür.

Ayrıntılı kurallar `utils/locales/README.md` dosyasındadır.

&lt;/details&gt;

&lt;details&gt;
&lt;summary&gt;&lt;b&gt;6. GitHub&#39;da Gizlenen Dosyalar (&lt;code&gt;.gitignore&lt;/code&gt;)&lt;/b&gt;&lt;/summary&gt;

Aşağıdaki dosyalar **asla** GitHub'a gönderilmez, güvenle cihazında kalır:
- `tokens.txt`, `.env`
- `config/web_users.json`, `config/global_settings.json`, `config/settings.json`, `config/captcha.toml`
- `utils/data/*.json`, `utils/data/*.key`, `utils/data/*.sqlite*`
- `cloudflared.log`, `relay.log`, `*.log`, `error.svg`

*(Dil dosyaları `utils/locales/*.json` ve örnek şablonlar `config/*.example.json` repoda korunur.)*

&lt;/details&gt;

---

## License & Credits / Lisans ve Teşekkür

- **License:** Distributed under the **GNU General Public License v3.0 (GPL-3.0)**. See [LICENSE](https://www.google.com/search?q=LICENSE) for details.
- **Upstream Credit:** Built upon and heavily customized from [echoquill/owo-dusk](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2Fowo-dusk%2Fowo-dusk) under GPL-3.0.
