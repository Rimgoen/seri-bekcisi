# Nabız: Bilgisayar kapalıyken uyarı

Bilgisayar kapalıysa robot çalışmaz, uyarı da gönderemez. Nabız bunu dışarıdan yakalar: Robot gönderimi bitirince aracıya tarih yollar, aracı 23:00'te (Türkiye) o günün sinyalini görmezse Telegram'dan haber verir.

Yalnız kişisel kurulum içindir. Sinyalde yalnız tarih gider. Herkese açık sürümde `nabiz` ayarı yoktur, istek de gitmez.

## Kurulum
```powershell
cd rapor
npx wrangler kv namespace create SERI      # Çıkan id'yi wrangler.toml'daki kv_namespaces'e yaz, iki bölümün yorumunu aç
npx wrangler secret put NABIZ_ANAHTARI     # En az 32 karakter rastgele metin
npx wrangler deploy
```

Sonra robotun `ayarlar.json` dosyasına ekle (git'e gitmez):
```json
"nabiz": { "adres": "https://seri-bekcisi-rapor.seribekcisi.workers.dev", "anahtar": "<aynı metin>" }
```

## Kapatmak
`ayarlar.json`'dan `nabiz`'i sil, `wrangler.toml`'da `[triggers]` bölümünü yoruma al, `npx wrangler deploy`.
