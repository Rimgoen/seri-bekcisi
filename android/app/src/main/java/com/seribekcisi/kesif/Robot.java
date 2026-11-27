package com.seribekcisi.kesif;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.webkit.WebView;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;

/**
 * Günün gönderimi: Bugün gitmeyen herkese sırayla tek mesaj (seri.py _gonder'in telefondaki karşılığı).
 * - Her kişiden hemen sonra "gitti" yazılır (robot o anda ölse bile ikinci mesaj gitmez).
 * - Kayıtlar her seferinde dosyadan TAZE okunup yalnız değişen alan yazılır: Gönderim sürerken kullanıcının
 *   "otomatik kapat"ı ya da liste değişikliği ezilmez (denetim 27.11 bulgu 3).
 * - Çalışma başladığı güne bağlıdır; gün değişirse durur (bulgu 4). Genel süre sınırı 40 dk (bulgu 5).
 * - Üst üste 3 hata ya da doğrulama ekranı: Durur. Gitmiş olabilecek kişi o gün kilitlenir (bulgu 1).
 * - Kişi bulunamazsa ve @adı/kimliği biliniyorsa profilden yeni adı bulunur; çalışma başına en çok 2 profil.
 */
final class Robot {
    interface Bitti { void bitti(String ozet, boolean tamam, boolean dogrulama); }

    private static final int ARDISIK_SINIRI = 3, PROFIL_SINIRI = 2;
    static final long SURE_SINIRI = 40 * 60 * 1000L;

    private final Context c;
    private final WebView w;
    private final Bitti sonuc;
    private final Handler h = new Handler(Looper.getMainLooper());
    private final Random rnd = new Random();
    private final String basGun = Kayit.bugun();
    private final long basla = SystemClock.elapsedRealtime();
    private List<String> sira;
    private int i = 0, ardisik = 0, profilHakki = PROFIL_SINIRI;
    private boolean dogrulama = false, bitti = false;
    private final List<String> basarisiz = new ArrayList<>(), belirsiz = new ArrayList<>(), degisen = new ArrayList<>();

    private Gonderici sonGonderici, aktif;
    private String aktifAd;
    private final String tekAd;  // Doluysa yalnız bu kişi (kullanıcının "yalnız ona gönder"i)

    Robot(Context c, WebView w, String tekAd, Bitti sonuc) {
        this.c = c;
        this.w = w;
        this.tekAd = tekAd;
        this.sonuc = sonuc;
    }

    void calis() {
        Ayarlar ayar = Kayit.ayarlar(c);
        Gunluk g = Kayit.gunlukDegistir(c, x -> x.gunuAyarla(basGun));
        if (ayar.kisiler().isEmpty()) { bitir("Listede kimse yok."); return; }
        sira = g.gidecekler(ayar.kisiler());
        if (tekAd != null) sira.retainAll(Collections.singletonList(tekAd));  // Deneme sınırı ve "bugün gitti" yine geçerli
        Collections.shuffle(sira);
        if (sira.isEmpty()) { bitir(null); return; }
        Kayit.log(c, "Başladı: " + sira.size() + " kişi");
        h.postDelayed(() -> bitir("Süre sınırı doldu; kalanlar sonraki çalışmaya kaldı."), SURE_SINIRI);
        sonraki(true);
    }

    /** Günlük kayıt yalnız çalışmanın başladığı günse değişir; gün döndüyse eski güne yazılmaz. */
    private void gunlukte(java.util.function.Consumer<Gunluk> f) {
        Kayit.gunlukDegistir(c, g -> { if (basGun.equals(g.gun)) f.accept(g); });
    }

    private void sonraki(boolean yukle) {
        if (bitti) return;
        if (!basGun.equals(Kayit.bugun())) { bitir("Gün değişti; bu çalışma durduruldu."); return; }
        if (i >= sira.size()) { bitir(null); return; }
        String ad = sira.get(i);
        Ayarlar ayar = Kayit.ayarlar(c);
        if (!ayar.arkadaslar.containsKey(ad)) { i++; sonraki(yukle); return; }  // Bu arada listeden çıkarıldı
        Gunluk g = Kayit.gunluk(c);
        if (g.giden.contains(ad) || g.deneme(ad) >= Gunluk.DENEME_SINIRI) { i++; sonraki(yukle); return; }
        String anahtar = ayar.taniticiler.get(ad);
        // Sayısal kimlik başlıkta görünmez; yalnız @ad karşılaştırılır.
        String beklenen = anahtar != null && !anahtar.matches("\\d+") ? anahtar : "";
        gonder(ad, ad, beklenen, yukle, false);
    }

