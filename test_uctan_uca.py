"""Arayüzü baştan sona, gerçek Edge ile ve SAHTE bir TikTok sayfasıyla dener. TikTok'a bağlanmaz, mesaj gitmez.

Çalıştırma: .venv\\Scripts\\python.exe test_uctan_uca.py [exe yolu] [--ekran klasör]
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

KISILER = [f"Arkadaş {i}" for i in range(1, 31)] + ["örnek🌀"]  # 31 kişi, ilk 10'u görünür: Kaydırma denenir
GIDEN = []
RAPORLAR = []
BOZUK = {"acik": False}
GUNCEL = {"son_surum": "9.9.9", "indirme": "https://github.com/Rimgoen/seri-bekcisi/releases/latest"}

SAYFA = """<!doctype html><meta charset=utf-8><body><style>#l{height:400px;overflow:auto}#l div{height:60px}</style>
<div id=l></div><h2 data-e2e="dm-new-chat-nickname"></h2><div id=m></div>
<div data-e2e="message-input-area"><div contenteditable=true id=k style="border:1px solid"></div></div>
<script>
const K=%s; let g=0;
function yukle(){for(const n of K.slice(g,g+10)){const d=document.createElement('div');d.dataset.e2e='dm-new-conversation-item';
 const s=document.createElement('span');s.dataset.e2e='dm-new-conversation-nickname';d.append(s);l.append(d);
 setTimeout(()=>s.textContent=n,300); /* adlar sonradan dolar */
 d.onclick=()=>{document.querySelector('h2').textContent=n;m.textContent='';k.focus()};}g+=10}
yukle();l.onscroll=()=>{if(l.scrollTop+l.clientHeight>=l.scrollHeight-5&&g<K.length)yukle()};
k.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();const t=k.textContent;k.textContent='';
 const b=document.createElement('p');b.dataset.e2e='dm-new-message-text';b.textContent=t;m.append(b);
 fetch('/gonderildi',{method:'POST',body:JSON.stringify([document.querySelector('h2').textContent,t])})}};
