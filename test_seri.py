"""Gönderim mantığının testleri. TikTok'a bağlanmaz, tarayıcı açmaz, mesaj göndermez.

Çalıştırma: py -3 -m unittest test_seri
"""
import contextlib
import datetime
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

# Testler playwright kurulu olmadan da çalışsın.
sync_api = types.ModuleType("playwright.sync_api")
sync_api.sync_playwright = None
sys.modules.setdefault("playwright", types.ModuleType("playwright"))
sys.modules.setdefault("playwright.sync_api", sync_api)

import seri  # noqa: E402

ORJINAL_TELEGRAM = seri.telegram
GERCEK_UYKU = time.sleep  # Taban sınıf sleep'i sahteler; kilit beklemesi gerçek uyku ister
BUGUN = datetime.date.today().isoformat()
DUN = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()


class Sahte:
    pass


class Taban(unittest.TestCase):
    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.addCleanup(self.gecici.cleanup)
        k = Path(self.gecici.name)
        self.ayar_yolu, self.durum_yolu = k / "ayarlar.json", k / "durum.json"
        self.ayar_yolu.write_text(json.dumps({
            "arkadaslar": {"A": ["selam"], "B": [], "C": ["hey"]}, "emojiler": ["🔥"]}), encoding="utf-8")

        self.acilan, self.bildirim, self.hatali = [], [], set()
        self.sayfa = Sahte()
        self.sayfa.screenshot = mock.Mock()
        self.ctx = Sahte()
        self.ctx.pages = [self.sayfa]
        self.ctx.close = mock.Mock()

        def sohbeti_ac(_sayfa, ad):
            if ad in self.hatali:
                raise RuntimeError(f"'{ad}' bulunamadı")

        @contextlib.contextmanager
        def sync_playwright():
            yield object()

        for ad, deger in {
            "AYARLAR": self.ayar_yolu, "DURUM": self.durum_yolu, "KAYIT": k / "kayit.log", "HATALAR": k / "hatalar",
            "KILIT": k / "robot.kilit",
            "sync_playwright": sync_playwright, "tarayici": lambda p, g=False: self.ctx,
            "mesajlar_sayfasi": lambda ctx: self.sayfa, "liste_hazir": lambda s: None,
            "sohbeti_ac": sohbeti_ac, "emoji_gonder": lambda s, m: self.acilan.append(m),
            "telegram": lambda metin, onemli=True: self.bildirim.append(metin),
        }.items():
            yama = mock.patch.object(seri, ad, deger)
            yama.start()
            self.addCleanup(yama.stop)
        yama = mock.patch.object(seri.time, "sleep")
        yama.start()
        self.addCleanup(yama.stop)
        cikti = mock.patch("builtins.print")
        cikti.start()
        self.addCleanup(cikti.stop)

    def durum(self):
        return json.loads(self.durum_yolu.read_text(encoding="utf-8"))

    def sayac(self, ad):
        kayit = (Path(self.gecici.name) / "kayit.log").read_text(encoding="utf-8")
        return kayit.count(f"gönderildi: {ad}\n")


class Gonderim(Taban):
    def test_hepsi_gidince_gun_kapanir_ve_tekrar_gitmez(self):
        seri.gonder()
        seri.gonder()
        self.assertEqual(self.durum()["son_gun"], BUGUN)
        self.assertEqual(len(self.acilan), 3)

    def test_basarisiz_kisi_yeniden_denenir_gidenlere_ikinci_mesaj_gitmez(self):
        # 2026-10-27: Biri başarısız olunca gün kapanıyordu, o kişi hiç yeniden denenmiyordu.
        self.hatali = {"B"}
        seri.gonder()
        self.assertNotIn("son_gun", self.durum())
        self.assertEqual(sorted(self.durum()["gonderilen"]["adlar"]), ["A", "C"])
        self.hatali = set()
        seri.gonder()
        self.assertEqual(self.durum()["son_gun"], BUGUN)
        for ad, sayi in (("A", 1), ("B", 1), ("C", 1)):
            self.assertEqual(self.sayac(ad), sayi, ad)

    def test_yarida_olurse_gidenlere_ikinci_mesaj_gitmez(self):
        # 2026-10-26: Yarım kalan çalışma tekrar başlayınca aynı kişiye iki mesaj gitmişti.
        cagri = []

        def ikincide_ol(_s, m):
            cagri.append(m)
            if len(cagri) == 2:
                raise KeyboardInterrupt

        with mock.patch.object(seri, "emoji_gonder", ikincide_ol):
            with self.assertRaises(KeyboardInterrupt):
                seri.gonder()
        self.assertEqual(len(self.durum()["gonderilen"]["adlar"]), 1)
        seri.gonder()
        self.assertEqual(len(self.acilan), 2)
        self.assertEqual(self.durum()["son_gun"], BUGUN)

    def test_ayni_hata_gunde_bir_kez_bildirilir_degisirse_yine(self):
        self.hatali = {"B"}
        seri.gonder()
        seri.gonder()
        self.assertEqual(len(self.bildirim), 1)
        self.hatali = {"B", "C"}
        self.durum_yolu.write_text(json.dumps({**self.durum(), "gonderilen": {"gun": BUGUN, "adlar": ["A"]}}), encoding="utf-8")
        seri.gonder()
        self.assertEqual(len(self.bildirim), 2)

    def test_dunun_kaydi_bugunu_etkilemez(self):
        self.durum_yolu.write_text(json.dumps({"son_gun": DUN, "gonderilen": {"gun": DUN, "adlar": ["A", "B", "C"]}}), encoding="utf-8")
        seri.gonder()
        self.assertEqual(len(self.acilan), 3)

    def test_eski_bicimdeki_durum_okunur_hedef_kaybolmaz(self):
        self.durum_yolu.write_text(json.dumps({"son_gun": DUN, "hedef": {"gun": BUGUN, "saat": "00:00"}}), encoding="utf-8")
        seri.gonder()
        self.assertEqual(self.durum()["hedef"]["saat"], "00:00")

    def test_tek_ad_kayda_gecer_gunluk_calisma_ona_tekrar_yazmaz(self):
        seri.gonder(tek_ad="B")
        seri.gonder()
        self.assertEqual(self.sayac("B"), 1)
        self.assertEqual(len(self.acilan), 3)

    def test_kuru_ve_duyuru_seri_sayilmaz(self):
        seri.gonder(kuru=True)
        self.assertEqual(self.acilan, [])
        self.assertFalse(self.durum_yolu.exists())
        seri.gonder(sabit_mesaj="duyuru")
        self.assertEqual(self.acilan, ["duyuru"] * 3)
        self.assertFalse(self.durum_yolu.exists())

    def test_ekran_goruntusu_hatasi_siradakileri_durdurmaz(self):
        self.sayfa.screenshot.side_effect = OSError("dosya adı geçersiz")
        self.ayar_yolu.write_text(json.dumps({"arkadaslar": {"a|b?": [], "C": []}, "emojiler": ["🔥"]}), encoding="utf-8")
        self.hatali = {"a|b?"}
        seri.gonder()
        self.assertEqual(self.sayac("C"), 1)
        self.assertEqual(len(self.bildirim), 1)

    def test_ekran_adinda_yasak_karakter_temizlenir(self):
        seri.ekran_al(self.sayfa, 'a|b?c:"d')
        yol = self.sayfa.screenshot.call_args.kwargs["path"]
        self.assertTrue(yol.endswith("a_b_c__d.png"), yol)

    def test_liste_gelmezse_tek_uyari_kisilere_gecilmez(self):
        def yuklenmedi(_s):
            raise RuntimeError("Sohbet listesi yüklenmedi")

        with mock.patch.object(seri, "liste_hazir", yuklenmedi):
            for _ in range(2):
                with self.assertRaises(SystemExit):
                    seri.gonder()
        self.assertEqual(self.acilan, [])
        self.assertEqual(len(self.bildirim), 1)


