<div align="center">

# 🦉 ridOWO `v1.1.0`

**Her cihazdan yönetebileceğin web panelli, çok dilli Discord OwO otomasyonu.**

[![Sürüm](https://img.shields.io/github/v/release/RID1-YILMAZ/ridOWO)](https://github.com/RID1-YILMAZ/ridOWO/releases)
[![Lisans](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)
![Platformlar](https://img.shields.io/badge/platform-Termux%20%7C%20Linux%20%7C%20macOS%20%7C%20Windows-success)

[English](README.md) · **Türkçe**

[Kurulum](#-tek-komutla-kurulum) · [İlk çalıştırma](#-ilk-çalıştırma) · [Özellikler](#-özellikler) · [Komutlar](#-komutlar) · [Sorun giderme](#-sorun-giderme)

</div>

> [!WARNING]
> Kullanıcı hesabını otomatikleştirmek Discord Hizmet Şartları'na ve OwO kurallarına aykırıdır. Hesabın banlanabilir. Sorumluluk sana aittir.

## 📖 Nedir?

ridOWO **kendi cihazında** çalışır ve OwO komutlarını senin yerine gönderir. Tarayıcıdan yönetirsin. Sunucu kiralama veya port açma gerekmez; ücretsiz **Cloudflare Workers Relay** veya isteğe bağlı ücretsiz **Cloudflared Quick Tunnel** ile her yerden erişebilirsin.

| Panel | Adres | Ne zaman? |
| :--- | :--- | :--- |
| Yerel | `http://127.0.0.1:1200` | Botun çalıştığı cihazda |
| Uzak | https://ridowo.tasarliyo.com.tr | Başka bir cihazdan |

## 🚀 Tek komutla kurulum

<details open>
<summary><b>📱 Android (Termux), önerilen</b></summary>

Önce **Termux** ve **Termux:API**'yi **F-Droid**'den kur (Play Store değil), bildirimleri aç ve pil kullanımını **Kısıtsız** yap.

```bash
termux-setup-storage && pkg update -y && pkg install -y git python && git clone https://github.com/RID1-YILMAZ/ridOWO.git && cd ridOWO && bash install.sh && python3 setup.py && bash start.sh
```
</details>

<details>
<summary><b>🐧 Linux</b></summary>

`git` ve `python3` gerekir.

```bash
git clone https://github.com/RID1-YILMAZ/ridOWO.git && cd ridOWO && bash install.sh && python3 setup.py && bash start.sh
```
</details>

<details>
<summary><b>🍎 macOS</b></summary>

`git` ve `python3` gerekir.

```bash
git clone https://github.com/RID1-YILMAZ/ridOWO.git && cd ridOWO && bash install.sh && python3 setup.py && bash start.sh
```
</details>

<details>
<summary><b>🪟 Windows (PowerShell)</b></summary>

[Git](https://git-scm.com) ve [Python](https://python.org) gerekir (**Add to PATH** işaretli olsun).

```powershell
git clone https://github.com/RID1-YILMAZ/ridOWO.git; cd ridOWO; .\install.bat; python setup.py; python rid.py
```

Uzak panel için aynı klasörde ikinci bir terminal aç:

```powershell
python utils/relay_client.py kullanici_adin
```
</details>

### Sonraki açılışlar

| Sistem | Komut |
| :--- | :--- |
| Termux / Linux / macOS | `cd ridOWO && bash start.sh` |
| Windows | `cd ridOWO; python rid.py` |

## 🧭 İlk çalıştırma

**1. Kurulum sihirbazını yanıtla** (`setup.py`):

- Dil (`EN` / `TR`)
- Açılacak modüller
- Discord token(ları) ve varsayılan kanal ID'si
- Panel portu, kullanıcı adı ve şifresi
- İsteğe bağlı webhook adresi ve etiket ID'si

**2. Benzersiz bir relay kullanıcı adı seç** (uzaktan erişim için):

```bash
python3 utils/relay_client.py benzersiz_adin
```

**3. Paneli aç**, relay adını yaz (yalnızca uzak panelde), sonra panel kullanıcı adı ve şifrenle giriş yap. Varsayılan kullanıcı adı `by_egoist`.

> [!IMPORTANT]
> Discord token'ını, `tokens.txt` ve `utils/data/relay.json` dosyalarını kimseyle paylaşma.

## ✨ Özellikler

### Otomasyon
Hunt, Battle, eşzamanlı **Pray + Curse**, Kumar, HuntBot, Gem, AutoDaily, görev yardımı, çekiliş ve boss kuralları. Her biri ayrı ayarlanır.

### Web paneli

| Özellik | Ne sağlar? |
| :--- | :--- |
| 🎨 Temalar | 9 hazır tema ve 5 renkli özel tema, Dark/Light |
| 📜 Canlı loglar | ≥ 900px ekranlarda açılır kenar çubuğu + webhook akışı |
| 🏷️ İsimler | ID yerine `#kanal` / `@kullanıcı`, dokununca kopyalar |
| 📌 Kanallar | Etiketli kayıtlı kanallar, son kullanılanlar ve `LoopChannels` |
| 🙏 Sayaç | Onaylı pray/curse sayacı, kalıcı geçmiş ve elle düzeltme |
| 📊 Günlük özet | Komut sayıları, net kâr, bakiye, son captcha, 24 saatlik grafik |
| 👥 Çoklu hesap | Hesaplar arası geçiş ve tüm hesapları tek tıkla başlat/duraklat |
| 😴 Otomatik uyku | İsteğe bağlı zamanlayıcı, varsayılan kapalı |
| 🚨 Captcha uyarısı | https://owobot.com/captcha linkli tam ekran bant |
| 📲 PWA | Ana ekrana eklenebilir |

<details>
<summary><b>🔧 Gelişmiş ayarlar</b></summary>

Paneldeki **Detaylı Ayarlar** altında: HuntBot trait ve ağırlıkları, gem seviyeleri, hayvan nadirlikleri, mağaza yüzükleri, coinflip tarafı, boss kuralları, çekiliş kanalları, görev yardımı, anti-ban süreleri ve reactionBot. Ayarlar **JSON olarak dışa/içe aktarılır**.
</details>

<details>
<summary><b>🔐 Güvenlik & Güncelleme</b></summary>

- Şifreler hashli saklanır (`config/web_users.json`), düz metin şifre tutulmaz
- State değiştiren tüm `POST` isteklerinde `X-CSRF-Token` koruması
- 5 hatalı giriş IP'yi 60 saniye kilitler; giriş geçmişi ve **Tüm Oturumları Kapat**
- `updater.py` güncelleme öncesi tüm `utils/data/*.json`, `captcha.toml` ve `web_secret.key` dosyalarını yedekleyip geri yükler
- Veritabanı sürüm değişiminde `db.sqlite` silinmez, yedeklenip migrate edilir
</details>

<details>
<summary><b>⚙️ Uzaktan erişim nasıl çalışır?</b></summary>

- **Cloudflare Workers Relay (varsayılan):** `Tarayıcı → Cloudflare Workers + Durable Objects → cihazın` (port açma gerekmez)
- **Cloudflared Quick Tunnel (ücretsiz, isteğe bağlı):** `config/global_settings.json` içinde `website.enableTunnel: true` ise `start.sh` otomatik başlatır; `.web` komutuyla anlık URL'yi görebilirsin.
</details>

<details>
<summary><b>🩹 Orijinal projeye göre düzeltmeler</b></summary>

- Webhook mesajları artık bildirim döngüsüne yol açmaz; 429 rate-limit otomatik beklenir
- Yazım hatası oranı artık `frequencyPercentage` değerine uyar
- Pray ve Curse artık birbirini kapatmadan eşzamanlı çalışabilir
</details>


## 🧩 Tampermonkey (Tarayıcı Köprüsü — Opsiyonel)

`tokens.txt` ile uğraşmadan açık `discord.com` sekmeni doğrudan `ridOWO` web paneline bağlayabilirsin.

### 1. Doğru tarayıcıyı seç
- **Android (önerilen):** **Lemur Browser** veya **Firefox** *(standart Chrome eklenti desteklemez)*
- **Bilgisayar (PC):** Chrome, Edge veya Firefox

### 2. Tampermonkey eklentisini kur
- **Lemur Browser (Android):** Menü → **Eklentiler / Extensions** → Chrome Web Store'dan **Tampermonkey** yükle.
- **Firefox (Android):** Menü → **Eklentiler** → **Tampermonkey** seçip ekle.
- **Chrome / Edge (PC):** Web mağazasından **Tampermonkey** yükle. *(Chrome/Edge'de `Eklentiler → Tampermonkey → Ayrıntılar` içinden **Kullanıcı komut dosyalarına izin ver / Allow User Scripts** ayarını aç.)*

### 3. Scripti kur
- **Token olmadan ([Giriş Sayfası](https://ridowo-relay.yilmazridvan010.workers.dev/login) veya [Yerel](http://127.0.0.1:1200/login)):** Giriş ekranındaki **🧩 Tampermonkey Scriptini Kur** butonuna basıp **Yükle** de.
- **Panelden (otomatik doldurulmuş):** **Hesap** ([https://ridowo-relay.yilmazridvan010.workers.dev/account](https://ridowo-relay.yilmazridvan010.workers.dev/account)) sayfasındaki **⬇️ Script İndir / Kur** ([https://ridowo-relay.yilmazridvan010.workers.dev/bridge/install.user.js](https://ridowo-relay.yilmazridvan010.workers.dev/bridge/install.user.js)) butonuna bas; panel URL'si, **Bridge Key** ve aktif dil scriptin içine hazır gelir, sadece **Yükle** demen yeterli.

### 4. Bağlan & kullan
1. Aynı tarayıcıda `https://discord.com/app` adresini aç.
2. Gerekirse sağ alttaki **ridOWO Bridge → ⚙️ Ayar** ile panel URL'si ve **Bridge Key**'i gir.
3. Sağ üstteki **TR / EN** butonuyla widget dilini *(tüm durum ve hata mesajları dahil)* değiştirebilirsin.
4. Bridge Key tanımlı tarayıcıda [https://ridowo-relay.yilmazridvan010.workers.dev/login](https://ridowo-relay.yilmazridvan010.workers.dev/login) ekranında **🟢 Tampermonkey ile Panele Gir** butonu çıkar; diğer cihazlar klasik kullanıcı adı/şifre girişini kullanmaya devam eder.
5. Mobilde arka planda uyumayı azaltmak için **🔇 Wake → 🔊 Aktif** *(duyulmaz sesli wakelock)* aç ve tarayıcı pil ayarını **Kısıtsız** yap.

| Sorun | Çözüm |
| :--- | :--- |
| `Bridge Key girilmedi` | Panel → **Hesap** sayfasından key'i kopyalayıp **⚙️ Ayar**'a yapıştır |
| `Bağlantı yok` | Panelin açık olduğundan (`bash start.sh`) ve URL sonunda `/` olmadığından emin ol |
| Sağ altta kutu görünmüyor | Tampermonkey simgesinden **ridOWO Browser Bridge**'in açık olduğunu kontrol edip sayfayı yenile |
| Mobilde arka planda duruyor | **🔊 Aktif** (Wake) butonunu aç ve tarayıcı pil ayarını **Kısıtsız** yap |

## 💬 Komutlar

| Komut | Açıklama |
| :--- | :--- |
| `.help` | Komut listesi |
| `.web` | Panel linkleri ve relay adı |
| `.status` / `.ozet` | Durum özeti |
| `.stop` / `.start` | Otomasyonu durdur / başlat |
| `.stop pray` / `.start pray` | Pray ve curse'ü durdur / başlat |
| `.pray channel <id>` | Pray/curse kanalını ayarla |
| `.pray user <id>` | Pray/curse hedefini ayarla |
| `.praycount` | Pray/curse sayacını aç/kapat |
| `.loner` | Kanalında biri yazınca uyar |
| `.eventsearch` | Etkinlik emojilerini takip et |
| `.nicksearch` | Takma adın geçince uyar |
| `.streaknotify` | Streak kaybı bildirimini aç/kapat |
| `.lang [en\|tr\|list]` | Dil değiştir / listele |
| `.cfg` | Ayarları gör / değiştir |

## 🛠 Sorun giderme

| Sorun | Çözüm |
| :--- | :--- |
| Bot arka planda kapanıyor (Android) | Termux pil kullanımını **Kısıtsız** yap |
| Bildirim gelmiyor | Termux:API kur ve bildirim izni ver |
| `403 Invalid device key` | O relay adı başka cihaza ait; farklı bir ad seç |
| Uzak panel açılmıyor | Yerel paneli veya `.web` çıktısındaki yedek linki kullan |
| Captcha çıktı | https://owobot.com/captcha adresinden çöz |

## 🌍 Yeni dil ekleme

1. `utils/locales/en.json` dosyasını `utils/locales/<kod>.json` olarak kopyalayıp çevir.
2. `config/webhookContent.en.json` dosyasını `config/webhookContent.<kod>.json` olarak kopyalayıp çevir.

Kod değişikliği gerekmez. Bkz. `utils/locales/README.md`.

## 🔒 Gizli dosyalar

Git'e gönderilmez: `tokens.txt`, `.env`, `config/web_users.json`, `config/global_settings.json`, `config/settings.json`, `config/captcha.toml`, `utils/data/*.json`, `*.key`, `*.sqlite*`, `*.log`, `error.svg`

## 📄 Lisans

[GPL-3.0](LICENSE). echoquill'in [owo-dusk](https://github.com/owo-dusk/owo-dusk) projesi temel alınmıştır.
