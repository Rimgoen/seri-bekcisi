# 📱 Kurulum

Seri Bekçisi'ni **Android telefonuna** (önerilen) ya da **Windows bilgisayarına** kurabilirsin. İkisini birden açma: aynı arkadaşa günde iki mesaj gider.

- [Android (≈5 dakika)](#android)
- [Windows (≈3 dakika)](#windows)
- [Sorun çıkarsa](#sorun-çıkarsa)

---

## Android

Android 8 ve üstü. Android 16 üzerinde denendi.

### 1. İndir
Telefonundan [**Sürümler**](https://github.com/Rimgoen/seri-bekcisi/releases/latest) sayfasını aç, **`SeriBekcisi.apk`**'ya dokun.

> [!NOTE]
> Uygulama Google Play'de yok: Play, bir uygulamanın başka bir uygulama adına kendi başına mesaj göndermesine izin vermiyor. Bu yüzden dosyayı doğrudan buradan kuruyorsun.

### 2. Kur
1. İndirilen dosyaya dokun.
2. Telefon **"bilinmeyen uygulamaları yükleme"** izni isterse: **Ayarlar**'a dokun, **"Bu kaynaktan izin ver"**i aç, geri dön.
3. **Samsung** kullanıyorsan ve kurulum engellenirse: **Ayarlar → Güvenlik ve gizlilik → Otomatik Engelleyici**'yi kurulum için kapat. Kurduktan sonra yeniden açabilirsin.
4. **Play Koruma** "tanınmayan uygulama" derse: **Ayrıntılar → Yine de yükle**. Uyarı, uygulamanın Play'den gelmemesindendir.

### 3. İlk açılış
1. **"Başlamadan önce"** ekranını oku ve **"Anladım, kabul"**.
2. **Bildirim izni** sorulunca **izin ver**: Bir sorun olursa seni bununla çağırır.

### 4. TikTok'a gir
**"TikTok hesabı"**na dokun ve **e-posta ya da telefon numaran ve şifrenle** gir.

> [!IMPORTANT]
> "Google ile devam et" ve "Apple ile devam et" uygulamanın içinde büyük olasılıkla çalışmaz. TikTok hesabına bir şifre tanımlı değilse önce TikTok uygulamasından şifre oluştur: **Profil → ☰ → Ayarlar ve gizlilik → Hesap → Şifre**.

Şifren uygulamaya kaydedilmez; giriş yalnız bu telefonda kalır. Girince **"← Seri Bekçisi"** ile geri dön.

### 5. Seri arkadaşlarını seç
**"Düzenle"**ye dokun; TikTok sohbetlerin listelenir. Seninle seri yapanları işaretle (en çok 20), **"Kaydet"**.

İstersen bir kişiye dokunup **"Mesajlarını düzenle"** ile ona özel mesajlar yaz (her satıra bir tane, her gün biri rastgele gider). Boş bırakırsan emojilerden biri gider.

### 6. Otomatiği aç
**"Otomatik gönderim"** anahtarına dokun:
- **"Aç, yarından başlasın"**: Bugün arkadaşlarına zaten yazdıysan bunu seç.
- **"Aç, bugün de göndersin"**: Bugün henüz kimseye yazmadıysan.

Telefon **pil kısıtlaması** sorarsa **izin ver** (uygulamanın arka planda kapatılmaması için). Sormazsa: **Ayarlar → Uygulamalar → Seri Bekçisi → Pil → Kısıtlanmamış**.

Bitti 🎉 Uygulama her gün kendi seçtiği bir saatte, telefonun cebindeyken herkese yazar ve sonucu bildirimle söyler.

### Denemek istersen
Bir kişiye dokun → **"Şimdi yalnız ona gönder"**. Yalnız ona bir mesaj gider; bugün ona başka yerden yazdıysan ikinci mesaj olur.

### Güncelleme
Yeni sürüm çıkınca uygulamada turuncu bir **"Yeni sürüm"** kartı belirir ve bir bildirim gelir. **"Güncelle" → "İndir ve kur"**. İlk seferde telefon **"Bu kaynaktan izin ver"** ister; açıp yeniden **"Güncelle"**ye dokun. Listen ve girişin silinmez.

---

## Windows

Windows 10 ya da 11. Bilgisayar açıkken çalışır (uykudaysa uyanınca gönderir).

1. [**Sürümler**](https://github.com/Rimgoen/seri-bekcisi/releases/latest) sayfasından **`SeriBekcisi.exe`**'yi indir ve aç.
2. Windows **"bilinmeyen yayıncı"** derse: **Ek bilgi → Yine de çalıştır** (dosya henüz imzalı değil).
3. Riski onayla, açılan pencerede **TikTok'a kendin gir**.
4. Arkadaşlarını listeden seç, istersen kişiye özel mesaj yaz.
5. **"Otomatik gönder"**i aç.

Veriler `%LOCALAPPDATA%\SeriBekcisi` klasöründe durur; kimseyle paylaşma.

---

## Sorun çıkarsa

| Ne oluyor | Ne yap |
|---|---|
| Kurulum engelleniyor (Samsung) | Otomatik Engelleyici'yi geçici kapat (yukarıda 2.3). |
| "TikTok'a giriş yap" kartı gitmiyor | "TikTok hesabı" → e-posta/telefon + şifreyle gir → "← Seri Bekçisi". |
| "TikTok doğrulama istiyor" | "TikTok hesabı"na dokun, bulmacayı kendin çöz. Robot bir saat içinde devam eder. |
| Otomatik gönderim olmadı | Pil ayarını **Kısıtlanmamış** yap, bildirimleri aç. |
| "Gitmiş olabilir, telefondan bak" | TikTok'tan o sohbete bak; gitmemişse elle yaz. O gün robot bir daha denemez. |
| Başka bir şey | Uygulamada **💬 Geri bildirim** → yaz → gönder. |
