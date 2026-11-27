"""Seri Bekçisi: Robotun arayüzü. Python'un kendi sunucusu yalnız bu bilgisayara açılır, ekran Edge penceresidir.

Çift tıklama: arayüz. Görev Zamanlayıcı: `SeriBekcisi.exe zamanli` ya da `kontrol` (arayüzsüz çalışır).
Test: SERI_BEKCISI_VERI ayrı veri klasörü seçer, SERI_BEKCISI_PENCERESIZ=1 Edge penceresi açmaz.
"""
import base64
import ctypes
import datetime
import filecmp
import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import seri

KAYNAK = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
ADRES_DOSYASI = seri.VERI / "arayuz.json"
EDGE_YERLERI = [Path(os.environ.get(k, "")) / "Microsoft/Edge/Application/msedge.exe"
                for k in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA")]
_ek = os.environ.get("SERI_BEKCISI_GOREV_EK", "")  # Test görevi gerçek görevle karışmasın
GOREV = "Seri Bekcisi" + _ek
KONTROL_GOREVI = "Seri Bekcisi Kontrol" + _ek
GIZLI = subprocess.CREATE_NO_WINDOW
VARSAYILAN_MESAJLAR = ["🔥", "👋", "✨"]


def ayar_oku():
    return seri.ayarlari_oku() if seri.AYARLAR.exists() else {"arkadaslar": {}, "emojiler": list(VARSAYILAN_MESAJLAR)}


# --- Otomatik çalışma (Görev Zamanlayıcı) ---

def _powershell(betik):
    kod = base64.b64encode(betik.encode("utf-16-le")).decode()
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", kod],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, creationflags=GIZLI)


def otomatik_acik_mi():
    r = subprocess.run(["schtasks", "/Query", "/TN", GOREV], capture_output=True, creationflags=GIZLI)
    return r.returncode == 0


def kurulu_exe():
    """Görev indirilenler klasöründeki dosyaya bağlanmasın: Silinirse robot sessizce ölür."""
    if not getattr(sys, "frozen", False):
        return None
    hedef = seri.VERI / "SeriBekcisi.exe"
    kaynak = Path(sys.executable)
    if kaynak.resolve() != hedef.resolve():
        shutil.copy2(kaynak, hedef)
    return hedef


def kurulu_guncelle():
    """Yeni sürüm açılınca görevin kullandığı kopya da yenilenmeli: Yoksa kullanıcı düzeltmeyi indirir, robot eskiyle sürer.
    Görev o an çalışıyorsa dosya kilitlidir; bir sonraki açılışta yeniden denenir."""
    if not getattr(sys, "frozen", False) or not otomatik_acik_mi():
        return
    hedef, kaynak = seri.VERI / "SeriBekcisi.exe", Path(sys.executable)
    try:
        if kaynak.resolve() != hedef.resolve() and not (hedef.exists() and filecmp.cmp(kaynak, hedef, shallow=False)):
            with seri.tek_calisma():
                shutil.copy2(kaynak, hedef)
            seri.kaydet(f"Otomatik görevin kopyası {seri.SURUM} sürümüne güncellendi.")
    except (OSError, seri.Mesgul) as e:
        seri.kaydet(f"Görev kopyası güncellenemedi: {type(e).__name__}")


def tirnak(metin):
    return "'" + str(metin).replace("'", "''") + "'"


def otomatik_ac():
    exe = kurulu_exe()
    if exe:
        calistir, oneki = exe, ""
    else:  # Geliştirici modu
        calistir, oneki = Path(sys.executable).with_name("pythonw.exe"), f'"{Path(__file__).resolve()}" '
    calisma = seri.VERI
    betik = f"""
$ErrorActionPreference = 'Stop'
$git = New-ScheduledTaskAction -Execute {tirnak(calistir)} -Argument {tirnak(oneki + 'zamanli')} -WorkingDirectory {tirnak(calisma)}
$saatBasi = New-ScheduledTaskTrigger -Once -At (Get-Date).Date.AddHours((Get-Date).Hour + 1) -RepetitionInterval (New-TimeSpan -Hours 1)
$oturum = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$sinif = Get-CimClass -Namespace ROOT\\Microsoft\\Windows\\TaskScheduler -ClassName MSFT_TaskEventTrigger
$uyanma = New-CimInstance -CimClass $sinif -ClientOnly
$uyanma.Enabled = $true
$uyanma.Delay = 'PT1M'
$uyanma.Subscription = '<QueryList><Query Id="0" Path="System"><Select Path="System">*[System[Provider[@Name=''Microsoft-Windows-Power-Troubleshooter''] and EventID=1]]</Select></Query></QueryList>'
$ayar = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName {tirnak(GOREV)} -Action $git -Trigger @($saatBasi, $oturum, $uyanma) -Settings $ayar -Force | Out-Null
$kGit = New-ScheduledTaskAction -Execute {tirnak(calistir)} -Argument {tirnak(oneki + 'kontrol')} -WorkingDirectory {tirnak(calisma)}
$kAyar = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 15)
Register-ScheduledTask -TaskName {tirnak(KONTROL_GOREVI)} -Action $kGit -Trigger (New-ScheduledTaskTrigger -Daily -At 23:30) -Settings $kAyar -Force | Out-Null
"""
    r = _powershell(betik)
    if r.returncode != 0:
        raise RuntimeError("Otomatik çalışma açılamadı: " + (r.stderr or r.stdout).strip()[:300])


def otomatik_kapat():
    r = _powershell(f"""$ErrorActionPreference = 'Stop'
Unregister-ScheduledTask -TaskName {tirnak(GOREV)} -Confirm:$false
Unregister-ScheduledTask -TaskName {tirnak(KONTROL_GOREVI)} -Confirm:$false""")
    if r.returncode != 0:
        raise RuntimeError("Otomatik çalışma kapatılamadı: " + (r.stderr or r.stdout).strip()[:300])


# --- Uzun işler: Tarayıcı işleri arka planda koşar, ekran durumu sorarak izler ---

class Isler:
    def __init__(self):
        self.kilit = threading.Lock()
        self.durum = {"ad": None, "calisiyor": False, "sonuc": None, "hata": None}
        self.bitti = threading.Event()
        self.bitti.set()

    def baslat(self, ad, is_):
        with self.kilit:
            if self.durum["calisiyor"]:
                raise seri.Mesgul("Başka bir iş sürüyor, bitmesini bekle.")
            self.durum = {"ad": ad, "calisiyor": True, "sonuc": None, "hata": None}
            self.bitti.clear()

        def kos():
            sonuc, hata = None, None
            try:
                sonuc = is_()
            except SystemExit as e:  # gonder() sayfa açılamayınca metniyle çıkar
                hata = str(e.code)
            except seri.Mesgul as e:
                hata = str(e)
            except Exception as e:
                hata = str(e) or type(e).__name__
                seri.kaydet(f"HATA ({ad}): {hata}"[:400])
                seri.rapor(*seri.hata_kodu(e))
            with self.kilit:
                self.durum = {"ad": ad, "calisiyor": False, "sonuc": sonuc, "hata": hata}
            self.bitti.set()

        threading.Thread(target=kos, daemon=True).start()


ISLER = Isler()
_otomatik = {"acik": None}


def giris_isi():
    tamam = seri.giris()
    if tamam:
        seri.durum_degistir(lambda d: d.update(giris_tamam=True))
    return {"girildi": tamam}


def kayit_sonu(satir=12):
    """Ekran saniyede bir sorar: Her seferinde bütün kayıt dosyasını okumasın."""
    try:
        with seri.KAYIT.open("rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 8192))
            return f.read().decode("utf-8", errors="replace").splitlines()[-satir:]
    except OSError:
        return []


def gorev_uyarisi(durum, otomatik):
    """Görev silinmiş ya da bozulmuşsa robot çalışmaz, kendi hatasını da bildiremez. Pencere açıkken bari burada görünsün."""
    son = durum.get("son_calisma")
    if not otomatik or not son:
        return None
    try:
        gecen = datetime.datetime.now() - datetime.datetime.fromisoformat(son)
    except ValueError:
        return None
    if gecen > datetime.timedelta(hours=seri.GOREV_SESSIZLIK_SAAT):
        return "Otomatik görev bir gündür çalışmamış. Otomatik gönderi kapatıp yeniden aç."
    return None


def tara_isi():
    return {"adlar": seri.sohbetleri_tara()}


def durum_ozeti():
    durum = seri.durum_oku()
    ayar = ayar_oku()
    bugun = datetime.date.today().isoformat()
    giden = seri.bugun_gidenler(durum, bugun)
    if durum.get("son_gun") == bugun:
        giden |= set(ayar["arkadaslar"])
    kayit = kayit_sonu()
    if _otomatik["acik"] is None:
        _otomatik["acik"] = otomatik_acik_mi()
    hedef = durum.get("hedef") or {}
    return {
        "onay": bool(durum.get("onay")),
        "girildi": bool(durum.get("giris_tamam")),
        "arkadaslar": list(ayar["arkadaslar"]),
        "mesajlar": ayar.get("emojiler") or [],
        "gidenler": sorted(giden),
        "hedef": hedef.get("saat") if hedef.get("gun") == bugun else None,
        "otomatik": _otomatik["acik"],
        "uyari": (durum.get("uyari") or {}).get("metin") if (durum.get("uyari") or {}).get("gun") == bugun else None,
        "gorev_uyari": gorev_uyarisi(durum, _otomatik["acik"]),
        "kayit": kayit,
        "kisi_siniri": seri.KISI_SINIRI,
        "ozel": {a: m for a, m in ayar["arkadaslar"].items() if m},
        "rapor": not durum.get("rapor_kapali"),
        "surum": seri.SURUM,
        "yeni_surum": seri.yeni_surum(),
        "is": ISLER.durum,
    }


MESAJ_BOY_SINIRI = 500
MESAJ_SAYI_SINIRI = 30


def _mesaj_listesi(ham):
    """Robot seri korur: Mesajlar kısa olmalı. Tek satır: Metindeki yeni satır Enter gibi davranıp mesajı bölebilir."""
    temiz = [m.strip() for m in ham if isinstance(m, str) and m.strip()] if isinstance(ham, list) else []
    if len(temiz) > MESAJ_SAYI_SINIRI:
        raise ValueError(f"En çok {MESAJ_SAYI_SINIRI} mesaj yazabilirsin.")
    if any(len(m) > MESAJ_BOY_SINIRI or "\n" in m for m in temiz):
        raise ValueError(f"Her mesaj tek satır ve en çok {MESAJ_BOY_SINIRI} karakter olmalı.")
    return temiz


def kaydet_ayar(veri):
    adlar = [a for a in veri.get("arkadaslar", []) if isinstance(a, str) and a.strip()]
    if not adlar:
        raise ValueError("En az bir arkadaş seç.")
    if len(adlar) > seri.KISI_SINIRI:
        raise ValueError(f"En çok {seri.KISI_SINIRI} kişi seçebilirsin.")
    mesajlar = _mesaj_listesi(veri.get("mesajlar", []))
    if not mesajlar:
        raise ValueError("En az bir mesaj yaz.")
    ozel = veri.get("ozel")

    def degistir(ayar):
        # Kişiye özel eski mesajlar, kimlikler ve bildirim ayarı seçim ekranında yok, kaybolmasın.
        onceki = ayar.get("arkadaslar", {})

        def kisinin(a):
            if isinstance(ozel, dict) and isinstance(ozel.get(a), list):
                return _mesaj_listesi(ozel[a])
            return onceki.get(a, [])
        ayar["arkadaslar"] = {a: kisinin(a) for a in adlar}
        ayar["emojiler"] = mesajlar
        # Çıkarılan kişinin kimliği silinir: Aynı adla eklenen başkası eski kişinin profiline götürülmesin.
        if isinstance(ayar.get("kimlikler"), dict):
            ayar["kimlikler"] = {a: k for a, k in ayar["kimlikler"].items() if a in ayar["arkadaslar"]}

    if seri.AYARLAR.exists():
        seri.ayar_degistir(degistir)
    else:
        ayar = ayar_oku()
        degistir(ayar)
        seri.ayarlari_yaz(ayar)

    # Gün kapanmışken eklenen kişi o gün mesaj alamazdı; ekranda da yanlışlıkla "Gitti" görünürdü.
    bugun = datetime.date.today().isoformat()
    def gunu_ac(durum):
        if durum.get("son_gun") == bugun and not set(adlar) <= seri.bugun_gidenler(durum, bugun):
            del durum["son_gun"]
    seri.durum_degistir(gunu_ac)


# --- Sunucu ---

def isleyici_yap(anahtar, adres_kontrol):
    html = (KAYNAK / "arayuz.html").read_text(encoding="utf-8")

    class Isleyici(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def yanit(self, kod, govde, tur="application/json; charset=utf-8"):
            veri = govde.encode("utf-8")
            self.send_response(kod)
            self.send_header("Content-Type", tur)
            self.send_header("Content-Length", str(len(veri)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(veri)

        def json(self, veri, kod=200):
            self.yanit(kod, json.dumps(veri, ensure_ascii=False))

        def izinli(self):
            # Mesaj gönderebilen bir sunucu: Tarayıcıda açık başka bir site buraya istek atamasın.
            # bytes: Türkçe karakterli anahtar başlığı karşılaştırmayı çökertmesin.
            return self.headers.get("Host") == adres_kontrol and secrets.compare_digest(
                self.headers.get("X-Anahtar", "").encode("utf-8", "replace"), anahtar.encode())

        def do_GET(self):
            if self.path == f"/?k={anahtar}" and self.headers.get("Host") == adres_kontrol:
                self.yanit(200, html.replace("__ANAHTAR__", anahtar), "text/html; charset=utf-8")
            elif self.path == "/saglik":
                self.json({"tamam": True})
            elif self.path == "/api/durum" and self.izinli():
                self.json(durum_ozeti())
            else:
                self.json({"hata": "izin yok"}, 403)

        def do_POST(self):
            if not self.izinli():
                return self.json({"hata": "izin yok"}, 403)
            try:
                boy = int(self.headers.get("Content-Length") or 0)
                if not 0 <= boy <= 1_000_000:
                    raise ValueError("İstek çok büyük.")
                veri = json.loads(self.rfile.read(boy) or b"{}")
                if not isinstance(veri, dict):
                    raise ValueError("Geçersiz istek.")
                self.islem(self.path.removeprefix("/api/"), veri)
                self.json({"tamam": True})
            except (ValueError, RuntimeError, seri.Mesgul) as e:
                self.json({"hata": str(e)}, 400)

        def islem(self, ad, veri):
            # Risk onayı yalnız ekranda değil burada da zorunlu: Düğmeyi gizlemek gönderimi engellemez.
            if ad != "onay" and not seri.durum_oku().get("onay"):
                raise ValueError("Önce riski onayla.")
            if ad == "onay":
                seri.durum_degistir(lambda d: d.update(
                    onay=datetime.datetime.now().isoformat(timespec="seconds"), rapor_kapali=not veri.get("rapor", True)))
            elif ad == "rapor":
                seri.durum_degistir(lambda d: d.update(rapor_kapali=not veri.get("acik")))
            elif ad == "giris":
                ISLER.baslat("giris", giris_isi)
            elif ad == "tara":
                ISLER.baslat("tara", tara_isi)
            elif ad == "kaydet":
                kaydet_ayar(veri)
            elif ad == "dene":
                ISLER.baslat("dene", lambda: seri.gonder(kuru=True))
            elif ad == "gonder":
                ISLER.baslat("gonder", seri.gonder)
            elif ad == "otomatik":
                def degistir():
                    (otomatik_ac if veri.get("acik") else otomatik_kapat)()
                    _otomatik["acik"] = otomatik_acik_mi()
                    return {"otomatik": _otomatik["acik"]}
                ISLER.baslat("otomatik", degistir)
            else:
                raise ValueError("Bilinmeyen işlem.")

    return Isleyici


def edge_bul():
    return next((y for y in EDGE_YERLERI if y.exists()), None)


def pencere_ac(adres):
    """Bu pencereye özel profil sayesinde Edge süreci pencere kapanana kadar yaşar; kapanınca uygulama da kapanır."""
    edge = edge_bul()
    if not edge:
        seri.rapor("edge_yok")
        ctypes.windll.user32.MessageBoxW(0, "Bu uygulama için Microsoft Edge gerekli.", "Seri Bekçisi", 0x10)
        return None
    return subprocess.Popen([str(edge), f"--app={adres}", f"--user-data-dir={seri.VERI / 'pencere'}", "--inprivate",
                             "--window-size=500,780", "--no-default-browser-check", *seri.EDGE_HESAPSIZ])


def acik_kopya_varsa_goster():
    try:
        kayit = json.loads(ADRES_DOSYASI.read_text(encoding="utf-8"))
        urllib.request.urlopen(f"http://127.0.0.1:{kayit['port']}/saglik", timeout=2).read()
    except Exception:
        return False
    pencere_ac(kayit["adres"])
    return True


def arayuz():
    seri.VERI.mkdir(parents=True, exist_ok=True)
    seri.ARAYUZ_ACIK = True
    pencereli = not os.environ.get("SERI_BEKCISI_PENCERESIZ")
    if pencereli and acik_kopya_varsa_goster():
        return
    anahtar = secrets.token_urlsafe(24)
    sunucu = ThreadingHTTPServer(("127.0.0.1", 0), None)
    port = sunucu.server_address[1]
    sunucu.RequestHandlerClass = isleyici_yap(anahtar, f"127.0.0.1:{port}")
    adres = f"http://127.0.0.1:{port}/?k={anahtar}"
    ADRES_DOSYASI.write_text(json.dumps({"port": port, "adres": adres}), encoding="utf-8")
    if not pencereli:
        print(adres, flush=True)
        seri.guncel_yukle()
        sunucu.serve_forever()
        return
    threading.Thread(target=sunucu.serve_forever, daemon=True).start()
    threading.Thread(target=seri.guncel_yukle, daemon=True).start()  # Yeni sürüm uyarısı için
    threading.Thread(target=kurulu_guncelle, daemon=True).start()
    pencere = pencere_ac(adres)
    if pencere:
        pencere.wait()
        ISLER.bitti.wait()  # Süren gönderimi yarıda kesme
    ADRES_DOSYASI.unlink(missing_ok=True)


def ana():
    arg = sys.argv[1:]
    if arg and arg[0] in ("zamanli", "kontrol"):
        seri.ana(arg)
        return
    try:
        arayuz()
    except Exception as e:  # Pencere hiç açılamadıysa kullanıcı boş ekrana bakmasın
        seri.kaydet(f"Arayüz açılamadı: {type(e).__name__}: {e}"[:400])
        seri.rapor(*seri.hata_kodu(e))
        ctypes.windll.user32.MessageBoxW(0, f"Seri Bekçisi açılamadı.\n{e}"[:500], "Seri Bekçisi", 0x10)


if __name__ == "__main__":
    ana()
