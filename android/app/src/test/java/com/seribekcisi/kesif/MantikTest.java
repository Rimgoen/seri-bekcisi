package com.seribekcisi.kesif;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import org.junit.Test;

/** Telefondaki kuralların mantığı; bilgisayar robotunun test_seri.py'deki karşılıkları. */
public class MantikTest {
    private static final List<String> KISILER = Arrays.asList("A", "B", "C");

    @Test public void yeniGunKaydiSifirlarSonGunKalir() {
        Gunluk g = new Gunluk();
        g.gunuAyarla("2026-11-27");
        g.gitti("A");
        g.denemeArtir("B");
        g.hedef = "14:00";
        g.sonGun = "2026-11-27";
        g.gunuAyarla("2026-11-28");
        assertTrue(g.giden.isEmpty());
        assertEquals(0, g.deneme("B"));
        assertEquals("", g.hedef);
        assertEquals("2026-11-27", g.sonGun);
    }

    @Test public void ayniGunSifirlanmaz() {
        Gunluk g = new Gunluk();
        g.gunuAyarla("2026-11-27");
        g.gitti("A");
        g.gunuAyarla("2026-11-27");
        assertTrue(g.giden.contains("A"));
    }

    @Test public void gidenVeHakkiBitenYenidenDenenmez() {
        Gunluk g = new Gunluk();
        g.gitti("A");
        g.denemeArtir("B");
        g.denemeArtir("B");
        assertEquals(Arrays.asList("C"), g.gidecekler(KISILER));
        assertEquals(Arrays.asList("B"), g.kilitliler(KISILER));
        assertEquals(Arrays.asList("B", "C"), g.eksikler(KISILER));
    }

    @Test public void kesinGitmeyeninHakkiYanmaz() {
        Gunluk g = new Gunluk();
        g.denemeArtir("A");
        g.denemeAzalt("A");
        g.denemeAzalt("A");
        assertEquals(0, g.deneme("A"));
    }

    @Test public void gorulemeyenGonderimBugunKilitlenir() {
        // Denetim 27.11 bulgu 1: Uzun sohbette sayı artmayınca gitmiş mesaj "gitmedi" sanılıp ikincisi gitmesin.
        Gunluk g = new Gunluk();
        g.denemeArtir("A");
        g.kilitle("A");
        assertEquals(Arrays.asList("B", "C"), g.gidecekler(KISILER));
        assertEquals(Arrays.asList("A"), g.kilitliler(KISILER));
    }

    @Test public void tamamYalnizHerkesGidince() {
        Gunluk g = new Gunluk();
        assertFalse(g.tamam(new ArrayList<>()));
        g.gitti("A");
        g.gitti("B");
        assertFalse(g.tamam(KISILER));
        g.gitti("C");
        assertTrue(g.tamam(KISILER));
    }

    @Test public void adTasinincaIkiAdDaGittiSayilir() {
        Gunluk g = new Gunluk();
        g.denemeArtir("A");
        g.gitti("A");
        g.adTasi("A", "A2");
        assertTrue(g.giden.contains("A") && g.giden.contains("A2"));
        assertEquals(1, g.deneme("A2"));
        assertTrue(g.gidecekler(Arrays.asList("A2", "B")).equals(Arrays.asList("B")));
    }

    @Test public void bilgisayarAyarlariIceAktarilir() throws Exception {
        Ayarlar a = new Ayarlar();
        a.iceAktar("{\"_aciklama\":\"x\",\"arkadaslar\":{\"Ali\":[\"selam\",\"\"],\"Ayse\":[]},\"emojiler\":[\"🔥\"],\"kimlikler\":{\"Ali\":\"1\"}}");
        assertEquals(new java.util.HashSet<>(Arrays.asList("Ali", "Ayse")), new java.util.HashSet<>(a.kisiler()));  // Test kütüphanesinin org.json'u sıra korumaz (Android korur)
        assertEquals(Arrays.asList("selam"), a.mesajlar("Ali"));
        assertEquals(Arrays.asList("🔥"), a.mesajlar("Ayse"));
        assertEquals("1", a.taniticiler.get("Ali"));  // Sayısal kimlik profil anahtarı olur
        assertFalse(a.otomatik);
    }

    @Test public void bozukAyarReddedilir() {
        try {
            new Ayarlar().iceAktar("{\"arkadaslar\":{\"A\":\"selam\"}}");
            fail("metin mesaj listesi kabul edilmemeli");
        } catch (Exception beklenen) { /* Metin verilse tek harf gönderirdi */ }
        try {
            new Ayarlar().iceAktar("{\"emojiler\":[\"x\"]}");
            fail("boş liste kabul edilmemeli");
        } catch (Exception beklenen) { }
    }

    @Test public void yirmidenFazlaKisiOlmaz() {
        List<String> l = new ArrayList<>();
        for (int i = 0; i < 21; i++) l.add("k" + i);
        try {
            new Ayarlar().listeyiKoy(l);
            fail();
        } catch (IllegalArgumentException beklenen) { }
    }