</script>""" % json.dumps(KISILER, ensure_ascii=False)


class Sahte(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        girdi = "sessionid=abc" in (self.headers.get("Cookie") or "")
        if self.path == "/guncel.json":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(GUNCEL).encode())
            return
        if self.path == "/messages" and BOZUK["acik"]:
            self.send_response(200)
            self.end_headers()
            self.wfile.write("<meta charset=utf-8>Sayfa değişti".encode())
            return
        if self.path == "/messages" and not girdi:
            self.send_response(302)
            self.send_header("Location", "/login")
            self.end_headers()
            return
        self.send_response(200)
        if self.path == "/login":
            self.send_header("Set-Cookie", "sessionid=abc; Path=/; Max-Age=86400")
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(SAYFA.encode() if self.path == "/messages" else "<meta charset=utf-8>Sahte giriş".encode())

    def do_POST(self):
        (RAPORLAR if self.path == "/rapor" else GIDEN).append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(200)
        self.end_headers()


def ana():
    arg = sys.argv[1:]
    ekran_dizini = None
    if "--ekran" in arg:
        i = arg.index("--ekran")
        ekran_dizini = Path(arg[i + 1])
        ekran_dizini.mkdir(parents=True, exist_ok=True)
        del arg[i:i + 2]
    komut = [arg[0]] if arg else [sys.executable, str(Path(__file__).with_name("uygulama.py"))]

    sahte = ThreadingHTTPServer(("127.0.0.1", 0), Sahte)
    threading.Thread(target=sahte.serve_forever, daemon=True).start()
    veri = tempfile.mkdtemp(prefix="seri-test-")
    ortam = {**os.environ, "SERI_BEKCISI_VERI": veri, "SERI_BEKCISI_PENCERESIZ": "1", "PYTHONUNBUFFERED": "1",
             "SERI_BEKCISI_GOREV_EK": " TEST", "SERI_BEKCISI_TEST_ADRES": f"http://127.0.0.1:{sahte.server_address[1]}",
             "SERI_BEKCISI_RAPOR_ADRES": f"http://127.0.0.1:{sahte.server_address[1]}/rapor",
             "SERI_BEKCISI_GUNCEL_ADRES": f"http://127.0.0.1:{sahte.server_address[1]}/guncel.json"}
    uyg = subprocess.Popen(komut, env=ortam, cwd=veri)
    adres_dosyasi = Path(veri) / "arayuz.json"
    for _ in range(120):
        if adres_dosyasi.exists():
            break
        time.sleep(0.5)
    adres = json.loads(adres_dosyasi.read_text(encoding="utf-8"))["adres"]

    def ekran(s, ad):
        if ekran_dizini:
            s.screenshot(path=str(ekran_dizini / f"{ad}.png"))

    try:
        with sync_playwright() as p:
            t = p.chromium.launch(channel="msedge", headless=True)
            s = t.new_page(viewport={"width": 484, "height": 740}, color_scheme="light")
            hatalar = []
            s.on("pageerror", lambda e: hatalar.append(str(e)))
            s.goto(adres)

            # Onay zorunlu
            expect(s.locator("#ekran-onay")).to_be_visible()
            expect(s.locator("#onay-dugme")).to_be_disabled()
            ekran(s, "1-onay")
            s.check("#onay-kutu")
            s.click("#onay-dugme")

            # Giriş: Sahte giriş sayfası çerezi koyar, pencere kendiliğinden kapanır
            expect(s.locator("#ekran-giris")).to_be_visible()
            ekran(s, "2-giris")
            s.click("#giris-dugme")

            # Tarama: Kaydırınca 31 kişinin hepsi gelmeli
            expect(s.locator("#ekran-secim")).to_be_visible(timeout=60000)
            expect(s.locator("#liste label")).to_have_count(len(KISILER), timeout=120000)
            ekran(s, "3-secim")

            # Sınır: 21. kişi seçilemez
            kutular = s.locator("#liste input")
            for i in range(21):
                kutular.nth(i).check(force=True) if i < 20 else kutular.nth(i).click()
            expect(s.locator("#secili-sayi")).to_have_text("20 / 20 kişi seçili")
            for i in range(20):
                kutular.nth(i).uncheck()

            # Arama + emojili ad + listenin sonundaki kişi (kaydırma gerektirir)
            s.fill("#ara", "örnek")
            s.locator("#liste input").first.check()
            s.fill("#ara", "Arkadaş 30")
            s.locator("#liste input").first.check()
            s.fill("#ara", "Arkadaş 1")
            s.locator("#liste label", has_text=re.compile("^Arkadaş 1$")).locator("input").check()
            s.fill("#mesajlar", "selam testi")
            # Kişiye özel mesaj: Arkadaş 30 ortak mesajı değil kendi mesajını almalı
            s.fill("#ara", "Arkadaş 30")
            s.locator("#liste .ozel-dugme").first.click()
            s.locator("#liste textarea").first.fill("sana özel")
            expect(s.locator("#liste .ozel-dugme").first).to_have_text("Özel mesaj ✓")
            s.fill("#ara", "")
            s.click("#kaydet-dugme")

            # Panel
            expect(s.locator("#ekran-panel")).to_be_visible()
            expect(s.locator("#sayi")).to_have_text("0/3")
            ekran(s, "4-panel")

            # Kuru deneme mesaj göndermez
            s.click("#dene-dugme")
            expect(s.locator("#panel-sonuc")).to_contain_text("Bağlantı sağlam: 3", timeout=180000)
            assert GIDEN == [], GIDEN

            # Gerçek gönderim
            s.click("#gonder-dugme")
            expect(s.locator("#sayi")).to_have_text("3/3", timeout=240000)
            expect(s.locator("#gonder-dugme")).to_be_hidden()
            ekran(s, "5-bitti")
            assert sorted(a for a, _ in GIDEN) == sorted(["örnek🌀", "Arkadaş 30", "Arkadaş 1"]), GIDEN
            assert dict(GIDEN) == {"örnek🌀": "selam testi", "Arkadaş 30": "sana özel", "Arkadaş 1": "selam testi"}, GIDEN
            expect(s.locator("#yeni-surum")).to_contain_text("9.9.9")
            assert RAPORLAR == [], RAPORLAR  # Hata yokken rapor gitmez

            # Sayfa bozulunca: Kullanıcı nedenini görür, geliştiriciye adsız rapor gider
            expect(s.locator("#dene-dugme")).to_be_enabled(timeout=30000)
            BOZUK["acik"] = True
            s.click("#dene-dugme")
            expect(s.locator("#panel-sonuc")).to_contain_text("Sohbet listesi yüklenmedi", timeout=90000)
            BOZUK["acik"] = False
            assert [r["kod"] for r in RAPORLAR] == ["liste_yuklenmedi"], RAPORLAR
            ham = json.dumps(RAPORLAR, ensure_ascii=False)
            assert "Arkadaş" not in ham and "örnek" not in ham and "selam" not in ham, ham
            ekran(s, "7-hata")

            # Anahtarsız istek reddedilir: Başka site mesaj gönderemez
            for yol in ("/api/gonder", "/api/onay"):
                assert s.request.post(urllib.parse.urljoin(adres, yol), headers={"X-Anahtar": "yanlis"}).status == 403, yol

            # Otomatik aç-kapat (TEST adlı görev, hemen silinir)
            expect(s.locator("#otomatik")).to_be_enabled(timeout=30000)
            s.click("#otomatik", force=True)
            for _ in range(120):
                if s.evaluate("D.is.ad === 'otomatik' && !D.is.calisiyor"):
                    break
                time.sleep(0.5)
            print("is sonucu:", s.evaluate("JSON.stringify(D.is)"))
            assert s.evaluate("D.otomatik") is True
            kurulan = subprocess.run(["powershell", "-NoProfile", "-Command",
                                      "$g = Get-ScheduledTask 'Seri Bekcisi TEST'; $g.Triggers.Count; $g.Actions[0].Execute"],
                                     capture_output=True, text=True, encoding="oem", errors="replace")  # Yolda 'ı' varsa çözülemiyordu
            print("gorev:", kurulan.stdout.split())
            assert kurulan.stdout.split()[0] == "3", kurulan.stdout + kurulan.stderr
            expect(s.locator("#otomatik")).to_be_enabled(timeout=30000)
            s.click("#otomatik", force=True)
            for _ in range(120):
                if s.evaluate("!D.is.calisiyor && !D.otomatik"):
                    break
                time.sleep(0.5)
            assert s.evaluate("D.otomatik") is False

            s.emulate_media(color_scheme="dark")
            ekran(s, "6-koyu")
            assert hatalar == [], hatalar
            t.close()
        print("UCTAN UCA TAMAM. Sahte sayfaya giden:", len(GIDEN))
    finally:
        # Test yarıda düşse de TEST görevleri kalmasın: Kalırsa gerçek profille gönderim yapabilir (27.11'de kaldı)
        for g in ("Seri Bekcisi TEST", "Seri Bekcisi Kontrol TEST"):
            subprocess.run(["schtasks", "/Delete", "/TN", g, "/F"], capture_output=True)
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(uyg.pid)], capture_output=True)  # exe iki süreçtir, ağaçla kapat
        uyg.kill()
        time.sleep(1)
        shutil.rmtree(veri, ignore_errors=True)


if __name__ == "__main__":
    ana()
