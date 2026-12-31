# ridOWO v1.0.0

Termux (Android) ve masaüstü uyumlu, çok dilli (EN / TR), gelişmiş web panelli Discord OwO otomasyon aracı.

## Öne Çıkan Özellikler
- **Çok Kullanıcılı Uzaktan Web Paneli (Sunucusuz / Ücretsiz)**: Ekstra `cloudflared` kurulumu gerekmez. `utils/relay_client.py` ile herkes `https://ridowo.tasarliyo.com.tr` üzerinden kendi kullanıcı adıyla yalnızca kendi botuna bağlanır.
- **Cihaz Anahtarı + Giriş Güvenliği**: Her bot benzersiz `device_key` ile eşleşir; Flask panelinde şifre hashleme, 5 hatalı denemede 60 sn IP kilidi, giriş geçmişi ve "Tüm Oturumları Kapat" koruması vardır.
- **9 Hazır Tema + Özel Tema Oluşturucu (Dark / Light)**: `crimson`, `purple`, `midnight`, `emerald`, `amber`, `carbon`, `discord`, `amoled`, `sakura` ve 5 renk seçicili `custom` tema — her temanın Dark ve Light modu Hesap sekmesinde.
- **Geniş Ekran Canlı Yan Loglar**: Tüm sekmelerde açılıp kapatılabilen canlı log paneli + dengeli ortalanmış arayüz.
- **Kanal İsimleri & Kısayollar**: Kanal ve kullanıcı ID'leri otomatik `#isim` / `@kullanıcı` olarak görünür; **Kayıtlı Kanallar** ve **Son Kullanılan Kanallar** ile tek tıkla geçiş yapılır.
- **Düzenlenebilir Pray / Curse Sayacı**: Botsuz attığın pray/curse sayılarını panelden istediğin değere çekebilirsin; sonraki atış oradan devam eder.
- **Günlük Özet & Grafik + Otomatik Uyku**: Günlük `hunt`/`battle`/`pray`/`curse`/`gamble` sayaçları, saatlik mini grafik, net kazanç ve isteğe bağlı otomatik uyku zamanlayıcısı (varsayılan kapalı).
- **Dev Captcha Uyarı Bandı**: Captcha geldiğinde tüm sekmelerde büyük uyarı ve doğrudan `https://owobot.com/captcha` bağlantısı çıkar; OwO DM mesajıyla çözülünce otomatik kapanır.
- **Gruplandırılmış Detaylı Ayarlar**: `config.html` içinde her kategori kendi kutusunda, ince ayarlar kapalı `Detaylı Ayarlar` alt kutusunda; JSON Dışa/İçe Aktar destekli.
- **Kolay Genişletilebilir Dil (i18n)**: Varsayılan `en` + tam `tr`. Yeni dil eklemek için `utils/locales/<code>.json` dosyası bırakmak yeterli (`utils/locales/README.md`).
- **Bot Özellikleri**: `.loner`, `.eventsearch`, `.nicksearch`, `.pray`, `.praycount`, `.streaknotify`, `.lang`, webhook kendi kendine etiket döngüsü koruması ve `%` oranlı `misspell` düzeltmesi.

## Termux Hızlı Kurulum
1. F-Droid'den **Termux** ve **Termux:API** kur.
2. Depolama iznini aç: `termux-setup-storage`
3. Android ayarlarından Termux için **Bildirimler** açık ve **Pil Optimizasyonu** kısıtsız olsun.
4. Repoyu klonla ve kur:
   git clone https://github.com/RID1-YILMAZ/ridOWO.git
   cd ridOWO
   bash install.sh
   python3 setup.py
5. Çalıştır:
   bash start.sh
6. Herhangi bir cihazdan https://ridowo.tasarliyo.com.tr adresine gidip kendi kullanıcı adınla giriş yap (`python3 utils/relay_client.py KULLANICI_ADIN`).

## Lisans & Teşekkür
Bu proje **GPL-3.0** lisansı altında yayınlanmaktadır. Orijinal altyapı için `echoquill/owo-dusk` projesine teşekkürler.
