"""Gerçek tarayıcı + SAHTE TikTok sayfasıyla arıza senaryoları. TikTok'a bağlanmaz, gerçek mesaj gitmez.

Çalıştırma: .venv\\Scripts\\python.exe test_dayaniklilik.py [--eski seri.py'nin bulunduğu klasör]
--eski: Aynı senaryoları eski kodla oynatıp hatayı göstermek için. Başarısız sonuç beklenir.
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

KISILER = ["Ayşe", "Mehmet", "Zeynep"]
MOD = {"ad": "normal"}
GIDEN = []

SAYFA = """<!doctype html><meta charset=utf-8><body>
<div id=l></div><h2 data-e2e="dm-new-chat-nickname"></h2><p data-e2e="chat-uniqueid" id=u></p><div id=m></div>
<div data-e2e="message-input-area"><div contenteditable=true id=k style="border:1px solid;min-height:20px"></div></div>
<script>
const MOD=%(mod)s, K=%(kisiler)s;
if(MOD==='captcha'){document.body.innerHTML='<div id="captcha-verify-container" style="height:200px">Doğrula</div>'}
if(MOD==='liste_yok'||MOD==='oturum_yok'){document.body.innerHTML='Sayfa değişti'}
function ogeEkle(n){const d=document.createElement('div');d.dataset.e2e='dm-new-conversation-item';
 const s=document.createElement('span');s.dataset.e2e='dm-new-conversation-nickname';s.textContent=n;d.append(s);l.append(d);
 d.onclick=()=>{document.querySelector('h2').textContent=n;u.textContent='@'+TAN(n);m.textContent='';k.focus()}}
const TAN=n=>'t'+K.indexOf(n);
if(MOD==='ad_degisti')K[0]=K[0]+'🌀';
if(MOD==='kimlik'||MOD==='kimlik_yanlis')K[0]='Bambaşka Ad';
if(window.l&&location.hash.startsWith('#ac=')){const [n,tn]=decodeURIComponent(location.hash.slice(4)).split('|');
 setTimeout(()=>{document.querySelector('h2').textContent=n;u.textContent='@'+tn;k.focus()},300)}
if(window.l){K.forEach(ogeEkle); if(MOD==='cift_ad')ogeEkle(K[0]);}
function ciz(t,veri){const o=document.createElement('div');o.dataset.e2e='dm-new-chat-item';
 const b=document.createElement('div'); if(veri!==false)b.dataset.e2e='dm-new-message-text'; b.textContent=t;
 const u=document.createElement('div');u.dataset.e2e='dm-warning'; if(veri==='uyari'){u.innerHTML='<svg></svg>'}
 o.append(b,u);m.append(o)}
if(window.k)k.onkeydown=e=>{if(e.key!=='Enter')return;e.preventDefault();
 if(MOD==='engelli')return;  /* TikTok kabul etmiyor: Metin kutuda kalır */
 const t=k.textContent;k.textContent='';
 fetch('/gonderildi',{method:'POST',body:JSON.stringify([document.querySelector('h2').textContent,t])});
 if(MOD==='secici_bozuk')ciz(t,false);          /* Mesaj gitti ama seçici artık görmüyor */
 else if(MOD==='gec_gorunen')setTimeout(()=>ciz(t),6000);
 else if(MOD==='gelen_mesaj'){ciz(t);setTimeout(()=>ciz('selam sana da'),200)}
 else if(MOD==='uyari')ciz(t,'uyari');
 else ciz(t)};