class Urun(Taban):
    def test_ayni_anda_ikinci_calisma_mesaj_gondermez(self):
        with seri.tek_calisma():
            with self.assertRaises(seri.Mesgul):
                seri.gonder()
        self.assertEqual(self.acilan, [])
        seri.gonder()  # Kilit açılınca normal çalışır
        self.assertEqual(len(self.acilan), 3)

    def test_zamanli_mesgulken_uyari_vermeden_gecer(self):
        self.durum_yolu.write_text(json.dumps({"hedef": {"gun": BUGUN, "saat": "00:00"}}), encoding="utf-8")
        with seri.tek_calisma():
            seri.zamanli()
        self.assertEqual((self.acilan, self.bildirim), ([], []))

    def test_urun_modunda_kisi_siniri(self):
        self.ayar_yolu.write_text(json.dumps({"arkadaslar": {str(i): [] for i in range(seri.KISI_SINIRI + 1)}, "emojiler": ["🔥"]}), encoding="utf-8")
        with mock.patch.object(seri, "URUN", True):
            with self.assertRaises(RuntimeError):
                seri.gonder()
        self.assertEqual(self.acilan, [])

    def test_sonuc_doner(self):
        self.hatali = {"B"}
        sonuc = seri.gonder()
        self.assertEqual(sonuc["basarisiz"], ["B"])
        self.assertEqual(sorted(sonuc["basarili"]), ["A", "C"])


class Rapor(Taban):
    def gonderilen(self, *hatali):
        giden = []

        def urlopen(istek, timeout=None):
            self.assertEqual(istek.get_header("User-agent"), seri.ISTEMCI)  # Yoksa Cloudflare 1010 ile reddeder
            giden.append(json.loads(istek.data))
            return mock.Mock(read=lambda: b"")

        self.hatali = set(hatali)
        if not self.durum_yolu.exists():  # Onay yoksa rapor gitmez (ayrı test)
            self.durum_yolu.write_text(json.dumps({"onay": "2026-01-01"}), encoding="utf-8")
        with mock.patch.object(seri, "URUN", True), mock.patch.object(seri, "RAPOR_URL", "https://x"), \
                mock.patch.object(seri, "guncel_yukle", lambda: None), \
                mock.patch.object(seri.urllib.request, "urlopen", urlopen):
            seri.gonder()
        return giden

    def test_rapor_kisi_adi_ve_metin_tasimaz(self):
        def yok(_s, ad):
            raise seri.Ariza("sohbet_yok", f"'{ad}' adlı sohbet bulunamadı")

        with mock.patch.object(seri, "sohbeti_ac", yok):
            giden = self.gonderilen()
        self.assertEqual(len(giden), 1)  # 3 kişi başarısız, aynı kod tek rapor
        self.assertEqual(set(giden[0]), {"kod", "ayrinti", "surum", "windows", "kurulum"})
        self.assertEqual(giden[0]["kod"], "sohbet_yok")
        self.assertEqual(giden[0]["ayrinti"], "")

    def test_beklenmeyen_hatada_metin_degil_tur_gider(self):
        def patla(_s, _ad):
            raise ValueError("gizli kişi adı Ali")

        with mock.patch.object(seri, "sohbeti_ac", patla):
            giden = self.gonderilen()
        self.assertEqual(giden[0]["kod"], "beklenmeyen")
        self.assertNotIn("Ali", json.dumps(giden[0]))
        self.assertTrue(giden[0]["ayrinti"].startswith("ValueError@"))

    def test_kapaliysa_gitmez(self):
        self.durum_yolu.write_text(json.dumps({"onay": "x", "rapor_kapali": True}), encoding="utf-8")
        self.assertEqual(self.gonderilen("A"), [])

    def test_onay_kaydi_yoksa_gitmez(self):
        # Durum dosyası bozulup "rapor kapalı" kararı kaybolursa rıza varsayılmamalı.
        self.durum_yolu.write_text(json.dumps({"son_gun": DUN}), encoding="utf-8")
        self.assertEqual(self.gonderilen("A"), [])

    def test_ayni_gun_tekrarlanmaz(self):
        self.assertEqual(len(self.gonderilen("A")), 1)
        self.assertEqual(len(self.gonderilen("A")), 0)

    def test_rapor_hatasi_gonderimi_durdurmaz(self):
        self.hatali = {"A"}
        with mock.patch.object(seri, "URUN", True), mock.patch.object(seri, "RAPOR_URL", "https://x"), \
                mock.patch.object(seri, "guncel_yukle", lambda: None), \
                mock.patch.object(seri.urllib.request, "urlopen", side_effect=OSError):
            seri.gonder()
        self.assertEqual(len(self.acilan), 2)


