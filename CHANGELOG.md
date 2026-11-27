# Değişiklik geçmişi

İki uygulama aynı depoda: **Android** (telefon) ve **Windows** (bilgisayar). Sürüm numaraları ayrıdır.

## Android 0.8.0 (2026-11-27): ilk herkese açık sürüm
- **Uygulama içi güncelleme:** Yeni sürüm çıkınca haber verir; tek dokunuşla indirir, dosyanın doğrulama özetini denetler, Android'in yükleyicisiyle kurar (son onay senin). Dosya yalnız bu deponun sürüm sayfasından indirilir.
- **Geri bildirim:** Uygulamadan yazdığın metin doğrudan geliştiriciye gider (sürüm ve telefon modeliyle; başka bir şey değil).
- Kalıcı imza: Bundan sonraki her sürüm silmeden üzerine kurulur.

## Android 0.7.x (2026-11-27)
- **Yeni arayüz:** İlerleme halkası, kişi kartları, alttan açılan sayfalar, alevli simge.
- **"Şimdi yalnız ona gönder":** Tek kişiye deneme gönderimi.
- TikTok'un yazı kutusuna (Draft.js) uygun yazma: Önceki sürümlerde yazı kutuda görünüp gitmiyordu; tarayıcı metin komutları düzenleyiciyi bozuyordu, tamamen kaldırıldı.
- Tek kişilik gönderimin bildirimi yalnız o kişiden söz eder; "yeniden denenecek" yalnız gerçekten denenecekse yazılır.

## Android 0.5–0.6 (2026-11-27)
- **Otomatik gönderim:** Her gün rastgele bir saatte (en geç 21:00), telefon kilitliyken; gidemeyen bir saat sonra, 23:30'da son kez. Açarken varsayılan "yarından başlasın".
- Bilgisayardaki ayarlar.json içe aktarılabilir (arkadaşlar, mesajlar, kimlikler).
- Adını değiştiren arkadaş profilinden bulunur ve kullanıcı adıyla doğrulanır.
- Düzeltmeler: uzun sohbette gitmiş mesajı "gitmedi" sanmama (o gün kilitlenir, "telefondan bak"), zamanlayıcı zinciri, gece yarısı, 40 dakikalık süre sınırı, kilit ekranında gizli bildirim.

## Android 0.1–0.4 (2026-11-27): keşif
- Telefonun kendi tarayıcısında TikTok'un masaüstü mesaj sayfası; telefon kilitliyken arka planda okuma ve ilk gerçek gönderim.

## Windows 0.4.1 (2026-11-27)
- Güncelleme bilgisi yeni depodan (`Rimgoen/seri-bekcisi`) okunur.
- Hata raporu aracısına telefon hata kodları ve geri bildirim eklendi.

## Windows 0.4.0 (2026-11-27)
- **Adı tamamen değişen arkadaş da bulunur.** Her kişinin değişmeyen sayısal TikTok kimliği kaydedilir. Kişi listede bulunamazsa robot kimlikle profilini açar, "Mesaj" ile sohbetine geçer, sohbet başlığındaki @adı profilinkiyle karşılaştırır; tutarsa gönderir ve listedeki adı kendisi günceller. Tutmazsa göndermez.
- Kimlik yalnız sorgu içindir: Günlük gönderim eskisi gibi listeden yapılır; profil ziyareti yalnız biri bulunamayınca ve yalnız o kişi için olur (doğrulama ekranını tetiklememek için).
- Ad taşınırken bugünkü "gitti" kaydında iki ad birden tutulur: Robot o anda kapansa da ikinci mesaj gitmez.
- Yeni komut: `py -3 seri.py kimlik`, listedekilerin kimliğini bir kez öğrenir (mesaj yazmaz). Doğrulama çıkarsa kullanıcı açık pencerede kendisi geçer, robot 5 dakika bekleyip kaldığı yerden sürer; doğrulamayı robot asla kendisi geçmez. Zamanlanmış gönderimde (kimse başında değilken) eskisi gibi durup haber verir.
- Düzeltmeler: listeden çıkan kişinin kalan kimliği yok sayılır ve arayüz onu siler (aynı adı alan başkasına yanlışlıkla gidilmesin); ad taşınamazsa yeni ad "gitti" sayılmaz; ayar dosyası tek kilitli kapıdan yazılır (arayüz ve robot çakışmasın); bir çalışmada en çok 2 profil ziyareti; kuru denemede profil açılmaz.
- Geliştirici kipinde bildirim için yerel betik yolu ayardan (`bildirim_betigi`) okunur; yol koda gömülmez.
- README'den yapım araçları çıkarıldı.
- Rapor aracısına yeni hata kodları: `profil_okunamadi`, `kimlik_uyusmuyor`, `mesaj_dugmesi_yok`, `tanitici_yok`.

## Windows 0.3.1 (2026-11-27)
- Arkadaş adını değiştirince ("ayse🌀" → "ayse") robot yine göndermez, ama artık nedenini söyler: "Listede 'ayse' var; kişi adını değiştirmiş olabilir." Benzerlik yalnız emoji, boşluk ve büyük/küçük harf farkıdır; "ü" ile "u" farklı sayılır. Gönderim bu benzerliğe göre yapılmaz.
- README baştan yazıldı: önce kullanıcı (exe kurulumu, sınırlar, sorunlar, gizlilik), sonra geliştirici.
- `.gitignore`: tarayıcı profil klasörleri ve yedek dosyalar depoya girmez.

## Windows 0.3.0 (2026-11-15)
- Dayanıklılık: çift mesaj kilitleri, kişi başı günde en çok 2 deneme, ardışık hata freni, doğrulama ekranında durma.
- Güncelleme yolu (`guncel.json`: yalnız seçici ve sürüm), nabız, anonim hata raporu aracısı.

## Windows 0.2.0
- Hata bildirimi ve anonim rapor.

## Windows 0.1.0
- Tek dosyalık uygulama ve arayüz; ilk paylaşılabilir sürüm.