</script>"""


class Sahte(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/@"):
            return self.profil()
        self.send_response(200)
        if MOD["ad"] == "oturum_yok":
            self.send_header("Set-Cookie", "sessionid=; Path=/; Max-Age=0")
        else:
            self.send_header("Set-Cookie", "sessionid=abc; Path=/; Max-Age=86400")
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write((SAYFA % {"mod": json.dumps(MOD["ad"]), "kisiler": json.dumps(KISILER)}).encode())

    def profil(self):
        # Kimlik 900 her zaman listedeki ilk kişidir (adı 'Bambaşka Ad' olmuş); yanlış modda Mesaj başka sohbeti açar
        ad, tanitici = "Bambaşka Ad", "t0"
        acilan = "t9" if MOD["ad"] == "kimlik_yanlis" else tanitici
        veri = {"__DEFAULT_SCOPE__": {"webapp.user-detail": {"userInfo": {"user": {"id": "900", "uniqueId": tanitici, "nickname": ad}}}}}
        hedef = urllib.parse.quote(f"{ad}|{acilan}")
        govde = ('<!doctype html><meta charset=utf-8>'
                 f'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">{json.dumps(veri)}</script>'
                 f'<button data-e2e="message-button" onclick="location.href=\'/messages#ac={hedef}\'">Mesaj</button>')
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(govde.encode())

    def do_POST(self):
        GIDEN.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(200)
        self.end_headers()


def sayim():
    return {k: sum(1 for ad, _ in GIDEN if ad == k) for k in KISILER}


def main():
    sys.stdout.reconfigure(errors="replace")  # Türkçe Windows konsolu emojiyi basamıyor; test bu yüzden düşmesin
    arg = sys.argv[1:]
    eski = arg[arg.index("--eski") + 1] if "--eski" in arg else None
    sunucu = ThreadingHTTPServer(("127.0.0.1", 0), Sahte)
    threading.Thread(target=sunucu.serve_forever, daemon=True).start()
    veri = Path(tempfile.mkdtemp(prefix="seri-dayanik-"))
    os.environ.update({"SERI_BEKCISI_VERI": str(veri), "SERI_BEKCISI_RAPOR_ADRES": "",
                       "SERI_BEKCISI_GUNCEL_ADRES": "http://127.0.0.1:1/yok",
                       "SERI_BEKCISI_TEST_ADRES": f"http://127.0.0.1:{sunucu.server_address[1]}"})
    if eski:
        sys.path.insert(0, eski)
    else:
        sys.path.insert(0, str(Path(__file__).parent))
    import seri

    bildirim = []
    seri.telegram = lambda m, onemli=True: bildirim.append(m)
    gercek_uyku = seri.time.sleep
    seri.time.sleep = lambda s: gercek_uyku(min(s, 0.05))

    def senaryo(mod, kac_kez, kimlikler=None):
        MOD["ad"] = mod
        GIDEN.clear()
        bildirim.clear()
        for f in veri.glob("durum*"):
            f.unlink()
        (veri / "ayarlar.json").write_text(json.dumps({"arkadaslar": {k: [] for k in KISILER}, "emojiler": ["🔥"], "kimlikler": kimlikler or {}}), encoding="utf-8")
        for _ in range(kac_kez):  # Her tur bir saat başı çalışmasıdır
            try:
                seri.gonder()
            except SystemExit:
                pass
        return sayim()

    sonuc = []

    def bak(ad, sart, ayrinti):
        sonuc.append(sart)
        print(f"{'TAMAM ' if sart else 'HATALI'} {ad}: {ayrinti}", flush=True)

    try:
        s = senaryo("secici_bozuk", 4)
        bak("Seçici bozulunca saat başı spam olmaz (4 çalışma, kişi başı en çok 2)", max(s.values()) <= 2, s)
        bak("  ...ve kullanıcıya söylenir", any("telefondan bak" in b for b in bildirim), bildirim[-1:] )

        s = senaryo("engelli", 3)
        d = json.loads((veri / "durum.json").read_text(encoding="utf-8")) if (veri / "durum.json").exists() else {}
        bak("Mesaj kutuda kalınca gönderildi denmez", sum(s.values()) == 0 and "son_gun" not in d, s)
        MOD["ad"] = "normal"
        GIDEN.clear()
        seri.gonder()
        bak("  ...engel kalkınca aynı gün yine gider (hakkı yanmadı)", sayim() == {k: 1 for k in KISILER}, sayim())

        s = senaryo("gec_gorunen", 2)
        bak("Mesaj 6 sn geç görünse de ikinci mesaj gitmez", s == {k: 1 for k in KISILER}, s)

        s = senaryo("gelen_mesaj", 2)
        bak("Karşı taraf o an yazsa da ikinci mesaj gitmez", s == {k: 1 for k in KISILER}, s)

        s = senaryo("uyari", 1)
        d = json.loads((veri / "durum.json").read_text(encoding="utf-8")) if (veri / "durum.json").exists() else {}
        bak("TikTok mesajı uyarıyla reddederse 'gitti' denmez", "son_gun" not in d and not (d.get("gonderilen") or {}).get("adlar"), d.get("gonderilen"))

        s = senaryo("cift_ad", 1)
        bak("Aynı adlı iki sohbette yanlış kişiye yazılmaz", s["Ayşe"] == 0 and s["Mehmet"] == 1, s)

        s = senaryo("ad_degisti", 1)
        bak("Ad değişince gönderilmez ama yeni ad söylenir", s["Ayşe"] == 0 and s["Mehmet"] == 1 and any("Ayşe🌀" in b and "değiştirmiş olabilir" in b for b in bildirim), bildirim[-1:])

        senaryo("kimlik", 2, {"Ayşe": "900"})
        ayar = json.loads((veri / "ayarlar.json").read_text(encoding="utf-8"))
        bak("Ad tamamen değişse de kimlikle bulunur, bir kez gider, kayıt taşınır",
            [a for a, _ in GIDEN].count("Bambaşka Ad") == 1 and "Bambaşka Ad" in ayar["arkadaslar"]
            and ayar["kimlikler"] == {"Bambaşka Ad": "900"} and sayim()["Mehmet"] == 1, (GIDEN, ayar.get("kimlikler")))

        senaryo("kimlik_yanlis", 2, {"Ayşe": "900"})
        ayar = json.loads((veri / "ayarlar.json").read_text(encoding="utf-8"))
        bak("Kimlikle açılan sohbet başkasınınsa gönderilmez, kayıt değişmez",
            not any(a == "Bambaşka Ad" for a, _ in GIDEN) and "Ayşe" in ayar["arkadaslar"], GIDEN)

        s = senaryo("captcha", 2)
        bak("Doğrulama ekranı doğru adıyla ve tek uyarıyla söylenir", sum(s.values()) == 0 and len(bildirim) == 1 and "doğrulama istiyor" in bildirim[0], bildirim)

        s = senaryo("oturum_yok", 1)
        bak("Oturum düşünce 'giriş düşmüş' denir", sum(s.values()) == 0 and any("Giriş düşmüş" in b for b in bildirim), bildirim)

        s = senaryo("normal", 2)
        bak("Normal gün: Herkese tam bir mesaj", s == {k: 1 for k in KISILER}, s)
    finally:
        shutil.rmtree(veri, ignore_errors=True)
    print(f"\n{sum(sonuc)}/{len(sonuc)} geçti")
    sys.exit(0 if all(sonuc) else 1)


if __name__ == "__main__":
    main()
