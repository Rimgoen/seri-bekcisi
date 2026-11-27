<div align="center">

<img src="belgeler/afis.svg" alt="Seri Bekçisi: TikTok serilerin kopmasın" width="100%">

<br>

[![Android](https://img.shields.io/badge/Android-0.8.0-ff7a18?style=for-the-badge&logo=android&logoColor=white)](https://github.com/Rimgoen/seri-bekcisi/releases/latest)
[![Windows](https://img.shields.io/badge/Windows-0.4.1-0a0a10?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/Rimgoen/seri-bekcisi/releases/latest)
[![Ücretsiz](https://img.shields.io/badge/%C3%BCcretsiz-sonsuza%20dek-2ea043?style=for-the-badge)](#)

### Bir kez kur, gerisini unut. 🔥

**Seri Bekçisi**, seçtiğin arkadaşlarına her gün senin hesabından bir mesaj atar.<br>
Telefonun cebindeyken, kilitliyken bile. Serinin senin payına düşen yarısı her gün yazılmış olur.

[**⬇️ İndir**](https://github.com/Rimgoen/seri-bekcisi/releases/latest) · [**📱 Kurulum**](KURULUM.md) · [Nasıl çalışır](#️-bir-günü-nasıl-geçer) · [Sınırlar](#️-kendine-koyduğu-sınırlar) · [Sorular](#-sık-sorulanlar)

</div>

---

> [!IMPORTANT]
> **Bir gün, bir kişi, bir mesaj.** Seri Bekçisi'nin asıl sözü mesaj göndermek değil, **yanlış ya da fazla mesaj göndermemek.** Emin olmadığında göndermez, sana haber verir.

## ✨ Ne yapar

<table>
<tr>
<td width="50%" valign="top">

### 📱 Cebinde çalışır
Android'de telefon kilitliyken, ekran kapalıyken arka planda gönderir. Hiçbir şey açman gerekmez.

</td>
<td width="50%" valign="top">

### 🎲 İnsan gibi
Her gün **rastgele bir saatte** (en geç 21:00) yazar. Mesajı senin yazdığın kısa listeden ya da emojilerden seçer.

</td>
</tr>
<tr>
<td valign="top">

### 🔁 Israrcı ama saygılı
Gitmeyen olursa bir saat sonra **yalnız o kişiyi** yeniden dener; 23:30'da son kez. Gidenlere asla ikinci mesaj atmaz.

</td>
<td valign="top">

### 🪪 Adını değiştirse de bulur
Arkadaşın TikTok adını değiştirse bile değişmeyen kimliğinden bulur, doğrular, gönderir ve listeni kendisi günceller.

</td>
</tr>
<tr>
<td valign="top">

### 🔔 Sessizce bozulmaz
Sorun olunca bildirim gönderir: ne olduğunu ve ne yapman gerektiğini söyler.

</td>
<td valign="top">

### ⬆️ Kendini günceller
Yeni sürüm çıkınca uygulama haber verir; tek dokunuşla indirir, doğrular, kurarsın.

</td>
</tr>
</table>

## 🗓️ Bir günü nasıl geçer

```mermaid
flowchart TD
    A([⏰ Günün rastgele saati]) --> C{Sohbet bulundu ve<br>doğru kişi mi?}
    C -- emin değil --> X[/🔔 Göndermez, haber verir/]
    C -- evet --> E[✍️ Mesajı yazar]
    E --> F{Gittiği<br>görüldü mü?}
    F -- evet --> G[✅ Bugün bir daha yazmaz]
    F -- hayır --> H[🔁 En çok bir kez daha]
```

## 🛡️ Kendine koyduğu sınırlar

Bunlar kodun içinde. Ayarla gevşetilemez:

| | Sınır | Neden |
|:-:|---|---|
| 2️⃣ | Bir kişiye günde en çok **2** deneme | Mesaj gidip doğrulanamazsa o gün bir daha denemez, "telefondan bak" der. Mesaj yağmuru olmaz. |
| 👥 | En çok **20** kişi, toplu mesaj yok | Bu bir seri aracı; duyuru ya da reklam aracı değil. |
| 🪞 | Aynı adla iki sohbet varsa **göndermez** | "Herhalde budur" diye yanlış kişiye yazmaz. |
| 🎯 | Açılan sohbet beklenen kişi değilse **göndermez** | Adı ve kullanıcı adını karşılaştırır. |
| 🧩 | Doğrulama (captcha) çıkarsa **durur** | Geçmeye çalışmaz; seni çağırır, sen çözersin. |
| 🧯 | Üst üste 3 hata olursa **durur** | TikTok sayfası değişmiştir; zorlamak hesabını riske atar. |

## 🚀 Kurulum

Adım adım, ekran ekran: **[KURULUM.md](KURULUM.md)**

| | Android (önerilen) | Windows |
|---|---|---|
| **İndir** | [`SeriBekcisi.apk`](https://github.com/Rimgoen/seri-bekcisi/releases/latest) | [`SeriBekcisi.exe`](https://github.com/Rimgoen/seri-bekcisi/releases/latest) |
| **Çalışır** | Telefon kilitliyken bile | Bilgisayar açıkken |
| **Süre** | ~5 dakika | ~3 dakika |

> [!TIP]
> İkisini birden açma: aynı arkadaşa günde iki mesaj gider. Birini seç.

## ⚠️ Başlamadan önce bil

> [!WARNING]
> **Hesap riski sende.** TikTok'un mesaj göndermek için resmi bir yolu yok; Seri Bekçisi TikTok'un web sitesini senin hesabınla kullanır. Bu büyük olasılıkla TikTok'un kullanım şartlarına aykırıdır ve hesabın kısıtlanabilir. Değerli bir hesapsa bunu göze alıp almayacağına sen karar ver.

- 🤝 **Yalnız seninle seri yapan arkadaşlarını ekle.** Mesaj istemeyen kimseye yazdırma.
- ↔️ **Seri iki taraflıdır.** Robot yalnız senin payını yazar; karşı taraf da yazmalı.
- 🍎 **iPhone sürümü yok.** iPhone'da bir uygulama başka bir uygulamayı ya da arka planda bir tarayıcıyı sürekli çalıştıramıyor. iPhone kullanıyorsan Windows sürümünü kullanabilirsin.
- 🧱 **TikTok sayfası değişirse** robot bozulabilir. Bozulunca haber verir; tahminle çalışmaya kalkmaz.

## 💬 Sık sorulanlar

<details>
<summary><b>"Sohbet listede bulunamadı" diyor</b></summary>

<br>

Çoğu zaman arkadaşın adını değiştirmiştir. Robot bunu çoğunlukla kendisi çözer: arkadaşının değişmeyen kimliğini bilir, profilinden yeni adını bulur, doğru kişi olduğunu kullanıcı adından kontrol eder ve listeni günceller. Kimliği o kişiye ilk başarılı gönderimde kendisi öğrenir.
</details>

<details>
<summary><b>"Gitmiş olabilir, telefondan bak" diyor</b></summary>

<br>

Mesaj gitmiş ama robot sohbette göremediyse bu uyarıyı verir ve o gün o kişiye bir daha yazmaz (ikinci mesaj gitmesin diye). Telefondan bak: gitmişse bir şey yapma; gitmemişse elle yaz.
</details>

<details>
<summary><b>"TikTok doğrulama istiyor" diyor</b></summary>

<br>

Uygulamayı aç, "TikTok hesabı"na dokun, bulmacayı kendin çöz. Robot doğrulamayı asla kendisi geçmeye çalışmaz; sen çözünce bir saat içinde kaldığı yerden devam eder.
</details>

<details>
<summary><b>Otomatik gönderim olmadı</b></summary>

<br>

Samsung, Xiaomi gibi telefonlar arka plandaki uygulamaları kapatabiliyor. Ayarlar → Uygulamalar → Seri Bekçisi → Pil → **Kısıtlanmamış** yap. Bildirimlerin açık olduğundan emin ol. Olmazsa uygulamadan **💬 Geri bildirim** gönder.
</details>

<details>
<summary><b>Arkadaş listemi ve mesajlarımı nasıl değiştiririm?</b></summary>

<br>

Uygulamada "Düzenle" ile TikTok sohbetlerinden seç. Bir kişiye dokununca ona özel mesajlarını yazabilir, onu listeden çıkarabilir ya da yalnız ona şimdi gönderebilirsin.
</details>

<details>
<summary><b>Nasıl kaldırırım?</b></summary>

<br>

Android: uygulamada otomatiği kapat, sonra uygulamayı sil. Windows: uygulamada **Otomatik gönder**'i kapat, sonra `%LOCALAPPDATA%\SeriBekcisi` klasörünü sil.
</details>

## 🔒 Gizlilik

| ✅ Cihazında kalır | ❌ Asla dışarı çıkmaz |
|---|---|
| TikTok girişin, arkadaş listen, mesajların, kayıtlar | Arkadaş adları, mesajlar, ekran görüntüleri, çerezler |

- **Hata raporu** (Windows, izin verirsen): yalnız hata türü, sürüm, Windows sürümü ve rastgele bir kurulum numarası.
- **Geri bildirim** (yalnız sen yazıp gönderirsen): yazdığın metin, uygulama sürümü, telefon modeli ve rastgele bir kurulum numarası. Arkadaşlarının adını yazma.
- **Güncelleme denetimi:** uygulama bu depodaki [`guncel.json`](guncel.json)'ı okur. İçinde yalnız sürüm numarası, indirme adresi, dosyanın doğrulama özeti ve sayfa seçicileri vardır. Yeni sürüm yalnız bu deponun sürüm sayfasından indirilir, özeti tutmazsa kurulmaz, kurulumda son onayı sen verirsin.

## 💬 Geri bildirim

Uygulamada **💬 Geri bildirim**'e dokun, yaz, gönder. Doğrudan geliştiriciye ulaşır.

GitHub hesabın varsa [**sorun bildir**](https://github.com/Rimgoen/seri-bekcisi/issues) sayfasını da kullanabilirsin (yazdıkların herkese açık görünür; arkadaşlarının adını yazma).

## 📄 Lisans

[PolyForm Noncommercial 1.0.0](LICENSE.md): Kişisel ve ticari olmayan her amaçla kullanabilir, değiştirebilir, paylaşabilirsin. **Satamaz, ücretli bir ürünün parçası yapamazsın.**

---

<div align="center">

**[Kurulum](KURULUM.md)** · **[Değişiklik geçmişi](CHANGELOG.md)** · **[Lisans](LICENSE.md)**

Ücretsiz, satılmaz · Sevgiyle ve bolca test ile yapıldı 🔥

</div>
