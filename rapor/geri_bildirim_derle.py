"""Uygulamadan gelen geri bildirimleri aracıdan çekip konulara ayrılmış bir rapor yazar.

Kullanım:
    py -3 rapor/geri_bildirim_derle.py                  # hepsi
    py -3 rapor/geri_bildirim_derle.py --sonra 2026-12-01
    py -3 rapor/geri_bildirim_derle.py --cikti rapor.md --json ham.json

Gizli anahtar: SERI_DERLEME_ANAHTARI ortam değişkeni ya da rapor/.derleme_anahtari dosyası (git'e girmez).
Aracıdaki karşılığı: `npx wrangler secret put DERLEME_ANAHTARI`.
"""
import argparse
import collections
import datetime
import json
import os
import sys
import urllib.request
from pathlib import Path

ADRES = os.environ.get("SERI_BEKCISI_RAPOR_ADRES", "https://seri-bekcisi-rapor.seribekcisi.workers.dev")
ISTEMCI = "SeriBekcisi-Derleme/1.0"  # Cloudflare Python'un varsayılan istemci adını reddediyor

# Konu -> anahtar kelimeler (küçük harf). Bir bildirim birden çok konuya girebilir; hiçbirine uymazsa "diğer".
KONULAR = {
    "giriş / oturum": ["giriş", "giris", "oturum", "şifre", "sifre", "login", "çıkış yap"],
    "doğrulama (captcha)": ["doğrulama", "dogrulama", "captcha", "bulmaca", "robot musun"],
    "gönderilmedi / eksik": ["gitmedi", "gönderilmedi", "gonderilmedi", "gönderemedi", "gidemedi", "kutuda", "eksik", "bulunamadı", "bulunamadi"],
    "çift / fazla mesaj": ["iki kere", "iki mesaj", "2 mesaj", "çift", "cift", "fazla mesaj", "tekrar gönder"],
    "bildirim": ["bildirim", "uyarı", "uyari", "haber"],
    "otomatik / zamanlama": ["otomatik", "saat", "zaman", "alarm", "pil", "kapanıyor", "arka plan"],
    "güncelleme / kurulum": ["güncelle", "guncelle", "kurulum", "yükle", "yukle", "apk", "exe", "indir"],
    "arayüz": ["arayüz", "arayuz", "ekran", "buton", "düğme", "dugme", "tasarım", "renk", "yazı"],
    "öneri / istek": ["keşke", "keske", "öneri", "oneri", "olsa", "ekle", "istiyorum", "iphone", "ios"],
}


def konular(metin):
    m = metin.casefold()
    k = [ad for ad, kelimeler in KONULAR.items() if any(w in m for w in kelimeler)]
    return k or ["diğer"]


def anahtar_bul():
    a = os.environ.get("SERI_DERLEME_ANAHTARI")
    if a:
        return a.strip()
    dosya = Path(__file__).with_name(".derleme_anahtari")
    if dosya.exists():
        return dosya.read_text(encoding="utf-8").strip()
    sys.exit("Gizli anahtar yok: SERI_DERLEME_ANAHTARI ya da rapor/.derleme_anahtari")


def cek(anahtar):
    istek = urllib.request.Request(f"{ADRES}/geri-bildirimler", headers={"X-Derleme": anahtar, "User-Agent": ISTEMCI})
    with urllib.request.urlopen(istek, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def rapor(kayitlar, bugun=None):
    bugun = bugun or datetime.date.today().isoformat()
    kayitlar = sorted(kayitlar, key=lambda k: k.get("zaman", ""), reverse=True)
    s = [f"# Seri Bekçisi geri bildirimleri ({bugun})", "", f"Toplam **{len(kayitlar)}** geri bildirim"
         + (f", {kayitlar[-1]['zaman'][:10]} → {kayitlar[0]['zaman'][:10]}" if kayitlar else "") + ".", ""]
    if not kayitlar:
        return "\n".join(s + ["Henüz geri bildirim yok.", ""])
    surum = collections.Counter(f"{k.get('platform', '?')} {k.get('surum', '?')}" for k in kayitlar)
    kurulum = len({k.get("kurulum") for k in kayitlar})
    s += ["## Özet", "", f"- Farklı kurulum: {kurulum}", "- Sürüm: " + ", ".join(f"{a} ({n})" for a, n in surum.most_common()), ""]
    gruplar = collections.defaultdict(list)
    for k in kayitlar:
        for ad in konular(k.get("metin", "")):
            gruplar[ad].append(k)
    s += ["| Konu | Adet |", "|---|---|"] + [f"| {ad} | {len(l)} |" for ad, l in sorted(gruplar.items(), key=lambda x: -len(x[1]))] + [""]
    for ad, l in sorted(gruplar.items(), key=lambda x: -len(x[1])):
        s += [f"## {ad} ({len(l)})", ""]
        for k in l:
            tek_satir = " ".join(k.get("metin", "").split())
            s.append(f"- **{k.get('zaman', '')[:16].replace('T', ' ')}** · {k.get('platform')} {k.get('surum')} · "
                     f"{k.get('cihaz') or '?'} · `{k.get('kurulum')}`  \n  {tek_satir}")
        s.append("")
    return "\n".join(s)


def ana():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sonra", help="Yalnız bu tarihten (YYYY-AA-GG) sonrakiler")
    ap.add_argument("--cikti", default=f"geri-bildirimler-{datetime.date.today().isoformat()}.md")
    ap.add_argument("--json", help="Ham veriyi de bu dosyaya yaz")
    a = ap.parse_args()
    kayitlar = cek(anahtar_bul())
    if a.sonra:
        kayitlar = [k for k in kayitlar if k.get("zaman", "")[:10] >= a.sonra]
    Path(a.cikti).write_text(rapor(kayitlar), encoding="utf-8")
    if a.json:
        Path(a.json).write_text(json.dumps(kayitlar, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(kayitlar)} geri bildirim → {a.cikti}")


if __name__ == "__main__":
    ana()