class Guncelleme(unittest.TestCase):
    def tearDown(self):
        seri.S.clear()
        seri.S.update(seri.VARSAYILAN_SECICILER)

    def test_gecerli_secici_uygulanir(self):
        self.assertTrue(seri.guncel_uygula({"seciciler": {"sohbet": '[data-e2e="yeni"]'}}))
        self.assertEqual(seri.S["sohbet"], '[data-e2e="yeni"]')
        self.assertEqual(seri.S["ad"], seri.VARSAYILAN_SECICILER["ad"])

    def test_gecersiz_dosya_hicbir_seyi_degistirmez(self):
        for kotu in ("<script>", "a;alert(1)", "x" * 300, 5):
            self.assertFalse(seri.guncel_uygula({"seciciler": {"sohbet": '[a="b"]', "ad": kotu}}), kotu)
        self.assertFalse(seri.guncel_uygula({"seciciler": {"bilinmeyen": "a"}}))
        self.assertEqual(seri.S, seri.VARSAYILAN_SECICILER)

    def test_yeni_surum_yalniz_kendi_sayfamiza_baglanir(self):
        for adres, beklenen in (("https://github.com/Rimgoen/seri-bekcisi/releases/latest", True), ("https://kotu.site/x.exe", False)):
            with mock.patch.object(seri, "guncel_oku", lambda: {"son_surum": "99.0.0", "indirme": adres}):
                self.assertEqual(bool(seri.yeni_surum()), beklenen)
        with mock.patch.object(seri, "guncel_oku", lambda: {"son_surum": seri.SURUM, "indirme": "https://github.com/Rimgoen/seri-bekcisi/releases"}):
            self.assertIsNone(seri.yeni_surum())

    def test_surum_baglantisi_yol_oyunuyla_asilamaz(self):
        taban = "https://github.com/Rimgoen/seri-bekcisi/releases"
        for adres in (taban + "/../../../saldirgan/depo/releases/download/x.exe", taban + "-sahte/x", taban + "/%2e%2e/x",
                      "http://github.com/Rimgoen/seri-bekcisi/releases", "https://github.com.kotu.site/Rimgoen/seri-bekcisi/releases", None):
            self.assertFalse(seri.surum_sayfasi_mi(adres), adres)
        self.assertTrue(seri.surum_sayfasi_mi(taban + "/latest"))

    def test_zincir_secici_reddedilir(self):
        self.assertFalse(seri.guncel_uygula({"seciciler": {"sohbet": "a >> b"}}))

    def test_liste_bicimli_guncel_dosyasi_gonderimi_dusurmez(self):
        self.assertFalse(seri.guncel_uygula([]))
        with tempfile.TemporaryDirectory() as k, mock.patch.object(seri, "GUNCEL", Path(k) / "g.json"):
            seri.GUNCEL.write_text("[]", encoding="utf-8")
            self.assertEqual(seri.guncel_oku(), {})


class Saglamlik(Taban):
    def test_bom_li_ayar_okunur(self):
        self.ayar_yolu.write_text('{"arkadaslar": {"A": []}, "emojiler": ["🔥"]}', encoding="utf-8-sig")
        seri.gonder()
        self.assertEqual(len(self.acilan), 1)

    def test_bozuk_durum_seriyi_durdurmaz(self):
        self.durum_yolu.write_text("{bozuk", encoding="utf-8")
        seri.gonder()
        self.assertEqual(len(self.acilan), 3)

    def test_bozuk_ayar_sessiz_kalmaz(self):
        # Görev pyw ile çalışır, hata ekranı yoktur: Yakalanmazsa robot sessizce ölür.
        self.ayar_yolu.write_text("{bozuk", encoding="utf-8")
        with self.assertRaises(SystemExit):
            seri.ana(["gonder"])
        self.assertEqual(len(self.bildirim), 1)
        self.assertIn("bozuldu", self.bildirim[0])


class DenemeSiniri(Taban):
    """TikTok seçici değiştirirse mesaj gider ama görünmez: Her saat herkese yeni mesaj gidiyordu."""

    def dogrulanamadi(self, _s, m):
        self.acilan.append(m)
        raise seri.Ariza("mesaj_gorunmedi", "görünmedi")

    def test_dogrulanamayan_mesaj_gunde_iki_kezden_fazla_gitmez(self):
        with mock.patch.object(seri, "emoji_gonder", self.dogrulanamadi):
            for _ in range(5):
                seri.gonder()
        self.assertEqual(len(self.acilan), 3 * seri.DENEME_SINIRI)
        self.assertIn("telefondan bak", self.bildirim[-1])
        self.assertNotIn("son_gun", self.durum())

    def test_deneme_enterdan_once_yazilir_robot_olse_de_sayilir(self):
        def ol(_s, _m):
            self.assertEqual(self.durum()["denemeler"]["sayi"], {next(iter(self.durum()["denemeler"]["sayi"])): 1})
            raise KeyboardInterrupt

        with mock.patch.object(seri, "emoji_gonder", ol), self.assertRaises(KeyboardInterrupt):
            seri.gonder()

    def test_kesin_gitmediyse_hak_yanmaz(self):
        def kaldi(_s, _m):
            raise seri.Ariza("gonderilemedi", "kutuda kaldı")

        with mock.patch.object(seri, "emoji_gonder", kaldi):
            for _ in range(5):
                seri.gonder()
        seri.gonder()
        self.assertEqual(len(self.acilan), 3)
        self.assertEqual(self.durum()["son_gun"], BUGUN)

    def test_ertesi_gun_hak_yenilenir(self):
        self.durum_yolu.write_text(json.dumps({"denemeler": {"gun": DUN, "sayi": {"A": 2, "B": 2, "C": 2}}}), encoding="utf-8")
        seri.gonder()
        self.assertEqual(len(self.acilan), 3)

    def test_elle_verilen_ad_siniri_asar(self):
        self.durum_yolu.write_text(json.dumps({"denemeler": {"gun": BUGUN, "sayi": {"A": 2}}}), encoding="utf-8")
        seri.gonder(tek_ad="A")
        self.assertEqual(len(self.acilan), 1)

    def test_kayit_hatasi_mesaji_gitmedi_saydirmaz(self):
        # Mesaj gitti ama durum yazılamadı: Kişi "başarısız" sayılıp sıradakilerle ikinci kez denenmemeli.
        gercek, sayac = seri.durum_degistir, []

        def bozuk(d):
            sayac.append(1)
            if len(sayac) == 2:  # 1: Deneme kaydı, 2: Gönderildi kaydı
                raise PermissionError("kilitli")
            return gercek(d)

        with mock.patch.object(seri, "durum_degistir", bozuk):
            sonuc = seri.gonder()
        self.assertEqual(len(sonuc["basarili"]), 3)
        self.assertEqual(sonuc["basarisiz"], [])