    private void gonder(String kayitAdi, String listeAdi, String beklenen, boolean yukle, boolean profilden) {
        List<String> m = Kayit.ayarlar(c).mesajlar(kayitAdi);
        String mesaj = m.get(rnd.nextInt(m.size()));
        aktifAd = kayitAdi;
        aktif = new Gonderici(c, w, listeAdi, mesaj, beklenen, yukle, new Gonderici.Olaylar() {
            @Override public void enterOncesi() { gunlukte(g -> g.denemeArtir(kayitAdi)); }
            @Override public void kesinGitmedi() { gunlukte(g -> g.denemeAzalt(kayitAdi)); }
            @Override public void bitti(Gonderici g) { sonGonderici = g; h.post(() -> sonuc(kayitAdi, g, profilden)); }
        });
        aktif.basla();
    }

    private void sonuc(String kayitAdi, Gonderici g, boolean profilden) {
        if (bitti) return;
        String kod = g.kod;
        if (Gonderici.GITTI.equals(kod)) {
            boolean yeniAdla = !g.ad.equals(kayitAdi);
            // Önce günlük: Ad taşıma yarıda kalsa da iki ad da "gitti" görünür (kural 1).
            gunlukte(x -> { x.gitti(kayitAdi); if (yeniAdla) x.adTasi(kayitAdi, g.ad); });
            String[] son = {kayitAdi};
            Kayit.ayarDegistir(c, a -> {
                if (yeniAdla && a.adDegistir(kayitAdi, g.ad)) { degisen.add(kayitAdi + " → " + g.ad); son[0] = g.ad; }
                if (!g.okunanTanitici.isEmpty() && a.arkadaslar.containsKey(son[0]) && !a.taniticiler.containsKey(son[0])) {
                    a.taniticiler.put(son[0], g.okunanTanitici);
                }
            });
            Kayit.log(c, "gönderildi: " + son[0] + "  [" + g.rapor().trim().replace("\n", " | ") + "]");
            ardisik = 0;
            i++;
            h.postDelayed(() -> sonraki(false), 4000 + rnd.nextInt(8000));
            return;
        }
        if (g.enterBasildi && !g.kesinGitmedi) {
            // Enter'a basıldı ama "gitti" görülmedi: Gitmiş olabilir, bugün yeniden denenmez (kural 1, denetim 27.11)
            gunlukte(x -> x.kilitle(kayitAdi));
            Kayit.log(c, "BELİRSİZ (" + kayitAdi + "): " + g.rapor().trim().replace('\n', '|'));
            ardisik++;
            ilerle(true);
            return;
        }
        if (Gonderici.DOGRULAMA.equals(kod)) { dogrulama = true; bitir("TikTok doğrulama istiyor. Uygulamayı aç, doğrulamayı kendin geç."); return; }
        if (Gonderici.BELIRSIZ.equals(kod) || Gonderici.UYARI.equals(kod)) {
            // Gitmiş olabilir: Bugün yeniden denenmez (ikinci mesaj gitmesin), kullanıcıya "telefondan bak" denir.
            gunlukte(x -> x.kilitle(kayitAdi));
            belirsiz.add(kayitAdi);
            Kayit.log(c, "BELİRSİZ (" + kayitAdi + "): " + g.rapor().trim().replace("\n", " | "));
            ardisik++;
            ilerle(true);
            return;
        }
        String anahtar = Kayit.ayarlar(c).taniticiler.get(kayitAdi);
        if (Gonderici.YOK.equals(kod) && !profilden && anahtar != null && !anahtar.isEmpty() && profilHakki > 0) {
            profilHakki--;
            Kayit.log(c, "'" + kayitAdi + "' listede yok, profilinden aranıyor.");
            ProfilSorgu.sorgula(w, anahtar, p -> h.post(() -> {
                if (bitti) return;
                if (p != null && p.dogrulama) { dogrulama = true; bitir("TikTok doğrulama istiyor. Uygulamayı aç, doğrulamayı kendin geç."); return; }
                if (p == null || p.ad.equals(kayitAdi) || Kayit.ayarlar(c).arkadaslar.containsKey(p.ad)) {
                    hata(kayitAdi, "listede bulunamadı" + (p == null ? " (profil okunamadı)" : ""), true);
                    return;
                }
                gonder(kayitAdi, p.ad, p.tanitici, true, true);
            }));
            return;
        }
        hata(kayitAdi, aciklama(g), Gonderici.YOK.equals(kod));
    }

