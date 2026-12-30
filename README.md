&lt;div align=&quot;center&quot;&gt;
  &lt;img src=&quot;website/static/imgs/logo.png&quot; width=&quot;140&quot; alt=&quot;OwO-Dusk TR Logo&quot; /&gt;
  &lt;h1&gt;OwO-Dusk TR&lt;/h1&gt;
  &lt;p&gt;&lt;b&gt;Orijinal &lt;code&gt;echoquill/owo-dusk&lt;/code&gt; projesinin Türkçeleştirilmiş, hızlandırılmış ve geliştirilmiş sürümü.&lt;/b&gt;&lt;/p&gt;

  &lt;p&gt;
    &lt;a href=&quot;https://github.com/RID1-YILMAZ/owo-duskTR&quot;&gt;&lt;img src=&quot;https://img.shields.io/badge/GitHub-owo--duskTR-7c3aed?style=for-the-badge&amp;logo=github&quot; alt=&quot;GitHub&quot; /&gt;&lt;/a&gt;
    &lt;img src=&quot;https://img.shields.io/badge/Dil-T%C3%BCrk%C3%A7e-E30A17?style=for-the-badge&quot; alt=&quot;Türkçe&quot; /&gt;
    &lt;img src=&quot;https://img.shields.io/badge/Platform-Termux%20%7C%20Linux%20%7C%20Windows-0ea5e9?style=for-the-badge&quot; alt=&quot;Platform&quot; /&gt;
    &lt;img src=&quot;https://img.shields.io/badge/Python-3.10+-facc15?style=for-the-badge&amp;logo=python&amp;logoColor=black&quot; alt=&quot;Python&quot; /&gt;
  &lt;/p&gt;

  &lt;p&gt;
    &lt;a href=&quot;#-kurulum&quot;&gt;Kurulum&lt;/a&gt; •
    &lt;a href=&quot;#-yenilikler&quot;&gt;Yenilikler&lt;/a&gt; •
    &lt;a href=&quot;#-sohbet-komutları&quot;&gt;Sohbet Komutları&lt;/a&gt; •
    &lt;a href=&quot;#-ekran-görüntüleri&quot;&gt;Ekran Görüntüleri&lt;/a&gt; •
    &lt;a href=&quot;FORK_CHANGES.md&quot;&gt;Değişiklik Notları&lt;/a&gt;
  &lt;/p&gt;
&lt;/div&gt;

> [!IMPORTANT]
> Selfbot kullanımı **Discord Hizmet Şartları'na** ve **OwO Bot kurallarına** aykırıdır. Hesabın yasaklanması durumunda tüm sorumluluk kullanıcıya aittir. Yalnızca özel sunucularda ve dikkatli kullanmanız önerilir.

---

## 🚀 Kurulum

### 📱 Termux / Linux / macOS
```bash
bash <(curl -s https://raw.githubusercontent.com/RID1-YILMAZ/owo-duskTR/main/install.sh)
```
> **Termux kullanıcıları:** F-Droid veya GitHub üzerinden **Termux** ve **Termux:API** kurun, ardından Termux:API'ye **bildirim izni** verin.

### 💻 Windows
```bat
curl -o "%TEMP%\install.bat" https://raw.githubusercontent.com/RID1-YILMAZ/owo-duskTR/main/install.bat && "%TEMP%\install.bat"
```

---

## ✨ Yenilikler