class SistemHatasi(Taban):
    def test_ust_uste_hatada_calisma_durur(self):
        def patla(_s, m):
            self.acilan.append(m)
            raise RuntimeError("sayfa bozuk")

        self.ayar_yolu.write_text(json.dumps({"arkadaslar": {str(i): [] for i in range(8)}, "emojiler": ["🔥"]}), encoding="utf-8")
        with mock.patch.object(seri, "emoji_gonder", patla):
            sonuc = seri.gonder()
        self.assertEqual(len(self.acilan), seri.ARDISIK_HATA_SINIRI)
        self.assertEqual(len(sonuc["basarisiz"]), 8)

    def test_bulunamayan_kisi_calismayi_durdurmaz(self):
        self.hatali = {"A", "B"}
        self.ayar_yolu.write_text(json.dumps({"arkadaslar": {"A": [], "B": [], "C": [], "D": []}, "emojiler": ["🔥"]}), encoding="utf-8")
        with mock.patch.object(seri, "sohbeti_ac", side_effect=lambda _s, ad: (_ for _ in ()).throw(seri.Ariza("sohbet_yok", "yok")) if ad in self.hatali else None):
            seri.gonder()
        self.assertEqual(len(self.acilan), 2)

    def test_sure_dolunca_kendi_durur_ve_haber_verir(self):
        saat = iter(range(0, 100000, 1000))
        with mock.patch.object(seri.time, "monotonic", lambda: next(saat)):
            sonuc = seri.gonder()
        self.assertTrue(sonuc["basarisiz"])
        self.assertIn("Sıraya gelmeyenler", self.bildirim[-1])

    def test_sayfa_acilamazsa_tarayici_kapanir(self):
        def acilamadi(_c):
            raise seri.Ariza("giris_dustu", "Giriş düşmüş")

        self.ctx.pages = []  # Eskiden ctx.pages[0] burada IndexError verip tarayıcıyı açık bırakıyordu
        with mock.patch.object(seri, "mesajlar_sayfasi", acilamadi), self.assertRaises(SystemExit):
            seri.gonder()
        self.ctx.close.assert_called()
        self.assertIn("Giriş düşmüş", self.bildirim[0])

    def test_internet_yoksa_sabah_alarm_yok_aksam_var(self):
        def yok(_c):
            raise seri.Ariza("internet_yok", "İnternet yok")

        for saat, beklenen in ((9, 0), (21, 1)):
            an = datetime.datetime.now().replace(hour=saat)
            ns = types.SimpleNamespace(datetime=types.SimpleNamespace(now=lambda: an), date=datetime.date)
            with mock.patch.object(seri, "mesajlar_sayfasi", yok), mock.patch.object(seri, "datetime", ns), self.assertRaises(SystemExit):
                seri.gonder()
            self.assertEqual(len(self.bildirim), beklenen, saat)

    def test_bos_liste_basari_gibi_gorunmez(self):
        self.ayar_yolu.write_text(json.dumps({"arkadaslar": {}, "emojiler": ["🔥"]}), encoding="utf-8")
        with self.assertRaises(seri.Ariza):
            seri.gonder()
        self.assertEqual(self.bildirim, [])

    def test_duzelince_uyari_silinir(self):
        self.hatali = {"B"}
        seri.gonder()
        self.assertIn("uyari", self.durum())
        self.hatali = set()
        seri.gonder()
        self.assertNotIn("uyari", self.durum())

    def test_hepsi_gitmisken_tarayici_acilmaz_gun_kapanir(self):
        self.durum_yolu.write_text(json.dumps({"gonderilen": {"gun": BUGUN, "adlar": ["A", "B", "C"]}}), encoding="utf-8")
        with mock.patch.object(seri, "tarayici", side_effect=AssertionError("açılmamalı")):
            seri.gonder()
        self.assertEqual(self.durum()["son_gun"], BUGUN)


class DurumDosyasi(Taban):
    def test_bozuk_durumda_yedek_gidenleri_kurtarir(self):
        seri.durum_degistir(lambda d: d.update(gonderilen={"gun": BUGUN, "adlar": ["A", "B", "C"]}, rapor_kapali=True))
        self.durum_yolu.write_text("{bozuk", encoding="utf-8")
        seri.gonder()
        self.assertEqual(self.acilan, [])
        self.assertTrue(self.durum()["rapor_kapali"])

    def test_json_nesne_degilse_bos_kabul_edilir(self):
        self.durum_yolu.write_text("[1,2]", encoding="utf-8")
        self.assertEqual(seri.durum_oku(), {})

    def test_dosya_kilitliyse_yazma_yeniden_denenir(self):
        gercek, sayac = os.replace, []

        def bir_kez_kilitli(a, b):
            sayac.append(1)
            if len(sayac) == 1:
                raise PermissionError("okunuyor")
            return gercek(a, b)

        with mock.patch.object(seri.os, "replace", bir_kez_kilitli):
            seri.durum_yaz({"x": 1})
        self.assertEqual(self.durum(), {"x": 1})

    def test_iki_is_parcacigi_birbirinin_yazimini_ezmez(self):
        def yaz(i):
            seri.durum_degistir(lambda d: d.update({f"k{i}": i}))

        with mock.patch.object(seri.time, "sleep", GERCEK_UYKU):
            konular = [threading.Thread(target=yaz, args=(i,)) for i in range(20)]
            for k in konular:
                k.start()
            for k in konular:
                k.join()
        self.assertEqual(len(self.durum()), 20)

    def test_gecici_dosya_kalmaz(self):
        seri.durum_yaz({"x": 1})
        self.assertEqual(list(Path(self.gecici.name).glob("*.tmp")), [])