    private void hata(String ad, String neden, boolean bulunamadi) {
        basarisiz.add(ad + " (" + neden + ")");
        Kayit.log(c, "HATA (" + ad + "): " + neden);
        if (sonGonderici != null) Kayit.log(c, "  adımlar: " + sonGonderici.rapor().trim().replace("\n", " | "));
        if (!bulunamadi) ardisik++;
        ilerle(true);  // Bozuk kalan sayfa sıradakini düşürmesin: yeniden yükle
    }

    private void ilerle(boolean yukle) {
        if (ardisik >= ARDISIK_SINIRI) { bitir("Üst üste hata alındı, bu çalışma durduruldu."); return; }
        i++;
        h.postDelayed(() -> sonraki(yukle), 4000 + rnd.nextInt(8000));
    }

    private static String aciklama(Gonderici g) {
        String[] r = g.rapor().trim().split("\n");
        return r[r.length - 1].isEmpty() ? g.kod : r[r.length - 1];
    }

    private void bitir(String neden) {
        if (bitti) return;
        bitti = true;
        h.removeCallbacksAndMessages(null);
        if (aktif != null && !aktif.bittiMi()) {
            boolean enter = aktif.enterBasildi;
            aktif.iptal();  // Süre sınırında süren gönderim durur; sonradan Enter basılmaz
            if (enter) gunlukte(x -> x.kilitle(aktifAd));  // Enter'a basılmıştı: gitmiş olabilir
        }
        List<String> hepsi = Kayit.ayarlar(c).kisiler();
        // Gün başladığı tarihe göre kapanır: Gece yarısını geçen çalışma bugünü "tamam" saymaz (bulgu 4).
        Gunluk g = Kayit.gunlukDegistir(c, x -> { if (basGun.equals(x.gun) && x.tamam(hepsi)) x.sonGun = basGun; });
        boolean tamam = basGun.equals(g.gun) && g.tamam(hepsi);
        StringBuilder o = new StringBuilder();
        if (tekAd != null) {  // Tek kişi: Günün geneli değil
            o.append(g.giden.contains(tekAd) ? tekAd + ": gitti." : tekAd + ": gitmedi.");
            if (!basarisiz.isEmpty()) o.append('\n').append(String.join(", ", basarisiz));
            if (neden != null) o.append('\n').append(neden);
            Kayit.log(c, "Bitti (tek kişi): " + o.toString().replace('\n', '|'));
            sonuc.bitti(o.toString(), tamam, dogrulama);
            return;
        }
        o.append("Bugün ").append(hepsi.size() - g.eksikler(hepsi).size()).append("/").append(hepsi.size()).append(" gitti.");
        if (!basarisiz.isEmpty()) o.append("\nGönderilemedi: ").append(String.join(", ", basarisiz));
        List<String> kilitli = g.kilitliler(hepsi);
        if (!kilitli.isEmpty()) o.append("\nGitmiş olabilir, bugün yeniden denenmeyecek; telefondan bak: ").append(String.join(", ", kilitli));
        if (!degisen.isEmpty()) o.append("\nAdını değiştiren bulundu, listede güncellendi: ").append(String.join(", ", degisen));
        if (neden != null) o.append("\n").append(neden);
        Kayit.log(c, "Bitti (" + (SystemClock.elapsedRealtime() - basla) / 1000 + " sn): " + o.toString().replace("\n", " | "));
        sonuc.bitti(o.toString(), tamam, dogrulama);
    }
}