&lt;table&gt;
  &lt;tr&gt;
    &lt;td width=&quot;50%&quot;&gt;
      &lt;h3&gt;⚡ Üçlü Komut Döngüsü (&lt;code&gt;wh → wb → owo&lt;/code&gt;)&lt;/h3&gt;
      &lt;ul&gt;
        &lt;li&gt;Komutları kuyruk beklemesine takılmadan sırayla &lt;b&gt;&lt;code&gt;wh&lt;/code&gt; → (~0.4–0.7s) → &lt;code&gt;wb&lt;/code&gt; → (~0.4–0.7s) → &lt;code&gt;owo&lt;/code&gt;&lt;/b&gt; olarak atar.&lt;/li&gt;
        &lt;li&gt;&lt;b&gt;&lt;code&gt;random_sleep&lt;/code&gt;&lt;/b&gt; özelliği sadece bu 3&#39;lü bittikten sonra devreye girer; &lt;code&gt;wh&lt;/code&gt; ile &lt;code&gt;wb&lt;/code&gt; arasına asla girmez.&lt;/li&gt;
        &lt;li&gt;Captcha veya kanal değişimi başladığında kalan komutları anında durdurur.&lt;/li&gt;
      &lt;/ul&gt;
    &lt;/td&gt;
    &lt;td width=&quot;50%&quot;&gt;
      &lt;h3&gt;🦊 Özel Pet Algılama &amp; Webhook Filtresi&lt;/h3&gt;
      &lt;ul&gt;
        &lt;li&gt;&lt;code&gt;emojis.json&lt;/code&gt; dışındaki &lt;b&gt;&lt;code&gt;S&lt;/code&gt; (Special)&lt;/b&gt; ve &lt;b&gt;&lt;code&gt;CP&lt;/code&gt; (Custom Patreon)&lt;/b&gt; petlerini yakalar ve bildirim atar.&lt;/li&gt;
        &lt;li&gt;&lt;code&gt;gem&lt;/code&gt;, &lt;code&gt;legendary&lt;/code&gt;, &lt;code&gt;fabled&lt;/code&gt;, &lt;code&gt;hidden&lt;/code&gt;, &lt;code&gt;distorted&lt;/code&gt; rank&#39;lerde otomatik ping gönderir.&lt;/li&gt;
        &lt;li&gt;Gereksiz webhook gürültüsünü filtreler; sadece önemli uyarılar gider.&lt;/li&gt;
      &lt;/ul&gt;
    &lt;/td&gt;
  &lt;/tr&gt;
  &lt;tr&gt;
    &lt;td width=&quot;50%&quot;&gt;
      &lt;h3&gt;🌐 Geliştirilmiş Web Kontrol Paneli&lt;/h3&gt;
      &lt;ul&gt;
        &lt;li&gt;Sekmeli modern arayüz, canlı durum yenileme (&lt;code&gt;/api/status&lt;/code&gt;) ve hızlı komut butonları (&lt;code&gt;/api/command&lt;/code&gt;).&lt;/li&gt;
        &lt;li&gt;Tarayıcı üzerinden canlı JSON / TOML ayar düzenleyicisi (&lt;code&gt;/api/config/&amp;lt;ad&amp;gt;&lt;/code&gt;).&lt;/li&gt;
      &lt;/ul&gt;
    &lt;/td&gt;
    &lt;td width=&quot;50%&quot;&gt;
      &lt;h3&gt;🇹🇷 Türkçe Arayüz &amp; Kanal Seçimi&lt;/h3&gt;
      &lt;ul&gt;
        &lt;li&gt;Konsol logları, bildirimler ve webhook şablonları tamamen Türkçeleştirildi.&lt;/li&gt;
        &lt;li&gt;&lt;code&gt;tokens.txt&lt;/code&gt; değiştirmeden &lt;code&gt;-c / --channel &amp;lt;ID&amp;gt;&lt;/code&gt;, &lt;code&gt;--no-prompt&lt;/code&gt; veya &lt;code&gt;OWO_CHANNEL_ID&lt;/code&gt; ile başlangıçta kanal seçilebilir.&lt;/li&gt;
      &lt;/ul&gt;
    &lt;/td&gt;
  &lt;/tr&gt;
&lt;/table&gt;

---

## 💬 Sohbet Komutları

| Komut | Açıklama |
| :--- | :--- |
| `.loopchannels <id1> <id2> ...` | Verilen kanallar arasında otomatik döngü başlatır (`stop` / `kapat` ile durdurur). |
| `.looptime <süre>` | Kanal geçiş aralığını ayarlar (`s`, `m`, `h` veya saniye). |
| `.rsearch [zorunlu \|] <terimler>` | Reaction Bot mesajlarında kelime/emoji arar, eşleşmede bildirim + webhook gönderir (`stop` ile temizler). |
| `.wah <miktar>` | HuntBot bütçesini (`cashToSpend`) canlı günceller ve kaydeder (`10k`, `+500`, `-500` destekler). |
| `.switch_channel <id>` | Yerel bildirim ve webhook destekli geliştirilmiş kanal geçişi yapar. |

> Tüm teknik detaylar ve dosya bazlı karşılaştırma için [FORK\_CHANGES.md](https://www.google.com/search?q=FORK_CHANGES.md) dosyasına göz atabilirsiniz.

---

## 📸 Ekran Görüntüleri

&lt;div align=&quot;center&quot;&gt;
  &lt;img src=&quot;website/static/imgs/desktop_cli.png&quot; width=&quot;760&quot; alt=&quot;Konsol Görünümü&quot; /&gt;
  &lt;p&gt;&lt;sub&gt;Konsol Arayüzü&lt;/sub&gt;&lt;/p&gt;
  &lt;br /&gt;
  &lt;img src=&quot;website/static/imgs/website.png&quot; width=&quot;880&quot; alt=&quot;Web Kontrol Paneli&quot; /&gt;
  &lt;p&gt;&lt;sub&gt;Web Kontrol Paneli&lt;/sub&gt;&lt;/p&gt;
&lt;/div&gt;

---

## 🙏 Teşekkürler

- Orijinal proje: [echoquill/owo-dusk](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2Fowo-dusk%2Fowo-dusk)
- İlham alınan projeler: [autocord-org/dmg](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2Fautocord-org%2Fdmg) • [scriptlabs-cc/slashy](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2Fscriptlabs-cc%2Fslashy)

&lt;div align=&quot;center&quot;&gt;
  &lt;sub&gt;Hazırlayan: &lt;b&gt;RID1-YILMAZ&lt;/b&gt; • Yerel veriler (&lt;code&gt;tokens.txt&lt;/code&gt;, SQLite, &lt;code&gt;rsearch.json&lt;/code&gt;) güvenlik için repo dışında tutulmuştur.&lt;/sub&gt;
&lt;/div&gt;