    @Test public void listeDegisinceKalaninMesajiVeAdiKorunurCikaninkiSilinir() {
        Ayarlar a = new Ayarlar();
        a.arkadaslar.put("A", new ArrayList<>(Arrays.asList("selam")));
        a.arkadaslar.put("B", new ArrayList<>());
        a.taniticiler.put("A", "a.k");
        a.taniticiler.put("B", "b.k");
        a.listeyiKoy(Arrays.asList("A", "C"));
        assertEquals(Arrays.asList("A", "C"), a.kisiler());
        assertEquals(Arrays.asList("selam"), a.mesajlar("A"));
        assertEquals("a.k", a.taniticiler.get("A"));
        assertFalse(a.taniticiler.containsKey("B"));  // Aynı adı alan başkası eski kişinin profiline götürülmesin
    }

    @Test public void adDegisinceSiraMesajVeAdTasinir() {
        Ayarlar a = new Ayarlar();
        a.arkadaslar.put("A", new ArrayList<>(Arrays.asList("m")));
        a.arkadaslar.put("B", new ArrayList<>());
        a.taniticiler.put("A", "a.k");
        a.taniticiler.put("X", "eski");
        assertTrue(a.adDegistir("A", "X"));
        assertEquals(Arrays.asList("X", "B"), a.kisiler());
        assertEquals("a.k", a.taniticiler.get("X"));
        assertFalse(a.adDegistir("X", "B"));  // Yeni ad başkasınınsa taşınmaz
    }

    @Test public void jsonGidipGelir() throws Exception {
        Ayarlar a = new Ayarlar();
        a.arkadaslar.put("ayse🌀", new ArrayList<>(Arrays.asList("selam")));
        a.taniticiler.put("ayse🌀", "ayse.k");
        a.otomatik = true;
        Ayarlar b = Ayarlar.coz(a.json());
        assertEquals(a.kisiler(), b.kisiler());
        assertEquals("ayse.k", b.taniticiler.get("ayse🌀"));
        assertTrue(b.otomatik);
    }
    private static final String SHA = "a".repeat(64);
    private static final String APK = "https://github.com/Rimgoen/seri-bekcisi/releases/download/android-v0.8.0/SeriBekcisi.apk";

    private static org.json.JSONObject surum(String apk, String sha, int kod, String notlar) throws Exception {
        return new org.json.JSONObject().put("android", new org.json.JSONObject()
                .put("surum", "0.8.0").put("kod", kod).put("apk", apk).put("sha256", sha).put("notlar", notlar));
    }

    @Test public void guncellemeVerisiKalibaUyarsaAlinir() throws Exception {
        Guncelleme.Surum s = Guncelleme.coz(surum(APK, SHA, 13, "Yeni"));
        assertEquals(13, s.kod);
        assertEquals("0.8.0", s.surum);
    }

    @Test public void kurcalanmisGuncellemeVerisiYokSayilir() throws Exception {
        assertEquals(null, Guncelleme.coz(surum("https://kotu.example/SeriBekcisi.apk", SHA, 13, "")));  // Başka yerden APK yok
        assertEquals(null, Guncelleme.coz(surum("https://github.com/baskasi/x/releases/download/v1/a.apk", SHA, 13, "")));
        assertEquals(null, Guncelleme.coz(surum(APK, "1234", 13, "")));
        assertEquals(null, Guncelleme.coz(surum(APK, SHA, 0, "")));
        assertEquals(null, Guncelleme.coz(surum(APK, SHA, 13, "x".repeat(501))));
        assertEquals(null, Guncelleme.coz(new org.json.JSONObject().put("son_surum", "0.4.1")));  // Bilgisayar bölümü tek başına
    }
    @Test public void adresOyunuYapilanGuncellemeReddedilir() throws Exception {
        String on = "https://github.com/Rimgoen/seri-bekcisi/releases/download/";
        assertEquals(null, Guncelleme.coz(surum(on + "../../../baskasi/depo/releases/download/v1/x.apk", SHA, 13, "")));
        assertEquals(null, Guncelleme.coz(surum(on + "v1/x.apk?y=1.apk", SHA, 13, "")));
        assertEquals(null, Guncelleme.coz(surum(on + "v1/%2e%2e/x.apk", SHA, 13, "")));
        assertEquals(13, Guncelleme.coz(surum(on + "v0.8.0/SeriBekcisi.apk", SHA, 13, "")).kod);
    }

    @Test public void bosEmojiListesiGonderimiCokertmez() throws Exception {
        Ayarlar a = new Ayarlar();
        a.iceAktar("{\"arkadaslar\":{\"Ali\":[]},\"emojiler\":[\"   \"]}");
        assertFalse(a.mesajlar("Ali").isEmpty());
    }
}
