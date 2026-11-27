"""TikTok seri robotu: listedeki arkadaşlara günde bir mesaj gönderir. Kurulum için README.md.

Komutlar:
  py -3 seri.py giris               Tarayıcıyı açar, sen elle giriş yaparsın, pencereyi kapatınca biter.
  py -3 seri.py incele              Mesajlar sayfasındaki sohbet adlarını listeler (ayar için).
  py -3 seri.py gonder              Bugün henüz mesaj gitmemiş herkese gönderir (gidenleri atlar).
  py -3 seri.py gonder --ad "X"     Yalnız X'e gönderir (bugün gitmiş olsa bile).
  py -3 seri.py gonder --kuru       Sohbetleri bulur ama göndermez.
  py -3 seri.py zamanli             Görev Zamanlayıcı çağırır: günün rastgele saati geçtiyse gönderir.
  py -3 seri.py zamanli --kuru      Bugünün hedef saatini gösterir, göndermez.
  py -3 seri.py kimlik              Arkadaşların değişmeyen TikTok kimliğini bir kez öğrenir (mesaj yazmaz).

Bozulursa: ekran görüntüsü hatalar/ klasörüne, ayrıntı kayit.log'a yazılır ve sana haber verilir.
"""
import argparse
import base64
import contextlib
import ctypes
import datetime
import json
import msvcrt
import os
import platform
import random
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except Exception as _hata:
    # Burada düşerse program başlamadan ölür, pyw'de hiçbir iz kalmazdı. Hata çalışma anına taşınır ve bildirilir.
    _PLAYWRIGHT_HATASI = f"{type(_hata).__name__}: {_hata}"[:200]

    def sync_playwright():
        raise Ariza("paket_eksik", f"Tarayıcı paketi yüklenemedi ({_PLAYWRIGHT_HATASI}). Kurulumu yenile.")

KLASOR = Path(__file__).resolve().parent
YEREL = Path(os.environ["LOCALAPPDATA"])
# Ürün modu: Kurulu uygulama (exe) ya da testleri. Veriler kullanıcının klasöründe durur, tarayıcı olarak Edge
# kullanılır. Geliştirici modu (py -3 seri.py) eski yerinde çalışır, böylece iki sürüm birbirine karışmaz.
_ozel_veri = os.environ.get("SERI_BEKCISI_VERI")
URUN = bool(getattr(sys, "frozen", False) or _ozel_veri)
VERI = Path(_ozel_veri) if _ozel_veri else (YEREL / "SeriBekcisi" if URUN else KLASOR)
AYARLAR = VERI / "ayarlar.json"
DURUM = VERI / "durum.json"
KAYIT = VERI / "kayit.log"
HATALAR = VERI / "hatalar"
KILIT = VERI / "robot.kilit"
# Giriş oturumu (çerezler) burada durur. Proje klasörünün ve GitHub'ın dışında kalsın.
PROFIL = VERI / "profil" if URUN else YEREL / "tiktok-seri" / "profil"
# Geliştirici kipinde isteğe bağlı yerel bildirim aracı ("send --to telegram --file <metin>" anlayan bir program)
YEREL_ARAC = Path(os.environ["SERI_BEKCISI_BILDIRIM_ARACI"]) if os.environ.get("SERI_BEKCISI_BILDIRIM_ARACI") else None
TIKTOK = os.environ.get("SERI_BEKCISI_TEST_ADRES", "https://www.tiktok.com").rstrip("/")  # Test: sahte sayfa
MESAJLAR_URL = f"{TIKTOK}/messages"
GIRIS_URL = f"{TIKTOK}/login"
KISI_SINIRI = 20  # Robot seri korur, toplu mesaj aracı değildir.
# Enter'a basıldıktan sonra mesaj doğrulanamazsa gitmiş de olabilir. Üst sınır olmazsa TikTok seçici değiştirdiğinde
# herkese saat başı yeni mesaj gider. En kötü durum: Kişi başı günde iki mesaj ve bir uyarı.
DENEME_SINIRI = 2
PROFIL_SINIRI = 2  # Bir çalışmada kimlikle en çok bu kadar profil açılır: Art arda profil TikTok'ta doğrulama tetikler (27.11).
ARDISIK_HATA_SINIRI = 3  # Üst üste bu kadar sohbet bozulursa sorun kişilerde değil sayfadadır, zorlanmaz.
# Görev Zamanlayıcı süre dolunca süreci haber vermeden öldürür. Robot bu sınırdan önce kendi durur ve bildirir.
SURE_SINIRI = 12 * 60
KONTROL_SURESI = 4 * 60  # Eski kontrol görevinin süresi 5 dakikadır
HATA_SAKLAMA_GUN = 14  # Ekran görüntüleri özel sohbet içerir, gereğinden uzun durmasın.
KAYIT_UST_SINIR = 1_000_000
GOREV_SESSIZLIK_SAAT = 24
SURUM = "0.4.1"
ISTEMCI = f"SeriBekcisi/{SURUM}"
# Sayfa değişince yeni exe beklemeden düzeltme: Bu dosya yalnız veri taşır, kod çalıştırmaz (bkz. guncel_uygula).
GUNCEL_URL = os.environ.get("SERI_BEKCISI_GUNCEL_ADRES", "https://raw.githubusercontent.com/Rimgoen/seri-bekcisi/main/guncel.json")
GUNCEL = VERI / "guncel.json"
GUNCEL_ARALIK = 6 * 3600
# Hata raporu aracısı (rapor/worker.js). Bot anahtarı onda durur, burada yok.
RAPOR_URL = os.environ.get("SERI_BEKCISI_RAPOR_ADRES", "https://seri-bekcisi-rapor.seribekcisi.workers.dev")
VARSAYILAN_SECICILER = {
    "sohbet": '[data-e2e="dm-new-conversation-item"]',
    "ad": '[data-e2e="dm-new-conversation-nickname"]',
    "baslik": '[data-e2e="dm-new-chat-nickname"]',
    "kutu": '[data-e2e="message-input-area"] [contenteditable="true"]',
    "mesaj": '[data-e2e="dm-new-message-text"]',
    "mesaj_ogesi": '[data-e2e="dm-new-chat-item"]',
    "teslim_uyarisi": '[data-e2e="dm-warning"]',
    "tanitici": '[data-e2e="chat-uniqueid"]',        # Açık sohbetin başlığındaki @kullanici_adi
    "mesaj_dugmesi": '[data-e2e="message-button"]',  # Profildeki "Mesaj": O kişinin sohbetini açar
}
S = dict(VARSAYILAN_SECICILER)
_SECICI_KALIBI = re.compile(r"""^[\w\s\-\[\]="':.#>()*,]{1,200}$""")
GIRIS_IPUCU = "Uygulamayı açıp yeniden giriş yap." if URUN else "`py -3 seri.py giris` ile yeniden giriş yapılmalı."
BAKIS_IPUCU = "Biraz sonra yeniden dene; sürerse uygulamadan yeniden giriş yap." if URUN else "`py -3 seri.py gonder --kuru --gorunur` ile bak."
DOGRULAMA_IPUCU = "Uygulamadan yeniden giriş yapıp doğrulamayı kendin geç." if URUN else "`py -3 seri.py giris` ile açıp doğrulamayı kendin geç."


EDGE_HESAPSIZ = ["--disable-sync", "--disable-features=msImplicitSignin", "--no-first-run"]


class Mesgul(Exception):
    """Robotun başka bir kopyası şu an çalışıyor."""


class Ariza(RuntimeError):
    """Kullanıcıya gösterilen metin kişi adı içerebilir; geliştiriciye yalnız `kod` gider."""

    def __init__(self, kod, metin):
        super().__init__(metin)
        self.kod = kod


@contextlib.contextmanager
def tek_calisma():
    """Zamanlı görev ile arayüzdeki düğme aynı anda çalışırsa aynı kişiye iki mesaj gidebilir ve tarayıcı
    profili kilitlenir. İşletim sistemi kilidi, program çökse bile kendiliğinden açılır."""
    KILIT.parent.mkdir(parents=True, exist_ok=True)
    f = KILIT.open("a+b")
    try:
        f.seek(0)
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise Mesgul("Robot şu an başka bir işle meşgul.") from None
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    finally:
        f.close()