class Ayarlar(Taban):
    def test_metin_verilen_kisi_mesajin_harfini_gondermez(self):
        self.ayar_yolu.write_text(json.dumps({"arkadaslar": {"A": "selam"}, "emojiler": ["🔥"]}), encoding="utf-8")
        with self.assertRaises(seri.Ariza):
            seri.ayarlari_oku()

    def test_eksik_dosya_anlasilir_hata(self):
        self.ayar_yolu.unlink()
        with self.assertRaises(seri.Ariza) as e:
            seri.ayarlari_oku()
        self.assertEqual(e.exception.kod, "ayar_yok")

    def test_bozuk_ayarda_arac_yine_denenir(self):
        # Eskiden ayar okuma hatası yerel aracı atlıyor, Telegram'a hiçbir şey gitmiyordu.
        yama = mock.patch.object(seri, "telegram", ORJINAL_TELEGRAM)
        yama.start()
        self.addCleanup(yama.stop)
        self.ayar_yolu.write_text("{bozuk", encoding="utf-8")
        with tempfile.TemporaryDirectory() as k:
            arac = Path(k) / "arac.exe"
            arac.write_text("x")
            with mock.patch.object(seri, "YEREL_ARAC", arac), mock.patch.object(seri.subprocess, "run", return_value=mock.Mock(returncode=0)) as calis:
                seri.telegram("deneme")
        calis.assert_called_once()

    def test_arac_gecici_dosyasi_silinir(self):
        # Arkadaş adları %TEMP%'te birikiyordu (bu makinede 15 dosya bulundu).
        yama = mock.patch.object(seri, "telegram", ORJINAL_TELEGRAM)
        yama.start()
        self.addCleanup(yama.stop)
        yollar = []

        def calis(komut, **_):
            yollar.append(komut[komut.index("--file") + 1])
            self.assertTrue(os.path.exists(yollar[-1]))
            return mock.Mock(returncode=0)

        with tempfile.TemporaryDirectory() as k:
            arac = Path(k) / "arac.exe"
            arac.write_text("x")
            with mock.patch.object(seri, "YEREL_ARAC", arac), mock.patch.object(seri.subprocess, "run", calis):
                seri.telegram("deneme")
        self.assertFalse(os.path.exists(yollar[0]))


class Bakim(Taban):
    def test_eski_ekran_goruntusu_silinir_yenisi_kalir(self):
        k = Path(self.gecici.name) / "hatalar"
        k.mkdir()
        eski, yeni = k / "eski.png", k / "yeni.png"
        eski.write_text("x")
        yeni.write_text("x")
        os.utime(eski, (0, 0))
        seri.gunluk_bakim()
        self.assertEqual([f.name for f in k.glob("*.png")], ["yeni.png"])

    def test_buyuk_kayit_dosyasi_dondurulur(self):
        seri.KAYIT.write_text("x" * (seri.KAYIT_UST_SINIR + 1), encoding="utf-8")
        seri.gunluk_bakim()
        self.assertFalse(seri.KAYIT.exists())
        self.assertTrue(seri.KAYIT.with_name("kayit.log.1").exists())

    def test_kayit_yazilamazsa_gonderim_durmaz(self):
        with mock.patch.object(Path, "open", side_effect=PermissionError):
            seri.kaydet("deneme")  # Hata fırlatmamalı


class Nabiz(Taban):
    def test_ayar_yoksa_istek_gitmez(self):
        with mock.patch.object(seri.urllib.request, "urlopen") as ac:
            seri.gonder()
        ac.assert_not_called()

    def test_tam_gun_sinyal_gider_yarim_gun_gitmez(self):
        self.ayar_yolu.write_text(json.dumps({"arkadaslar": {"A": [], "B": []}, "emojiler": ["🔥"], "nabiz": {"adres": "https://x.dev", "anahtar": "k"}}), encoding="utf-8")
        with mock.patch.object(seri.urllib.request, "urlopen") as ac:
            self.hatali = {"B"}
            seri.gonder()
            ac.assert_not_called()
            self.hatali = set()
            seri.gonder()
        self.assertEqual(ac.call_count, 1)
        self.assertEqual(ac.call_args.args[0].full_url, "https://x.dev/nabiz")
        self.assertEqual(json.loads(ac.call_args.args[0].data), {"gun": BUGUN})

    def test_nabiz_hatasi_gonderimi_bozmaz(self):
        self.ayar_yolu.write_text(json.dumps({"arkadaslar": {"A": []}, "emojiler": ["🔥"], "nabiz": {"adres": "https://x.dev", "anahtar": "k"}}), encoding="utf-8")
        with mock.patch.object(seri.urllib.request, "urlopen", side_effect=OSError):
            seri.gonder()
        self.assertEqual(self.durum()["son_gun"], BUGUN)


class Zamanli(Taban):
    def test_dun_kacinca_bir_kez_haber_verir(self):
        evvel = (datetime.date.today() - datetime.timedelta(days=3)).isoformat()
        self.durum_yolu.write_text(json.dumps({"son_gun": evvel, "hedef": {"gun": BUGUN, "saat": "23:59"}}), encoding="utf-8")
        with mock.patch.object(seri, "gonder"):
            seri.zamanli()
            seri.zamanli()
        self.assertEqual(len([b for b in self.bildirim if "kopmuş olabilir" in b]), 1)
        self.assertIn(evvel, self.bildirim[0])

    def test_dun_tamamsa_ve_ilk_kurulumda_susar(self):
        for durum in ({"son_gun": DUN}, {}):
            self.durum_yolu.write_text(json.dumps({**durum, "hedef": {"gun": BUGUN, "saat": "23:59"}}), encoding="utf-8")
            with mock.patch.object(seri, "gonder"):
                seri.zamanli()
        self.assertEqual(self.bildirim, [])

    def test_son_calisma_kaydedilir(self):
        self.durum_yolu.write_text(json.dumps({"son_gun": BUGUN}), encoding="utf-8")
        seri.zamanli()
        self.assertIn("son_calisma", self.durum())

    def test_hedef_en_gec_21(self):
        with mock.patch.object(seri, "gonder"), mock.patch.object(seri.random, "random", lambda: 0.999999):
            seri.zamanli()
        self.assertLessEqual(self.durum()["hedef"]["saat"], max("21:00", datetime.datetime.now().strftime("%H:%M")))


class EksikPaket(unittest.TestCase):
    def test_playwright_yoksa_program_baslar_ve_haber_verir(self):
        # 11-08 notu "eksik paket yakalanıyor" diyordu ama içe aktarma ana()'dan önceydi: pyw'de iz bırakmadan ölüyordu.
        kod = (
            "import sys; sys.modules['playwright']=None; sys.modules['playwright.sync_api']=None\n"
            "import seri\n"
            "seri.telegram=lambda m,onemli=True: print('BILDIRIM:'+m.encode('ascii','replace').decode())\n"
            "seri.ana(['gonder'])\n"
        )
        with tempfile.TemporaryDirectory() as k:
            (Path(k) / "ayarlar.json").write_text('{"arkadaslar":{"A":[]},"emojiler":["x"]}', encoding="utf-8")
            r = subprocess.run([sys.executable, "-c", kod], capture_output=True, text=True, encoding="utf-8", errors="replace",
                               cwd=Path(seri.__file__).parent, env={**os.environ, "SERI_BEKCISI_VERI": k, "SERI_BEKCISI_RAPOR_ADRES": "",
                                                                    "SERI_BEKCISI_GUNCEL_ADRES": "http://127.0.0.1:1/x", "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("BILDIRIM:", r.stdout)
        self.assertIn("paket", r.stdout)


class Kontrol(Taban):
    def saat(self, h):
        an = datetime.datetime.now().replace(hour=h)
        return types.SimpleNamespace(datetime=types.SimpleNamespace(now=lambda: an), date=datetime.date)

    def test_eksikleri_adlariyla_soyler(self):
        self.durum_yolu.write_text(json.dumps({"gonderilen": {"gun": BUGUN, "adlar": ["A"]}}), encoding="utf-8")
        self.hatali = {"B", "C"}
        with mock.patch.object(seri, "datetime", self.saat(23)):
            seri.kontrol()
        self.assertIn("B, C", self.bildirim[-1])

    def test_son_kez_dener_basarirsa_uyarmaz(self):
        # Son saat başı denemesi 23:00'te: Eskiden 23:30 yalnız haber veriyor, kurtarma denemiyordu.
        self.durum_yolu.write_text(json.dumps({"gonderilen": {"gun": BUGUN, "adlar": ["A"]}}), encoding="utf-8")
        with mock.patch.object(seri, "datetime", self.saat(23)):
            seri.kontrol()
        self.assertEqual(len(self.acilan), 2)
        self.assertNotIn("⚠️", " ".join(self.bildirim))

    def test_robot_calisiyorsa_yanlis_alarm_yok(self):
        with mock.patch.object(seri, "datetime", self.saat(23)), seri.tek_calisma():
            seri.kontrol()
        self.assertEqual(self.bildirim, [])

    def test_tamamsa_susar(self):
        self.durum_yolu.write_text(json.dumps({"son_gun": BUGUN}), encoding="utf-8")
        with mock.patch.object(seri, "datetime", self.saat(23)):
            seri.kontrol()
        self.assertEqual(self.bildirim, [])

    def test_sabah_susar(self):
        with mock.patch.object(seri, "datetime", self.saat(9)):
            seri.kontrol()
        self.assertEqual(self.bildirim, [])


class AdDegistiIpucu(unittest.TestCase):
    """27.11: Arkadaş adındaki emojiyi sildi ('ayse🌀' -> 'ayse'), robot doğru olarak göndermedi ama nedenini söylemedi."""

    def test_emoji_silinince_bulunur(self):
        self.assertEqual(seri.benzer_adlar("ayse🌀", ["Mehmet", "ayse", "Can"]), ["ayse"])

    def test_emoji_eklenince_ve_buyuk_harf(self):
        self.assertEqual(seri.benzer_adlar("Zeynep Güler", ["zeynep güler ✨", "Zeynep"]), ["zeynep güler ✨"])

    def test_ayni_ad_ipucu_sayilmaz(self):
        self.assertEqual(seri.benzer_adlar("Can", ["Can", "C an"]), ["C an"])

    def test_yalniz_emoji_ad_hicbir_seye_benzemez(self):
        self.assertEqual(seri.benzer_adlar("🌀", ["🔥", "ayse"]), [])

    def test_farkli_harf_benzer_sayilmaz(self):
        # Şüphede ipucu bile verme: 'ü' ile 'u' ayrı kişiler olabilir
        self.assertEqual(seri.benzer_adlar("Zeynep Güler", ["Zeynep Guler"]), [])


def _profil_html(kimlik, tanitici, ad):
    veri = {"__DEFAULT_SCOPE__": {"webapp.user-detail": {"userInfo": {"user": {"id": kimlik, "uniqueId": tanitici, "nickname": ad}}}}}
    return f'<html><script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">{json.dumps(veri)}</script></html>'


class ProfilCoz(unittest.TestCase):
    def test_kimlik_tanitici_ad(self):
        self.assertEqual(seri.profil_coz(_profil_html("7000000000000000001", "ayse.k", " ayse🌀 ")),
                         {"id": "7000000000000000001", "tanitici": "ayse.k", "ad": "ayse🌀"})

    def test_bozuk_ya_da_eksik_veri_none(self):
        self.assertIsNone(seri.profil_coz("<html>giriş yap</html>"))
        self.assertIsNone(seri.profil_coz(_profil_html("", "x", "y")))
        self.assertIsNone(seri.profil_coz(_profil_html("12a", "x", "y")))
        self.assertIsNone(seri.profil_coz('<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__">{bozuk</script>'))


class KimlikSorgusu(Taban):
    """27.11: Kişi bulunamazsa kayıtlı kimlikle sorgula; yalnız adı değiştiyse ona gönder ve kaydı yeni ada taşı."""

    def setUp(self):
        super().setUp()
        self.ayar_yolu.write_text(json.dumps({
            "arkadaslar": {"A": ["selam"], "B": [], "C": ["hey"]}, "emojiler": ["🔥"],
            "kimlikler": {"A": "111", "B": "222"}}), encoding="utf-8")
        self.sorgulanan = []
        yok = lambda _s, ad: (_ for _ in ()).throw(seri.Ariza("sohbet_yok", f"'{ad}' yok")) if ad in self.hatali else None
        for ad, deger in {"sohbeti_ac": yok, "kimlikle_ac": self.kimlikle_ac}.items():
            y = mock.patch.object(seri, ad, deger)
            y.start()
            self.addCleanup(y.stop)
        self.profil = {"111": {"id": "111", "tanitici": "a.k", "ad": "A2"}}

    def kimlikle_ac(self, _ctx, kimlik):
        self.sorgulanan.append(kimlik)
        if kimlik not in self.profil:
            raise seri.Ariza("baslik_uyusmuyor", "başka kişi")
        return self.sayfa, self.profil[kimlik]

    def ayar(self):
        return json.loads(self.ayar_yolu.read_text(encoding="utf-8"))

    def durum(self):
        return json.loads(self.durum_yolu.read_text(encoding="utf-8"))

    def test_ad_degisince_kimlikle_bulunur_gonderilir_kayit_tasinir(self):
        self.hatali = {"A"}
        sonuc = seri.gonder()
        self.assertEqual(self.sorgulanan, ["111"])
        self.assertEqual(len(self.acilan), 3)
        self.assertIn("A", sonuc["basarili"])
        ayar = self.ayar()
        self.assertEqual(list(ayar["arkadaslar"]), ["A2", "B", "C"])  # Sıra ve mesajlar korunur
        self.assertEqual(ayar["arkadaslar"]["A2"], ["selam"])
        self.assertEqual(ayar["kimlikler"], {"A2": "111", "B": "222"})
        d = self.durum()
        self.assertEqual(d["son_gun"], BUGUN)
        self.assertTrue({"A", "A2"} <= set(d["gonderilen"]["adlar"]))  # Yarıda kapansa da ikinci mesaj gitmesin
        self.assertTrue(any("A → A2" in b for b in self.bildirim), self.bildirim)

    def test_ayni_gun_yeniden_calisinca_ikinci_mesaj_yok(self):
        self.hatali = {"A"}
        seri.gonder()
        self.acilan.clear()
        self.durum_yolu.write_text(json.dumps({**self.durum(), "son_gun": None}), encoding="utf-8")
        self.hatali = set()
        seri.gonder()
        self.assertEqual(self.acilan, [])

    def test_kimlik_tutmazsa_gonderilmez_kayit_degismez(self):
        self.hatali = {"B"}  # 222 profilde yok: başka kişiye çıkıyor
        sonuc = seri.gonder()
        self.assertEqual(self.sorgulanan, ["222"])
        self.assertEqual(len(self.acilan), 2)
        self.assertIn("B", sonuc["basarisiz"])
        self.assertIn("B", self.ayar()["arkadaslar"])

    def test_kimligi_olmayan_eskisi_gibi_bulunamadi_der(self):
        self.hatali = {"C"}
        sonuc = seri.gonder()
        self.assertEqual(self.sorgulanan, [])
        self.assertIn("C", sonuc["basarisiz"])

    def test_yeni_ad_listede_baskasina_aitse_gonderilir_ama_kayit_tasinmaz(self):
        self.hatali = {"A"}
        self.profil["111"]["ad"] = "C"
        seri.gonder()
        self.assertEqual(len(self.acilan), 3)  # Kimlik doğrulandı: Doğru kişi
        self.assertEqual(list(self.ayar()["arkadaslar"]), ["A", "B", "C"])

    def test_tasinamayan_yeni_ad_baskasini_gitti_saydirmaz(self):
        # Denetim 27.11 bulgu 2: C bulunamadı; A'nın yeni adı "C" çıktı ama taşınamadı. C "gitti" sayılırsa serisi sessizce bozulur.
        self.hatali = {"A", "C"}
        self.profil["111"]["ad"] = "C"
        seri.gonder()
        d = self.durum()
        self.assertNotIn("C", d["gonderilen"]["adlar"])
        self.assertNotEqual(d.get("son_gun"), BUGUN)

    def test_listeden_cikan_kisinin_kimligi_yok_sayilir(self):
        # Denetim 27.11 bulgu 1: Eski kişinin kalan kimliği, aynı adı alan başkasına bağlanıp yanlış kişiye götürmesin.
        ayar = self.ayar()
        ayar["kimlikler"]["Eski"] = "999"
        self.assertNotIn("Eski", seri.kimlikler(ayar))

    def test_tasima_eski_kimlik_kaydini_ezer(self):
        ayar = self.ayar()
        ayar["kimlikler"] = {"A": "111", "X": "999"}  # X listeden çıkmış, kaydı kalmış
        self.ayar_yolu.write_text(json.dumps(ayar), encoding="utf-8")
        self.assertTrue(seri.ad_degistir("A", "X"))
        self.assertEqual(self.ayar()["kimlikler"]["X"], "111")

    def test_bir_calismada_en_cok_iki_profil_ziyareti(self):
        # Denetim 27.11 bulgu 5: Liste yarım yüklenirse herkes profile gidip doğrulama ekranını tetiklemesin.
        ayar = self.ayar()
        ayar["kimlikler"] = {"A": "111", "B": "222", "C": "333"}
        self.ayar_yolu.write_text(json.dumps(ayar), encoding="utf-8")
        self.hatali = {"A", "B", "C"}
        seri.gonder()
        self.assertEqual(len(self.sorgulanan), 2)

    def test_kuru_profile_gitmez(self):
        self.hatali = {"A"}
        seri.gonder(kuru=True)
        self.assertEqual(self.sorgulanan, [])

    def test_kuru_kayit_degistirmez(self):
        self.hatali = {"A"}
        seri.gonder(kuru=True)
        self.assertEqual(self.acilan, [])
        self.assertIn("A", self.ayar()["arkadaslar"])

    def test_arayuz_cikarilan_kisinin_kimligini_siler(self):
        import uygulama
        uygulama.kaydet_ayar({"arkadaslar": ["A", "C"], "mesajlar": ["🔥"]})
        self.assertEqual(self.ayar()["kimlikler"], {"A": "111"})

    def test_bozuk_kimlik_alani_yok_sayilir(self):
        self.ayar_yolu.write_text(json.dumps({"arkadaslar": {"A": []}, "emojiler": ["🔥"], "kimlikler": ["bozuk"]}),
                                  encoding="utf-8")
        self.hatali = {"A"}
        seri.gonder()
        self.assertEqual(self.sorgulanan, [])


class KimlikOgren(Taban):
    """Kimlik bir kez öğrenilir; mesaj yazılmaz, profildeki ad listedekiyle tutmazsa kaydedilmez."""

    def setUp(self):
        super().setUp()
        self.profiller = {"a.k": {"id": "111", "tanitici": "a.k", "ad": "A"},
                          "b.k": {"id": "222", "tanitici": "b.k", "ad": "Başkası"},
                          "c.k": {"id": "333", "tanitici": "c.k", "ad": "C"}}
        self.acik = None
        self.dogrulama = False

        def sohbeti_ac(_s, ad):
            self.acik = ad

        def profil_sorgula(_s, tanitici):
            if self.dogrulama:
                raise seri.Ariza("dogrulama", "doğrulama")
            return self.profiller[tanitici]

        for ad, deger in {"sohbeti_ac": sohbeti_ac, "profil_sorgula": profil_sorgula,
                          "acik_tanitici": lambda _s: self.acik.lower() + ".k",
                          "sayfa_hazirla": lambda ctx: self.sayfa, "dogrulama_var": lambda s: False}.items():
            y = mock.patch.object(seri, ad, deger)
            y.start()
            self.addCleanup(y.stop)

    def test_dogru_kisiler_kaydedilir_tutmayan_kaydedilmez(self):
        sonuc = seri.kimlikleri_ogren()
        self.assertEqual(sonuc["bulunan"], {"A": "111", "C": "333"})
        self.assertIn("B", sonuc["sorunlu"])
        ayar = json.loads(self.ayar_yolu.read_text(encoding="utf-8"))
        self.assertEqual(ayar["kimlikler"], {"A": "111", "C": "333"})
        self.assertEqual(ayar["arkadaslar"]["A"], ["selam"])  # Mesajlar yerinde
        self.assertEqual(self.acilan, [])  # Hiç mesaj yazılmadı

    def test_kayitli_olan_yeniden_sorgulanmaz(self):
        ayar = json.loads(self.ayar_yolu.read_text(encoding="utf-8"))
        ayar["kimlikler"] = {"A": "111", "B": "999", "C": "333"}
        self.ayar_yolu.write_text(json.dumps(ayar), encoding="utf-8")
        self.assertEqual(seri.kimlikleri_ogren(), {"bulunan": {}, "sorunlu": {}})
        self.assertIsNone(self.acik)

    def test_kullanici_basindaysa_dogrulamayi_bekler_ve_devam_eder(self):
        # 27.11: "Doğrulamayı kullanıcı yapsın." Robot geçmez; pencerede kullanıcı geçer, robot kaldığı yerden sürer.
        cagri = {"n": 0}

        def profil_sorgula(_s, tanitici):
            cagri["n"] += 1
            if cagri["n"] == 1:
                raise seri.Ariza("dogrulama", "doğrulama")
            return self.profiller[tanitici]

        with mock.patch.object(seri, "profil_sorgula", profil_sorgula), \
                mock.patch.object(seri, "dogrulamayi_bekle", return_value=True) as bekle:
            sonuc = seri.kimlikleri_ogren(gorunur=True)
        bekle.assert_called_once()
        self.assertEqual(sonuc["bulunan"], {"A": "111", "C": "333"})

    def test_kullanici_gecmezse_durur(self):
        self.dogrulama = True
        with mock.patch.object(seri, "dogrulamayi_bekle", return_value=False):
            sonuc = seri.kimlikleri_ogren(gorunur=True)
        self.assertEqual(sonuc["bulunan"], {})
        self.assertEqual(self.acik, "A")

    def test_dogrulama_cikinca_durur(self):
        self.dogrulama = True
        sonuc = seri.kimlikleri_ogren()
        self.assertEqual(sonuc["bulunan"], {})
        self.assertEqual(set(sonuc["sorunlu"]), {"A", "B", "C"})
        self.assertEqual(self.acik, "A")  # Yalnız ilki denendi


class BildirimBetigi(Taban):
    """18.11'de canlıya elle eklenen Telegram yolu: Yol koda değil, depoya girmeyen ayar dosyasına yazılır (kural 5, 8)."""

    def setUp(self):
        super().setUp()
        self.betik = Path(self.gecici.name) / "gonder.py"
        self.betik.write_text("", encoding="utf-8")
        ayar = json.loads(self.ayar_yolu.read_text(encoding="utf-8"))
        ayar["bildirim_betigi"] = str(self.betik)
        self.ayar_yolu.write_text(json.dumps(ayar), encoding="utf-8")

    def calistir(self, urun):
        with mock.patch.object(seri, "URUN", urun), mock.patch.object(seri, "ARAYUZ_ACIK", True), \
                mock.patch.object(seri, "YEREL_ARAC", Path(self.gecici.name) / "yok.exe"), \
                mock.patch.object(seri.subprocess, "run", return_value=mock.Mock(returncode=0)) as run:
            ORJINAL_TELEGRAM("deneme")
        return run

    def test_gelistirici_kipinde_betik_kullanilir(self):
        run = self.calistir(urun=False)
        run.assert_called_once()
        komut = run.call_args.args[0]
        self.assertEqual(komut[:2], [sys.executable, str(self.betik)])
        self.assertEqual(komut[2:5], ["send", "--to", "telegram"])

    def test_urun_kipinde_betik_yok_sayilir(self):
        run = self.calistir(urun=True)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