@contextlib.contextmanager
def uyanik_kal():
    """Gönderim sürerken bilgisayar uykuya geçmesin: Yarıda kalan çalışma görev süresini doldurup sessizce ölür."""
    def ayarla(bayrak):
        try:
            ctypes.windll.kernel32.SetThreadExecutionState(bayrak)
        except Exception:
            pass

    ayarla(0x80000000 | 0x00000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    try:
        yield
    finally:
        ayarla(0x80000000)


def kaydet(metin):
    """Günlük yazılamıyor diye gönderim bozulmamalı: Gitmiş bir mesaj 'gitmedi' sayılırsa ikinci kez gönderilir."""
    satir = f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {metin}"
    try:
        print(satir)
        KAYIT.parent.mkdir(parents=True, exist_ok=True)
        with KAYIT.open("a", encoding="utf-8") as f:
            f.write(satir + "\n")
    except (OSError, ValueError):
        pass


def ayarlari_oku():
    # utf-8-sig: Not Defteri dosyanın başına görünmez BOM koyarsa da okunabilsin.
    try:
        ayar = json.loads(AYARLAR.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise Ariza("ayar_yok", "Ayar dosyası bulunamadı, arkadaş listesi yeniden seçilmeli.") from None
    except ValueError:
        raise Ariza("ayar_bozuk", "Ayar dosyası bozuk, okunamadı.") from None
    # El ile düzenlenince kolay bozulur: Metin verilirse `random.choice` mesajın tek harfini gönderirdi.
    kisiler = ayar.get("arkadaslar") if isinstance(ayar, dict) else None
    if not isinstance(kisiler, dict) or not all(
            isinstance(m, list) and all(isinstance(x, str) for x in m) for m in kisiler.values()):
        raise Ariza("ayar_bozuk", 'Ayar dosyasında "arkadaslar" bölümü bozuk: Her kişinin mesajları liste olmalı.')
    emojiler = ayar.get("emojiler", [])
    if not isinstance(emojiler, list) or not all(isinstance(x, str) for x in emojiler):
        raise Ariza("ayar_bozuk", 'Ayar dosyasında "emojiler" bölümü bozuk: Liste olmalı.')
    return ayar


def kimlikler(ayar):
    """Kişinin değişmeyen sayısal TikTok kimliği (ad -> kimlik). Elle bozulmuşsa yok sayılır: Kimlik yalnız bulunamayan
    kişiyi aramak içindir, bozuk olması gönderimi durdurmamalı."""
    k = ayar.get("kimlikler")
    kisiler = ayar.get("arkadaslar") or {}
    if not isinstance(k, dict):
        return {}
    # Listede olmayan kişinin kalan kaydı yok sayılır: Aynı adı alan başkası eski kişinin profiline götürülmesin.
    return {a: str(v) for a, v in k.items()
            if a in kisiler and isinstance(v, (str, int)) and str(v).isdigit()}


def ayar_degistir(degisiklik):
    """Ayar tek kilitli kapıdan değişir (arayüz ve robot aynı anda yazınca biri kaybolmasın). `degisiklik` ayarı yerinde
    değiştirir; False dönerse dosya yazılmaz."""
    with _dosya_kilidi(AYARLAR.with_name("ayar.kilit")):
        ayar = ayarlari_oku()
        sonuc = degisiklik(ayar)
        if sonuc is not False:
            ayarlari_yaz(ayar)
        return sonuc


def kimlik_kaydet(ad, kimlik):
    def ekle(ayar):
        if ad not in ayar["arkadaslar"]:
            return False
        ayar["kimlikler"] = {**kimlikler(ayar), ad: str(kimlik)}
    ayar_degistir(ekle)


def ad_degistir(eski, yeni):
    """Kişi adını değiştirince kayıt yeni ada taşınır: Mesajları, kimliği ve bugünkü kaydı onunla gider.
    Bugünkü kayıtta İKİ ad da kalır: Robot taşımanın ortasında kapansa da hangi ad okunursa okunsun 'bugün gitti' görünür,
    ikinci mesaj gitmez (kural 1). Yeni ad listede başkasına aitse taşınmaz."""
    ayar = ayarlari_oku()
    if eski not in ayar["arkadaslar"] or yeni in ayar["arkadaslar"] or not yeni.strip():
        return False

    def ekle(d):
        g = d.get("gonderilen") or {}
        if eski in g.get("adlar", []):
            g["adlar"] = sorted(set(g["adlar"]) | {yeni})
        sayi = (d.get("denemeler") or {}).get("sayi")
        if isinstance(sayi, dict) and eski in sayi:
            sayi[yeni] = max(sayi.get(yeni, 0), sayi[eski])

    durum_degistir(ekle)  # Önce durum: Ayar yeni ada geçtiğinde yeni ad zaten "gitti" listesinde

    def tasi(s):
        return {(yeni if a == eski else a): v for a, v in s.items()}

    def degistir(a):
        if eski not in a["arkadaslar"] or yeni in a["arkadaslar"]:  # Kilit beklenirken arayüz değiştirmiş olabilir
            return False
        a["arkadaslar"] = tasi(a["arkadaslar"])
        k = a.get("kimlikler")
        if isinstance(k, dict):
            k.pop(yeni, None)  # Yeni adın eski kişiden kalan kaydı taşınan kimliği ezmesin
            a["kimlikler"] = tasi(k)
        return True

    return ayar_degistir(degistir)


def _atomik_yaz(yol, metin):
    """Yazarken elektrik kesilirse eski dosya bozulmadan kalır. Başka süreç dosyayı o an okuyorsa Windows değişimi
    reddeder; bu hata gitmiş mesajı 'gitmedi' gösterip ikinci mesaja yol açmasın diye birkaç kez denenir.
    Geçici dosya adı süreç ve iş parçacığına özeldir: Arayüz ile robot aynı anda yazabilir."""
    gecici = yol.with_name(f"{yol.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    gecici.write_text(metin, encoding="utf-8")
    try:
        for kalan in range(9, -1, -1):
            try:
                os.replace(gecici, yol)
                return
            except PermissionError:
                if not kalan:
                    raise
                time.sleep(0.1)
    finally:
        gecici.unlink(missing_ok=True)


def _durum_dosyasi_oku(yol):
    for kalan in range(4, -1, -1):
        try:
            veri = json.loads(yol.read_text(encoding="utf-8"))
            return veri if isinstance(veri, dict) else None
        except FileNotFoundError:
            return None
        except PermissionError:
            if kalan:
                time.sleep(0.1)
        except ValueError:
            return None
    return None


def _durum_yedegi():
    return DURUM.with_name("durum.yedek.json")


def durum_oku():
    if not DURUM.exists():
        return {}
    durum = _durum_dosyasi_oku(DURUM)
    if durum is not None:
        return durum
    # Yedek, gidenler listesini ve kullanıcının kararlarını (rapor kapalı) kurtarır.
    yedek = _durum_dosyasi_oku(_durum_yedegi())
    kaydet("durum.json okunamadı, " + ("yedekten okundu." if yedek is not None else "boş kabul edildi."))
    return yedek if yedek is not None else {}


def durum_yaz(durum):
    metin = json.dumps(durum, ensure_ascii=False)
    _atomik_yaz(DURUM, metin)
    with contextlib.suppress(OSError):
        _atomik_yaz(_durum_yedegi(), metin)


def _durum_kilidi():
    """Oku-değiştir-yaz arasında başka süreç yazarsa (arayüz, robot) o yazım kaybolur; kaybolan kayıt ikinci mesaj demektir."""
    return _dosya_kilidi(DURUM.with_name("durum.kilit"))


@contextlib.contextmanager
def _dosya_kilidi(yol):
    yol.parent.mkdir(parents=True, exist_ok=True)
    f = yol.open("a+b")
    kilitli = False
    try:
        f.seek(0)
        for _ in range(50):
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                kilitli = True
                break
            except OSError:
                time.sleep(0.1)
        yield
    finally:
        if kilitli:
            with contextlib.suppress(OSError):
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        f.close()


def durum_degistir(degisiklik):
    with _durum_kilidi():
        durum = durum_oku()
        degisiklik(durum)
        durum_yaz(durum)
        return durum


def ayarlari_yaz(ayar):
    _atomik_yaz(AYARLAR, json.dumps(ayar, ensure_ascii=False, indent=2))


def bugun_gidenler(durum, bugun):
    kayit = durum.get("gonderilen") or {}
    return set(kayit.get("adlar", [])) if kayit.get("gun") == bugun else set()


def deneme_sayisi(durum, bugun, ad):
    kayit = durum.get("denemeler") or {}
    return kayit.get("sayi", {}).get(ad, 0) if kayit.get("gun") == bugun else 0


def deneme_yaz(bugun, ad, fark):
    def degistir(durum):
        kayit = durum.get("denemeler") or {}
        sayi = kayit.get("sayi", {}) if kayit.get("gun") == bugun else {}
        sayi[ad] = max(0, sayi.get(ad, 0) + fark)
        durum["denemeler"] = {"gun": bugun, "sayi": sayi}

    durum_degistir(degistir)


ARAYUZ_ACIK = False  # Arayüz hatayı kendi ekranında gösterir, ayrıca uyarı penceresi açmaz.


def ekran_bildirimi(metin):
    """Windows bildirimi; olmazsa uyarı penceresi. Ayrı süreçte: Pencere robotu bekletmez, kilidi tutmaz
    (eskiden uyarı kapatılana kadar robot kilitli kalıyor, sonraki saat başı çalışmaları atlanıyordu)."""
    tirnak = metin.replace("'", "''")
    xml = metin.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "''")
    betik = f"""
try {{
  $k = 'HKCU:\\Software\\Classes\\AppUserModelId\\SeriBekcisi'
  New-Item $k -Force | Out-Null
  Set-ItemProperty $k DisplayName 'Seri Bekçisi'
  [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
  [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom, ContentType = WindowsRuntime] | Out-Null
  $x = New-Object Windows.Data.Xml.Dom.XmlDocument
  $x.LoadXml('<toast scenario="reminder"><visual><binding template="ToastGeneric"><text>{xml}</text></binding></visual><actions><action content="Tamam" arguments="tamam" activationType="system"/></actions></toast>')
  [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('SeriBekcisi').Show([Windows.UI.Notifications.ToastNotification]::new($x))
}} catch {{
  Add-Type -AssemblyName PresentationFramework
  [System.Windows.MessageBox]::Show('{tirnak}', 'Seri Bekçisi') | Out-Null
}}"""
    kod = base64.b64encode(betik.encode("utf-16-le")).decode()
    subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", kod],
                     creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def telegram(metin, onemli=True):
    """Sana haber verir. Sıra: ayarlar.json'daki Telegram botu, yerel bildirim aracı (geliştirici kipi: ayarlardaki
    `bildirim_betigi`, yoksa SERI_BEKCISI_BILDIRIM_ARACI), ekranda uyarı penceresi.

    `onemli=False` günlük başarı mesajı içindir: Telegram yoksa pencere açıp rahatsız etmez, log'a yazar.
    """
    try:
        # Ayar dosyası bozuksa asıl haber verilecek şey budur: Yerel araç yine denenir.
        tum = ayarlari_oku()
    except Exception:
        tum = {}
    ayar = tum.get("telegram") or {}
    # Yol koda gömülmez: Geliştiricinin klasörleri depoya girmesin (kural 8). Ürün kipinde hiç kullanılmaz.
    betik = None if URUN else tum.get("bildirim_betigi")
    try:
        if ayar.get("bot_token") and ayar.get("chat_id"):
            veri = urllib.parse.urlencode({"chat_id": ayar["chat_id"], "text": metin}).encode()
            urllib.request.urlopen(f"https://api.telegram.org/bot{ayar['bot_token']}/sendMessage", veri, timeout=30).read()
            return
        if isinstance(betik, str) and Path(betik).is_file():
            komut = [sys.executable, betik]
        elif YEREL_ARAC and YEREL_ARAC.exists():
            komut = [str(YEREL_ARAC)]
        else:
            komut = None
        if komut:
            with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
                f.write(metin)
            try:
                r = subprocess.run(komut + ["send", "--to", "telegram", "--file", f.name],
                                   timeout=60, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                   creationflags=subprocess.CREATE_NO_WINDOW)
            finally:
                # Metin arkadaş adı içerir, geçici klasörde birikmesin.
                with contextlib.suppress(OSError):
                    os.unlink(f.name)
            if r.returncode == 0:
                return
            kaydet(f"Yerel bildirim aracı gönderemedi (kod {r.returncode}): {(r.stderr or r.stdout).strip()[:300]}")
    except Exception as e:
        # Hata metni bot anahtarını içerebilir, log'a yalnız türünü yaz
        kaydet(f"Bildirim gönderilemedi: {type(e).__name__}")
    kaydet(f"Bildirim: {metin}")
    if onemli and not ARAYUZ_ACIK:  # Hiçbir kanal yoksa sorun sessiz kalmasın
        ekran_bildirimi(metin)


def uyar_bir_kez(metin):
    """Robot saat başı yeniden denediği için aynı sorun günde bir kez bildirilir; sorun değişirse yine bildirilir."""
    durum = durum_oku()
    bugun = datetime.date.today().isoformat()
    if durum.get("uyari") == {"gun": bugun, "metin": metin}:
        kaydet(f"Aynı uyarı bugün verildi, tekrarlanmadı: {metin}")
        return
    durum_degistir(lambda d: d.update(uyari={"gun": bugun, "metin": metin}))
    telegram(metin)


def hata_kodu(e):
    """Rapor için güvenli özet: Hata metni kişi adı içerebilir, o yüzden yalnız tür ve bizim işlevimizin adı."""
    if isinstance(e, Ariza):
        return e.kod, ""
    islev = ""
    for kare in traceback.extract_tb(e.__traceback__):
        if Path(kare.filename).name in ("seri.py", "uygulama.py"):
            islev = kare.name
    return "beklenmeyen", re.sub(r"[^\w.@]", "", f"{type(e).__name__}@{islev}")[:80]


def rapor(kod, ayrinti=""):
    """Geliştiriciye anonim hata raporu: kod, sürüm, Windows sürümü, rastgele kurulum kimliği.
    Arkadaş adı, mesaj, ekran görüntüsü, kayıt dosyası GİTMEZ. Aynı hata günde bir kez. Rapor hatası işi durdurmaz.
    Onay kaydı yoksa gitmez: Durum dosyası bozulup "rapor kapalı" kararı kaybolursa rıza da varsayılmaz."""
    if not (URUN and RAPOR_URL):
        return
    try:
        durum = durum_oku()
        if durum.get("rapor_kapali") or not durum.get("onay"):
            return
        bugun = datetime.date.today().isoformat()
        gun = durum.get("rapor_gunu") or {}
        giden = gun.get("kodlar", []) if gun.get("gun") == bugun else []
        anahtar = f"{kod}:{ayrinti}"
        if anahtar in giden:
            return
        kimlik = durum.get("kurulum") or secrets.token_hex(4)
        veri = json.dumps({"kod": kod, "ayrinti": ayrinti, "surum": SURUM, "windows": platform.release(), "kurulum": kimlik})
        # Kendi adımız şart: Cloudflare Python'un varsayılan istemci adını 1010 hatasıyla reddediyor (denendi).
        istek = urllib.request.Request(RAPOR_URL, veri.encode(), {"Content-Type": "application/json", "User-Agent": ISTEMCI})
        urllib.request.urlopen(istek, timeout=8).read()

        def isle(d):
            d["kurulum"] = kimlik
            d["rapor_gunu"] = {"gun": bugun, "kodlar": giden + [anahtar]}

        durum_degistir(isle)
        kaydet(f"Hata raporu gönderildi: {anahtar}")
    except Exception as e:
        kaydet(f"Hata raporu gönderilemedi: {type(e).__name__}")


def nabiz(bugun, ayar):
    """Bilgisayar kapalıyken robot da uyarı da çalışmaz. Çözüm dışarıda: Aracı o gece bu sinyali görmezse haber verir.
    Yalnız ayarlar.json'da `nabiz` varsa (kişisel kurulum) çalışır; sinyalde yalnız tarih gider."""
    nb = ayar.get("nabiz") or {}
    adres, anahtar = nb.get("adres"), nb.get("anahtar")
    if not (isinstance(adres, str) and adres.startswith("https://") and anahtar):
        return
    try:
        istek = urllib.request.Request(adres.rstrip("/") + "/nabiz", json.dumps({"gun": bugun}).encode(), {
            "Content-Type": "application/json", "User-Agent": ISTEMCI, "X-Nabiz": str(anahtar)})
        urllib.request.urlopen(istek, timeout=8).read()
    except Exception as e:
        kaydet(f"Nabız gönderilemedi: {type(e).__name__}")


def guncel_uygula(veri):
    """Uzaktan gelen seçiciler yalnız CSS metni olabilir; kalıba uymayan dosya bütünüyle yok sayılır."""
    s = (veri.get("seciciler") or {}) if isinstance(veri, dict) else None
    if not isinstance(s, dict) or not set(s) <= set(VARSAYILAN_SECICILER):
        return False
    # `>>` Playwright'ın zincirleme motorudur, CSS değildir.
    if not all(isinstance(d, str) and _SECICI_KALIBI.match(d) and ">>" not in d for d in s.values()):
        return False
    S.clear()
    S.update({**VARSAYILAN_SECICILER, **s})
    return True


def guncel_oku():
    try:
        veri = json.loads(GUNCEL.read_text(encoding="utf-8"))
        return veri if isinstance(veri, dict) else {}
    except (OSError, ValueError):
        return {}


def guncel_yukle():
    """Önce önbellek; süresi geçtiyse indir. İnternet ya da dosya sorunu gönderimi asla durdurmaz."""
    if not URUN:
        return
    onbellek = guncel_oku()
    guncel_uygula(onbellek)
    try:
        if GUNCEL.exists() and time.time() - GUNCEL.stat().st_mtime < GUNCEL_ARALIK:
            return
        with urllib.request.urlopen(urllib.request.Request(GUNCEL_URL, headers={"User-Agent": ISTEMCI}), timeout=8) as r:
            veri = json.loads(r.read(100_000))
        if guncel_uygula(veri):
            _atomik_yaz(GUNCEL, json.dumps(veri, ensure_ascii=False))
    except Exception as e:
        kaydet(f"Güncelleme bilgisi alınamadı: {type(e).__name__}")


def surum_sayfasi_mi(adres):
    """Düz ön ek kontrolü yetmez: `.../releases/../../../saldirgan/depo` da aynı metinle başlar."""
    if not isinstance(adres, str):
        return False
    p = urllib.parse.urlsplit(adres)
    return (p.scheme == "https" and p.netloc == "github.com" and ".." not in p.path and "%" not in p.path
            and (p.path == "/Rimgoen/seri-bekcisi/releases" or p.path.startswith("/Rimgoen/seri-bekcisi/releases/")))


def yeni_surum():
    veri = guncel_oku()
    son, adres = veri.get("son_surum"), veri.get("indirme")
    try:
        yeni = tuple(map(int, son.split("."))) > tuple(map(int, SURUM.split(".")))
    except (AttributeError, ValueError):
        return None
    # Bağlantı yalnız kendi sürüm sayfamıza gidebilir: Dosya ele geçirilse bile sahte indirmeye yönlendiremez.
    if yeni and surum_sayfasi_mi(adres):
        return {"surum": son, "adres": adres}
    return None


def gunluk_bakim():
    """Eski ekran görüntüleri özel sohbet içerir, kayıt dosyası sınırsız büyümesin. Hatası işi durdurmaz."""
    try:
        if HATALAR.exists():
            esik = time.time() - HATA_SAKLAMA_GUN * 86400
            for dosya in HATALAR.glob("*.png"):
                if dosya.stat().st_mtime < esik:
                    dosya.unlink()
        if KAYIT.exists() and KAYIT.stat().st_size > KAYIT_UST_SINIR:
            os.replace(KAYIT, KAYIT.with_name(KAYIT.name + ".1"))
    except OSError as e:
        kaydet(f"Bakım yapılamadı: {type(e).__name__}")


def tarayici(p, gorunur=True):
    PROFIL.mkdir(parents=True, exist_ok=True)
    # Edge her Windows'ta var, ayrıca tarayıcı indirilmez. Ama yeni profilde Windows'taki Microsoft hesabıyla kendiliğinden
    # oturum açar: TikTok oturumu kişinin hesabına eşitlenmesin diye kapatılır.
    secenek = {"channel": "msedge", "args": EDGE_HESAPSIZ} if URUN else {}
    ctx = p.chromium.launch_persistent_context(
        str(PROFIL), headless=not gorunur, viewport={"width": 1280, "height": 860}, locale="tr-TR", **secenek)
    # Varsayılan 30 sn: Her adım bunu beklerse çalışma görev süresini aşar ve haber vermeden öldürülür.
    ctx.set_default_timeout(15000)
    ctx.set_default_navigation_timeout(45000)
    return ctx


def kapat(ctx):
    """Kapanış hatası asıl sonucu örtmesin."""
    with contextlib.suppress(Exception):
        ctx.close()


def girildi_mi(ctx):
    # Yalnız TikTok'un çerezi: Başka bir sitenin aynı adlı çerezi girişi tamamlanmış göstermesin.
    return any(c["name"] == "sessionid" and c["value"] for c in ctx.cookies(TIKTOK))


def giris(sure=600):
    """Giriş olunca pencere kendiliğinden kapanır; kullanıcı erken kapatırsa da o ana kadarki sonuç döner."""
    with tek_calisma(), sync_playwright() as p:
        ctx = tarayici(p)
        sayfa = ctx.pages[0] if ctx.pages else ctx.new_page()
        sayfa.goto(GIRIS_URL)
        print("Tarayıcıda TikTok'a giriş yap.")
        tamam = False
        for _ in range(sure):
            try:
                if sayfa.is_closed():
                    break
                tamam = girildi_mi(ctx)
                if tamam:
                    sayfa.wait_for_timeout(1500)  # Sayfa oturumu diske yazsın
                    break
                sayfa.wait_for_timeout(1000)
            except Exception:
                break  # Pencere kapatılmış
        kapat(ctx)
    return tamam


_dolan_sayfa = None  # Adların dolmasını bekleme, sayfa yüklendikten sonra bir kez uzun sürer.


def mesajlar_sayfasi(ctx):
    global _dolan_sayfa
    _dolan_sayfa = None
    sayfa = ctx.pages[0] if ctx.pages else ctx.new_page()
    try:
        sayfa.goto(MESAJLAR_URL, wait_until="domcontentloaded")
    except Exception as e:
        if "net::ERR_" in str(e):  # Sorun TikTok'ta değil bağlantıda; yanıltıcı "bozuldu" demesin
            raise Ariza("internet_yok", "İnternet bağlantısı yok ya da TikTok'a ulaşılamıyor.") from None
        raise
    sayfa.wait_for_timeout(6000)
    if "login" in sayfa.url:
        raise Ariza("giris_dustu", f"Giriş düşmüş. {GIRIS_IPUCU}")
    return sayfa


def sohbet_ogeleri(sayfa):
    return sayfa.locator(S["sohbet"])


def sohbet_adi(oge):
    return oge.locator(S["ad"]).inner_text().strip()


def dogrulama_var(sayfa):
    """TikTok robot doğrulaması: Otomatik geçilmez, zorlanmaz; kullanıcıya bırakılır."""
    try:
        return sayfa.locator('[id*="captcha" i]:visible, [class*="captcha" i]:visible').count() > 0
    except Exception:
        return False


def liste_hazir(sayfa):
    """Liste hiç gelmediyse her kişi için 'bulunamadı' demek yanıltır: Sorun kişilerde değil, sayfada."""
    try:
        sohbet_ogeleri(sayfa).first.wait_for(state="visible", timeout=20000)
        return
    except Exception:
        pass
    # Bu ayrım yalnız liste gelmeyince yapılır: Çerez adı değişirse çalışan robot bozulmasın.
    try:
        oturum = girildi_mi(sayfa.context)
    except Exception:
        oturum = True
    if not oturum:
        raise Ariza("giris_dustu", f"Giriş düşmüş. {GIRIS_IPUCU}")
    if dogrulama_var(sayfa):
        raise Ariza("dogrulama", f"TikTok doğrulama istiyor. {DOGRULAMA_IPUCU}")
    raise Ariza("liste_yuklenmedi", "Sohbet listesi yüklenmedi: Doğrulama ekranı çıkmış ya da TikTok sayfası değişmiş olabilir. "
                + BAKIS_IPUCU)


def sayfa_hazirla(ctx):
    """Uzaktan gelen seçici hatalıysa gömülü seçicilerle bir kez daha dener: Yanlış güncelleme herkesi durdurmasın."""
    sayfa = mesajlar_sayfasi(ctx)
    try:
        liste_hazir(sayfa)
    except Ariza as e:
        if e.kod != "liste_yuklenmedi" or S == VARSAYILAN_SECICILER:
            raise
        kaydet("Uzak seçiciler listeyi bulamadı, gömülü seçicilerle deneniyor.")
        S.clear()
        S.update(VARSAYILAN_SECICILER)
        liste_hazir(sayfa)
    return sayfa


def ekran_al(sayfa, etiket):
    """Tanılama için; başarısız olursa gönderimi durdurmamalı. Takma adlarda dosya adına yasak karakter olabilir."""
    try:
        HATALAR.mkdir(exist_ok=True)
        ad = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", etiket)
        sayfa.screenshot(path=str(HATALAR / f"{ad}.png"))
    except Exception as e:
        kaydet(f"Ekran görüntüsü alınamadı: {type(e).__name__}")


def incele(ad=None):
    with tek_calisma(), sync_playwright() as p:
        ctx = tarayici(p)
        try:
            sayfa = mesajlar_sayfasi(ctx)
            ogeler = sohbet_ogeleri(sayfa)
            print(f"{ogeler.count()} sohbet bulundu:")
            for i in range(ogeler.count()):
                print(" -", sohbet_adi(ogeler.nth(i)))
            (KLASOR / "incele.html").write_text(sayfa.content(), encoding="utf-8")
            if ad:
                # Sohbeti yalnız açar, bir şey yazmaz; mesaj kutusunun yapısını görmek için.
                sohbeti_ac(sayfa, ad)
                (KLASOR / "incele-sohbet.html").write_text(sayfa.content(), encoding="utf-8")
        finally:
            kapat(ctx)


def adlar_dolsun(sayfa):
    """Liste önce adsız (yalnız son mesaj) gelir, adlar sonradan dolar; hemen bakınca bulunamayabilir (10-27).
    Uzun bekleme sayfa başına bir kezdir: Silinmiş hesabın adı hiç dolmaz, her kişide 20 sn yanmasın."""
    global _dolan_sayfa
    sure = 2000 if _dolan_sayfa is sayfa else 20000
    _dolan_sayfa = sayfa
    try:
        sayfa.wait_for_function("""secici => {
            const n = [...document.querySelectorAll(secici)];
            return n.length > 0 && n.every(e => e.innerText.trim());
        }""", arg=S["ad"], timeout=sure)
    except Exception:
        pass  # Bazı adlar hiç gelmese de elde olanlarla devam edilir


def listeyi_kaydir(sayfa, oge_konumu="last"):
    ogeler = sohbet_ogeleri(sayfa)
    if ogeler.count():
        getattr(ogeler, oge_konumu).evaluate("e => e.scrollIntoView({block: 'nearest'})")
        sayfa.wait_for_timeout(1200)


def sohbetleri_tara(ust_sinir=300):
    """Arayüzdeki seçim listesi için sohbet adlarını toplar. Liste kaydırdıkça yüklenebildiği için aşağı iner."""
    guncel_yukle()
    with tek_calisma(), sync_playwright() as p:
        ctx = tarayici(p, False)
        try:
            sayfa = sayfa_hazirla(ctx)
            adlar_dolsun(sayfa)
            adlar, yeni_yok = [], 0
            while yeni_yok < 3 and len(adlar) < ust_sinir:
                once = len(adlar)
                ogeler = sohbet_ogeleri(sayfa)
                for i in range(ogeler.count()):
                    try:
                        ad = ogeler.nth(i).locator(S["ad"]).inner_text(timeout=2000).strip()
                    except Exception:
                        continue
                    if ad and ad not in adlar:
                        adlar.append(ad)
                listeyi_kaydir(sayfa)
                yeni_yok = yeni_yok + 1 if len(adlar) == once else 0
            return adlar
        finally:
            kapat(ctx)


def _ad_ozu(ad):
    """Yalnız harf ve rakam, küçük harf: 'ayse🌀' ile 'ayse' aynı öze iner. 'ü' ile 'u' inmez."""
    return "".join(c for c in unicodedata.normalize("NFKC", ad).casefold() if c.isalnum())


def benzer_adlar(ad, adlar):
    """Kişi adını değiştirmiş olabilir (27.11: emojiyi sildi). YALNIZ ipucu içindir: Bu eşleşmeyle gönderilmez,
    kullanıcıya söylenir; listeyi o günceller (kural 2: şüphede gönderme)."""
    oz = _ad_ozu(ad)
    if not oz:
        return []
    return sorted({a for a in adlar if a != ad and _ad_ozu(a) == oz})


def profil_coz(html):
    """Profil sayfasının gömülü verisinden kimlik, @ad ve görünen ad. Biçim beklenmedikse None: Tahminle devam edilmez."""
    m = re.search(r'<script[^>]*id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', html, re.S)
    try:
        k = json.loads(m.group(1))["__DEFAULT_SCOPE__"]["webapp.user-detail"]["userInfo"]["user"]
        kimlik, tanitici, ad = str(k["id"]), k["uniqueId"], k["nickname"]
    except (AttributeError, ValueError, KeyError, TypeError):
        return None
    if not (kimlik.isdigit() and isinstance(tanitici, str) and tanitici and isinstance(ad, str) and ad.strip()):
        return None
    return {"id": kimlik, "tanitici": tanitici, "ad": ad.strip()}


def profil_sorgula(sayfa, anahtar):
    """anahtar: Sayısal kimlik ya da @ad (başında @ olmadan). tiktok.com/@<kimlik> kişinin güncel profiline yönlenir."""
    global _dolan_sayfa
    _dolan_sayfa = None  # Sayfa değişiyor: Sohbet listesine dönünce adlar yeniden beklensin
    sayfa.goto(f"{TIKTOK}/@{urllib.parse.quote(str(anahtar))}", wait_until="domcontentloaded")
    sayfa.wait_for_timeout(5000)
    if dogrulama_var(sayfa):
        raise Ariza("dogrulama", f"TikTok doğrulama istiyor. {DOGRULAMA_IPUCU}")
    profil = profil_coz(sayfa.content())
    if not profil:
        raise Ariza("profil_okunamadi", "Kişinin profili okunamadı.")
    return profil


def acik_tanitici(sayfa):
    try:
        return sayfa.locator(S["tanitici"]).first.inner_text(timeout=2000).strip().lstrip("@")
    except Exception:
        return ""


def kimlikle_ac(ctx, kimlik):
    """Görünen adını değiştiren kişiyi değişmeyen kimliğiyle bulur ve sohbetini profildeki "Mesaj" ile açar.
    Tahmin yok (kural 2): Profilin kimliği kayıttakiyle, açılan sohbetin @adı profilinkiyle aynı değilse gönderilmez."""
    sayfa = ctx.pages[0] if ctx.pages else ctx.new_page()
    profil = profil_sorgula(sayfa, kimlik)
    if profil["id"] != str(kimlik):
        raise Ariza("kimlik_uyusmuyor", "Kayıtlı kimlik başka bir profile çıktı. Gönderilmedi.")
    dugme = sayfa.locator(S["mesaj_dugmesi"]).first
    try:
        dugme.wait_for(state="visible", timeout=10000)
    except Exception:
        raise Ariza("mesaj_dugmesi_yok", f"'{profil['ad']}' profilinde mesaj düğmesi yok.") from None
    dugme.click()
    tanitici = ""
    for _ in range(10):
        sayfa.wait_for_timeout(1000)
        tanitici = acik_tanitici(sayfa)
        if tanitici and tanitici.casefold() == profil["tanitici"].casefold():
            sayfa.wait_for_timeout(1000)
            return sayfa, profil
    raise Ariza("baslik_uyusmuyor", f"Açılan sohbet '@{tanitici}', beklenen '@{profil['tanitici']}'. Gönderilmedi.")


def sohbeti_ac(sayfa, ad):
    ogeler = sohbet_ogeleri(sayfa)
    # Ad birebir eşleşmeli: Kısa adlar başka adların içinde de geçebilir.
    tam_ad = re.compile(rf"^\s*{re.escape(ad)}\s*$")
    eslesen = ogeler.filter(has=sayfa.locator(S["ad"], has_text=tam_ad))
    oge = eslesen.first
    adlar_dolsun(sayfa)
    # Görünmüyorsa önce aşağı, sonra yukarı kaydırarak ara: Kalabalık hesapta kişi listenin dışında kalabilir.
    for konum in ["last"] * 15 + ["first"] * 15:
        if oge.count():
            break
        listeyi_kaydir(sayfa, konum)
    try:
        oge.wait_for(state="visible", timeout=3000)
    except Exception:
        try:
            gorunen = [a.strip() for a in sayfa.locator(S["ad"]).all_inner_texts()]
        except Exception:
            gorunen = []
        benzer = benzer_adlar(ad, gorunen)
        ipucu = ""
        if benzer:
            ipucu = (f" Listede {', '.join(repr(b) for b in benzer)} var; kişi adını değiştirmiş olabilir."
                     " Doğruysa arkadaş listesinde adı güncelle.")
        hata = Ariza("sohbet_yok", f"'{ad}' adlı sohbet listede bulunamadı.{ipucu}")
        hata.benzer = benzer
        raise hata from None
    # Takma ad eşsiz değildir: Aynı adlı iki sohbet varsa "ilkine yaz" yanlış kişiye yazmak demektir.
    if eslesen.count() > 1:
        raise Ariza("ad_cift", f"'{ad}' adıyla birden çok sohbet var. Yanlış kişiye yazmamak için gönderilmedi.")
    oge.click()
    # Yanlış kişiye yazmamak için açılan sohbetin başlığını kontrol et. Yavaş bağlantıda başlık geç değişir.
    baslik = ""
    for _ in range(10):
        sayfa.wait_for_timeout(1000)
        try:
            baslik = sayfa.locator(S["baslik"]).inner_text(timeout=2000).split("\n")[0].strip()
        except Exception:
            continue
        if baslik == ad:
            sayfa.wait_for_timeout(1000)
            return
    raise Ariza("baslik_uyusmuyor", f"Açılan sohbet '{baslik}', beklenen '{ad}'. Gönderilmedi.")


def _kutu_metni(kutu):
    try:
        return kutu.inner_text(timeout=2000).strip()
    except Exception:
        return ""


def _kutuyu_temizle(sayfa, kutu):
    with contextlib.suppress(Exception):
        kutu.click()
        sayfa.keyboard.press("Control+A")
        sayfa.keyboard.press("Delete")


def _mesaj_gorundu(mesajlar, onceki, emoji, kutu_bos):
    """Yeni öge varsa metni yenilerin içinde aranır: Karşı taraf o an yazarsa son mesaj bizimki olmayabilir.
    Uzun sohbette liste sabit sayıda öge tutabilir; o zaman sayı artmaz, kutunun boşalması ve son öge birlikte aranır."""
    sayi = mesajlar.count()
    if sayi > onceki:
        for i in range(max(onceki, sayi - 5), sayi):
            with contextlib.suppress(Exception):
                if emoji in mesajlar.nth(i).inner_text(timeout=2000):
                    return True
    elif sayi and kutu_bos:
        with contextlib.suppress(Exception):
            return emoji in mesajlar.last.inner_text(timeout=2000)
    return False


def _teslim_uyarisi_var(sayfa):
    """Her mesajın yanında boş bir uyarı alanı vardır (gerçek sayfada görüldü). Doluysa TikTok mesajı reddetmiş olabilir;
    mesaj sohbette görünse de seri sayılmaz."""
    try:
        ogeler = sayfa.locator(S["mesaj_ogesi"])
        return ogeler.count() > 0 and ogeler.last.locator(S["teslim_uyarisi"]).evaluate_all(
            "n => n.some(e => e.children.length > 0 || e.innerText.trim())")
    except Exception:
        return False


def emoji_gonder(sayfa, emoji):
    """Emoji ya da kısa metin gönderir; isim eski, içerik ikisi de olabilir."""
    mesajlar = sayfa.locator(S["mesaj"])
    onceki = mesajlar.count()
    kutu = sayfa.locator(S["kutu"]).first
    kutu.click()
    if _kutu_metni(kutu):  # Yarım kalmış taslak mesaja karışmasın
        _kutuyu_temizle(sayfa, kutu)
    # İnsan gibi: biraz bekle, yaz, biraz bekle, Enter.
    sayfa.wait_for_timeout(random.randint(700, 1800))
    sayfa.keyboard.insert_text(emoji)
    sayfa.wait_for_timeout(random.randint(500, 1200))
    sayfa.keyboard.press("Enter")
    # Gönderildi demeden önce mesajın sohbette belirdiğini gör. Sabit 3 sn yavaş bağlantıda gitmiş mesajı "gitmedi" sayıyordu.
    bitis = time.monotonic() + 15
    while True:
        sayfa.wait_for_timeout(500)
        kalan = _kutu_metni(kutu)
        if _mesaj_gorundu(mesajlar, onceki, emoji, not kalan):
            sayfa.wait_for_timeout(1500)  # Ret uyarısı mesajdan sonra belirir
            if _teslim_uyarisi_var(sayfa):
                raise Ariza("teslim_uyarisi", "Mesajın yanında TikTok uyarısı var, gitmemiş olabilir.")
            return
        if time.monotonic() >= bitis:
            break
    if kalan and emoji in kalan:
        # Metin hâlâ kutuda: Kesinlikle gitmedi. Taslak olarak kalmasın.
        _kutuyu_temizle(sayfa, kutu)
        raise Ariza("gonderilemedi", "Mesaj kutudan çıkmadı, gönderilemedi.")
    raise Ariza("mesaj_gorunmedi", "Emoji yazıldı ama sohbette görünmedi.")


def gonder(*a, **k):
    guncel_yukle()
    gunluk_bakim()
    with tek_calisma(), uyanik_kal():
        return _gonder(*a, **k)


def _gonder(tek_ad=None, kuru=False, gorunur=False, sabit_mesaj=None, sure=None):
    """Günlük kayıt kişi bazlıdır: Yarım kalan ya da kısmen başarısız gönderim tekrar çalışınca yalnız kalanlara gider.

    sabit_mesaj verilirse herkese o metin gider (tek seferlik duyuru); günlük kayda dokunmaz.
    """
    ayar = ayarlari_oku()
    bugun = datetime.date.today().isoformat()
    durum = durum_oku()
    gunluk = not kuru and not sabit_mesaj  # Deneme ve duyuru seri sayılmaz
    if not tek_ad and gunluk and durum.get("son_gun") == bugun:
        kaydet("Bugün zaten gönderildi, atlanıyor.")
        return {"basarili": [], "basarisiz": []}
    if not ayar["arkadaslar"]:
        raise Ariza("ayar_bozuk", "Listede hiç arkadaş yok.")  # Yoksa "0/0 gitti ✅" der, sorun görünmezdi
    if URUN and len(ayar["arkadaslar"]) > KISI_SINIRI:
        raise RuntimeError(f"En çok {KISI_SINIRI} kişi seçilebilir. Bu robot toplu mesaj için değildir.")

    giden = bugun_gidenler(durum, bugun) if gunluk else set()
    if tek_ad:
        adlar = [tek_ad]  # Elle verilen ad: Bugün gitmiş olsa bile gönderir
    else:
        adlar = [ad for ad in ayar["arkadaslar"] if ad not in giden]
        random.shuffle(adlar)
    sinirli = gunluk and not tek_ad  # Elle verilen tek ad sınırı aşar: Kişi bilerek istiyor
    # Sınıra gelmiş kişi yeniden denenmez: Mesaj gitmiş olabilir, saat başı yeni mesaj spam olur.
    kilitli = [ad for ad in adlar if sinirli and deneme_sayisi(durum, bugun, ad) >= DENEME_SINIRI]
    adlar = [ad for ad in adlar if ad not in kilitli]
    basarili, basarisiz, atlanan = [], [], []
    ipuclari = []  # Adı değişmiş olabilecek kişiler: Bildirimde nedeniyle söylenir
    degisen = []  # Kimlikle bulunup kaydı yeni ada taşınanlar
    profil_hakki = PROFIL_SINIRI
    sistem_hatasi = False

    if adlar:
        with sync_playwright() as p:
            ctx = tarayici(p, gorunur)
            try:
                try:
                    sayfa = sayfa_hazirla(ctx)
                except Exception as e:
                    if ctx.pages:
                        ekran_al(ctx.pages[0], f"{bugun}-giris")
                    kaydet(f"HATA: {e}")
                    rapor(*hata_kodu(e))
                    # Sabah interneti yoksa alarm gereksiz: Saat başı denenir, akşam kontrolü yine söyler.
                    if getattr(e, "kod", "") != "internet_yok" or ARAYUZ_ACIK or datetime.datetime.now().hour >= 20:
                        uyar_bir_kez(f"TikTok seri robotu çalışmadı: {e}\nYeniden denenecek.")
                    raise SystemExit(str(e)) from None  # Çıkış kodu 1; arayüz metni kullanıcıya gösterir

                basla, ardisik = time.monotonic(), 0
                for sira, ad in enumerate(adlar):
                    if time.monotonic() - basla > (sure or SURE_SINIRI):
                        atlanan = adlar[sira:]
                        kaydet(f"Süre sınırı doldu, {len(atlanan)} kişi sonraki çalışmaya kaldı.")
                        break
                    sorgu = None
                    try:
                        try:
                            sohbeti_ac(sayfa, ad)
                        except Ariza as e:
                            kimlik = kimlikler(ayar).get(ad)
                            # Kuru denemede TikTok'ta profil açılmaz; çalışma başına en çok 2 profil (doğrulama riski)
                            if e.kod != "sohbet_yok" or not kimlik or kuru or profil_hakki <= 0:
                                raise
                            profil_hakki -= 1
                            # 27.11: Bulunamayan kişi kimliğiyle sorgulanır; yalnız adı değiştiyse ona gider.
                            kaydet(f"'{ad}' listede yok, kimliğiyle aranıyor.")
                            sayfa, sorgu = kimlikle_ac(ctx, kimlik)
                        if not kuru:
                            ozel = ayar["arkadaslar"].get(ad) or ayar["emojiler"]
                            # Enter'dan ÖNCE yazılır: Robot tam o anda ölse bile sınır çalışır.
                            if sinirli:
                                deneme_yaz(bugun, ad, 1)
                            try:
                                emoji_gonder(sayfa, sabit_mesaj or random.choice(ozel))
                            except Ariza as e:
                                if e.kod == "gonderilemedi" and sinirli:  # Kesin gitmedi, hak yanmasın
                                    deneme_yaz(bugun, ad, -1)
                                raise
                    except Exception as e:
                        basarisiz.append(ad)
                        ekran_al(sayfa, f"{bugun}-{ad}")
                        kaydet(f"HATA ({ad}): {e}")
                        rapor(*hata_kodu(e))
                        if getattr(e, "benzer", None) and str(e) not in ipuclari:
                            ipuclari.append(str(e))
                        ardisik = ardisik if getattr(e, "kod", "") == "sohbet_yok" else ardisik + 1
                        # Doğrulama ekranı ya da üst üste hata: Sürdürmek hesabı daha çok riske atar.
                        if dogrulama_var(sayfa):
                            sistem_hatasi = f"TikTok doğrulama istiyor. {DOGRULAMA_IPUCU}"
                        elif ardisik >= ARDISIK_HATA_SINIRI:
                            sistem_hatasi = "Üst üste hata alındı, bu çalışma durduruldu."
                        if sistem_hatasi:
                            atlanan = adlar[sira + 1:]
                            break
                        if getattr(e, "kod", "") != "sohbet_yok":
                            try:  # Bozuk kalan sayfa sıradakileri de düşürmesin
                                sayfa = mesajlar_sayfasi(ctx)
                            except Exception:
                                sistem_hatasi = "Sayfa yeniden açılamadı, bu çalışma durduruldu."
                                atlanan = adlar[sira + 1:]
                                break
                        time.sleep(random.uniform(4, 12))
                        continue
                    # Buradan sonrası gönderim değil kayıttır: Hatası kişiyi "gitmedi" saymamalı, yoksa ikinci mesaj gider.
                    ardisik = 0
                    basarili.append(ad)
                    kaydet(f"{'(kuru) bulundu' if kuru else 'gönderildi'}: {ad}")
                    if gunluk:  # Her kişiden hemen sonra: Robot burada ölse bile gidenlere ikinci mesaj gitmez
                        giden.add(ad)
                        adlar_son = sorted(giden)
                        try:
                            durum_degistir(lambda d: d.update(gonderilen={"gun": bugun, "adlar": adlar_son}))
                        except OSError as e:
                            kaydet(f"Durum yazılamadı: {type(e).__name__}")
                    if sorgu:
                        if not kuru and sorgu["ad"] != ad:
                            try:
                                if ad_degistir(ad, sorgu["ad"]):
                                    giden.add(sorgu["ad"])  # Yalnız taşındıysa: Yoksa yeni ad başkasıdır, o "gitti" sayılmaz
                                    degisen.append(f"{ad} → {sorgu['ad']}")
                                    kaydet(f"Ad değişti, listede güncellendi: {ad} → {sorgu['ad']}")
                                else:
                                    kaydet(f"'{ad}' artık '{sorgu['ad']}' ama bu ad listede var; kayıt taşınmadı.")
                            except Exception as e:
                                kaydet(f"Ad güncellenemedi ({ad}): {type(e).__name__}")
                        try:  # Profil yolundan sonra sıradakiler için sohbet listesine dön
                            sayfa = mesajlar_sayfasi(ctx)
                        except Exception:
                            sistem_hatasi = "Sayfa yeniden açılamadı, bu çalışma durduruldu."
                            atlanan = adlar[sira + 1:]
                            break
                    time.sleep(random.uniform(4, 12))
            finally:
                kapat(ctx)

    eksik = [ad for ad in ayar["arkadaslar"] if ad not in giden]
    if gunluk and not eksik:
        def bitir(d):
            d["son_gun"] = bugun
            d.pop("uyari", None)  # Düzelen sorunun uyarısı ekranda kalmasın

        durum_degistir(bitir)
        nabiz(bugun, ayar)
    parcalar = []
    if basarisiz:
        parcalar.append("TikTok seri robotu şu sohbetlere gönderemedi: " + ", ".join(basarisiz))
        parcalar.extend(ipuclari)
    if kilitli:
        parcalar.append(f"Şu kişilere {DENEME_SINIRI} kez denendi, doğrulanamadı, bugün yeniden denenmeyecek. "
                        "Mesaj gitmiş olabilir, telefondan bak: " + ", ".join(kilitli))
    if atlanan:
        parcalar.append("Sıraya gelmeyenler: " + ", ".join(atlanan))
    if sistem_hatasi:
        parcalar.append(str(sistem_hatasi))
    bilgi = f"Adını değiştiren bulundu, listede güncellendi: {', '.join(degisen)}" if degisen else ""
    if parcalar and bilgi:
        parcalar.append(bilgi)
    if parcalar:
        if basarisiz or atlanan:
            parcalar.append(f"Yeniden denenecek. Ayrıntı: {KAYIT}")
        uyar_bir_kez("\n".join(parcalar))
    elif sabit_mesaj:
        telegram(f"TikTok seri robotu: duyuru mesajı gitti ({len(basarili)}/{len(adlar)}) ✅", onemli=False)
    elif not tek_ad and not kuru:
        toplam = len(ayar["arkadaslar"])
        telegram(f"TikTok seri robotu: bugünün mesajları gitti ({toplam - len(eksik)}/{toplam}) ✅"
                 + (f"\n{bilgi}" if bilgi else ""), onemli=False)
    return {"basarili": basarili, "basarisiz": basarisiz + kilitli + atlanan}


def kacan_gun_uyarisi(durum, bugun):
    """Dünün sonucu kimseye söylenmeden kalmasın: 23:30 kontrolü bilgisayar kapalıysa çalışamaz, sabah sessiz kalırdı."""
    son = durum.get("son_gun")
    dun = (datetime.date.fromisoformat(bugun) - datetime.timedelta(days=1)).isoformat()
    if not son or son >= dun or durum.get("kacan_bildirim") == bugun:
        return
    durum_degistir(lambda d: d.update(kacan_bildirim=bugun))
    telegram(f"⚠️ TikTok seri robotu dün ({dun}) gönderimi tamamlayamadı, seriler kopmuş olabilir. Son tam gönderim: {son}.")


def zamanli(kuru=False):
    """Rastgele saati Windows değil robot seçer. Görev saat başı, oturum açılınca ve uykudan uyanınca
    çalışır; robot günün hedef saatini (en geç 21:00) bir kez seçip durum.json'a yazar. Hedef geçtiyse
    gönderir: Bilgisayar o saatte uyuyorsa uyanınca gönderim yapılır. Gece 12 geçtiyse o gün geri gelmez.
    En geç saat 21:00: Başarısız olursa gece 12'den önce yeniden denemeye vakit kalsın."""
    durum = durum_oku()
    simdi = datetime.datetime.now()
    bugun = simdi.date().isoformat()
    if not kuru:
        durum = durum_degistir(lambda d: d.update(son_calisma=simdi.isoformat(timespec="seconds")))
    if durum.get("son_gun") == bugun:
        return
    if not kuru:
        kacan_gun_uyarisi(durum, bugun)
    hedef = durum.get("hedef") or {}
    if hedef.get("gun") != bugun:
        bas = max(simdi, simdi.replace(hour=8, minute=0, second=0, microsecond=0))
        son = simdi.replace(hour=21, minute=0, second=0, microsecond=0)
        an = bas + (son - bas) * random.random() if bas < son else simdi
        hedef = {"gun": bugun, "saat": f"{an:%H:%M}"}
        if not kuru:
            durum_degistir(lambda d: d.update(hedef=hedef))
    if kuru:
        print(f"Bugünün hedef saati: {hedef['saat']}")
        return
    if f"{simdi:%H:%M}" >= hedef["saat"]:
        try:
            gonder()
        except Mesgul:
            kaydet("Robot başka bir işle meşgul, bu saat atlandı.")


def kontrol():
    """23:30 kontrolü: Bugün gönderim tamamlanmadıysa son kez dener, yine eksikse uyarır. Bilgisayar 23:30'da uyuyorsa
    görev uyanınca çalışır; gece yarısından sonra çalışırsa yeni gün için yanlış alarm vermesin diye sabah saatlerinde susar."""
    if datetime.datetime.now().hour < 20:
        return
    durum = durum_oku()
    bugun = datetime.date.today().isoformat()
    if durum.get("son_gun") == bugun:
        return
    kaydet("Kontrol: bugün gönderim tamamlanmamış, son kez deneniyor.")
    try:
        gonder(sure=KONTROL_SURESI)
    except Mesgul:  # Çalışan robot kendi sonucunu bildirecek
        kaydet("Kontrol: Robot zaten çalışıyor, sonucu o bildirecek.")
        return
    except SystemExit:
        pass  # Sebebi bildirildi; aşağıdaki son uyarı yine gider
    durum = durum_oku()
    if durum.get("son_gun") == bugun:
        return
    giden = bugun_gidenler(durum, bugun)
    eksik = [ad for ad in ayarlari_oku()["arkadaslar"] if ad not in giden]
    kim = f"Şunlara gitmedi: {', '.join(eksik)}. " if giden else ""
    kaydet(f"Kontrol: bugün gönderim tamamlanmadı, uyarı gönderildi. Eksik: {', '.join(eksik)}")
    telegram(f"⚠️ TikTok seri robotu bugün henüz göndermedi. {kim}Gece 12'ye kadar elle yazmazsan seriler bozulabilir.")


def dogrulamayi_bekle(sayfa, sure=300):
    """Doğrulamayı KULLANICI geçer (27.11); robot yalnız bekler. Yalnız kullanıcı pencerenin başındayken kullanılır:
    Zamanlanmış gönderimde kimse yoktur, orada robot durup haber verir."""
    kaydet("Doğrulama çıktı: Açık pencerede doğrulamayı kendin geç, bekliyorum.")
    print("TikTok doğrulama istiyor: Açık pencerede bulmacayı kendin çöz. 5 dakika bekliyorum...", flush=True)
    bitis = time.monotonic() + sure
    while time.monotonic() < bitis:
        sayfa.wait_for_timeout(2000)
        if not dogrulama_var(sayfa):
            sayfa.wait_for_timeout(3000)
            return True
    return False


def kimlikleri_ogren(gorunur=False):
    """Listedeki kişilerin değişmeyen kimliğini bir kez öğrenir (27.11). Mesaj YAZMAZ: Sohbeti açar, başlıktaki @adı
    okur, profilinden kimliği alır. Profildeki ad listedekiyle tutmazsa kaydetmez. Doğrulama çıkarsa durur."""
    with tek_calisma(), uyanik_kal(), sync_playwright() as p:
        ayar = ayarlari_oku()
        var = kimlikler(ayar)
        eksik = [a for a in ayar["arkadaslar"] if a not in var]
        sonuc = {"bulunan": {}, "sorunlu": {}}
        if not eksik:
            kaydet("Kimlik: Herkesin kimliği zaten kayıtlı.")
            return sonuc
        ctx = tarayici(p, gorunur)
        try:
            sayfa = sayfa_hazirla(ctx)
            for sira, ad in enumerate(eksik):
                try:
                    sohbeti_ac(sayfa, ad)
                    tanitici = acik_tanitici(sayfa)
                    if not tanitici:
                        raise Ariza("tanitici_yok", "Sohbet başlığında @ad okunamadı.")
                    time.sleep(random.uniform(2, 5))
                    try:
                        profil = profil_sorgula(sayfa, tanitici)
                    except Ariza as e:
                        # Kullanıcı başındaysa doğrulamayı o geçer, aynı kişi bir kez daha sorgulanır
                        if e.kod != "dogrulama" or not gorunur or not dogrulamayi_bekle(sayfa):
                            raise
                        profil = profil_sorgula(sayfa, tanitici)
                    if profil["tanitici"].casefold() != tanitici.casefold() or profil["ad"] != ad.strip():
                        raise Ariza("kimlik_uyusmuyor",
                                    f"Profil '{profil['ad']}' (@{profil['tanitici']}), beklenen '{ad}'. Kaydedilmedi.")
                    kimlik_kaydet(ad, profil["id"])
                    sonuc["bulunan"][ad] = profil["id"]
                    kaydet(f"Kimlik öğrenildi: {ad}")
                except Exception as e:
                    sonuc["sorunlu"][ad] = str(e)
                    kaydet(f"Kimlik öğrenilemedi ({ad}): {e}")
                    if dogrulama_var(sayfa) or getattr(e, "kod", "") == "dogrulama":
                        for kalan in eksik[sira + 1:]:
                            sonuc["sorunlu"][kalan] = "Doğrulama çıktı, denenmedi."
                        break
                if sira + 1 < len(eksik):
                    sayfa = mesajlar_sayfasi(ctx)
                    time.sleep(random.uniform(5, 12))  # Art arda profil ziyareti TikTok'a bot gibi görünmesin
        finally:
            kapat(ctx)
        return sonuc


def calistir(a):
    if a.komut == "giris":
        giris()
    elif a.komut == "incele":
        incele(a.ad)
    elif a.komut == "kontrol":
        kontrol()
    elif a.komut == "zamanli":
        zamanli(a.kuru)
    elif a.komut == "kimlik":
        sonuc = kimlikleri_ogren(a.gorunur)
        for ad in sonuc["bulunan"]:
            print(f"✓ {ad}")
        for ad, neden in sonuc["sorunlu"].items():
            print(f"✗ {ad}: {neden}")
    else:
        gonder(a.ad, a.kuru, a.gorunur, a.mesaj)


def ana(argumanlar=None):
    # Konsol cp1254 olunca emojili adlar print'te çöküyordu; pyw'de stdout yok.
    if sys.stdout:
        sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("komut", choices=["giris", "incele", "gonder", "zamanli", "kontrol", "kimlik"])
    ap.add_argument("--ad")
    ap.add_argument("--kuru", action="store_true")
    ap.add_argument("--mesaj", help="Herkese bu metni bir kez gönder (duyuru)")
    ap.add_argument("--gorunur", action="store_true", help="Tarayıcıyı ekranda göster")
    a = ap.parse_args(argumanlar)
    try:
        calistir(a)
    except Mesgul as e:  # Arıza değil, bildirim gerekmez
        kaydet(str(e))
        sys.exit(1)
    except Exception as e:
        # pyw'de hata ekranı yok: Bozuk ayar ya da eksik paket burada yakalanmazsa robot sessizce ölür.
        ozet = f"{type(e).__name__}: {e}"[:300]
        kaydet(f"BEKLENMEYEN HATA ({a.komut}): {ozet}")
        rapor(*hata_kodu(e))
        try:
            uyar_bir_kez(f"TikTok seri robotu bozuldu ({a.komut}): {ozet}")
        except Exception:  # Durum dosyası yazılamıyorsa bile haber verilmeli
            telegram(f"TikTok seri robotu bozuldu ({a.komut}): {ozet}")
        sys.exit(1)


if __name__ == "__main__":
    ana()
