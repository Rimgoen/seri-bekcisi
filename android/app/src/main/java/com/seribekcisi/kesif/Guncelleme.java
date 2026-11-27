package com.seribekcisi.kesif;

import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageInstaller;
import android.os.Build;

import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

/**
 * Uygulama içi güncelleme. Depodaki guncel.json yalnız VERİ taşır (sürüm, APK adresi, SHA-256, notlar; kural 4).
 * APK yalnız bu deponun sürüm sayfasından indirilir, özeti tutmazsa kurulmaz; kurulumu Android'in yükleyicisi yapar,
 * son onayı kullanıcı verir ve Android imzası eskisiyle aynı olmayanı kabul etmez.
 */
final class Guncelleme {
    static final String DEPO = "Rimgoen/seri-bekcisi";
    static final String GUNCEL_URL = "https://raw.githubusercontent.com/" + DEPO + "/main/guncel.json";
    private static final String APK_ON_EK = "https://github.com/" + DEPO + "/releases/download/";
    static final String ISTEMCI = "SeriBekcisi-Android";
    private static final long KONTROL_ARALIGI = 6 * 3600 * 1000L, APK_SINIRI = 60L * 1024 * 1024;

    static final class Surum {
        String surum = "", apk = "", sha256 = "", notlar = "";
        int kod;
    }

    private static SharedPreferences p(Context c) { return c.getSharedPreferences("seri", Context.MODE_PRIVATE); }

    static int kurulu(Context c) {
        try {
            android.content.pm.PackageInfo b = c.getPackageManager().getPackageInfo(c.getPackageName(), 0);
            return Build.VERSION.SDK_INT >= 28 ? (int) b.getLongVersionCode() : versiyonEski(b);
        } catch (Exception e) {
            return 0;
        }
    }

    @SuppressWarnings("deprecation")
    private static int versiyonEski(android.content.pm.PackageInfo b) { return b.versionCode;
    }

    static String kuruluAd(Context c) {
        try { return c.getPackageManager().getPackageInfo(c.getPackageName(), 0).versionName; } catch (Exception e) { return ""; }
    }

    /** Bekleyen (kurulu olandan yeni) sürüm; yoksa null. */
    static Surum bekleyen(Context c) {
        try {
            Surum s = coz(new JSONObject(p(c).getString("guncelleme", "{}")));
            return s != null && s.kod > kurulu(c) ? s : null;
        } catch (Exception e) {
            return null;
        }
    }

    /** guncel.json'un "android" bölümü; kalıba uymazsa null (bozuk ya da kurcalanmış veri yok sayılır). */
    static Surum coz(JSONObject kok) {
        JSONObject a = kok.optJSONObject("android");
        if (a == null) a = kok.has("kod") ? kok : null;
        if (a == null) return null;
        Surum s = new Surum();
        s.surum = a.optString("surum");
        s.kod = a.optInt("kod", 0);
        s.apk = a.optString("apk");
        s.sha256 = a.optString("sha256").toLowerCase();
        s.notlar = a.optString("notlar");
        String yol = s.apk.startsWith(APK_ON_EK) ? s.apk.substring(APK_ON_EK.length()) : "";
        // Adres oyunu yok: "..", kaçış, sorgu, parça, kullanıcı bilgisi; yalnız "etiket/dosya.apk"
        if (!yol.matches("[A-Za-z0-9._-]+/[A-Za-z0-9._-]+\\.apk") || yol.contains("..")) return null;
        if (!s.surum.matches("\\d{1,3}\\.\\d{1,3}\\.\\d{1,3}") || s.kod <= 0 || !s.apk.startsWith(APK_ON_EK)
                || !s.apk.endsWith(".apk") || !s.sha256.matches("[0-9a-f]{64}") || s.notlar.length() > 500) return null;
        return s;
    }

    /** Arka planda çağrılır; en çok 6 saatte bir ağa çıkar. Yeni sürüm varsa true. */
    static boolean kontrolEt(Context c, boolean zorla) {
        long son = p(c).getLong("guncelleme_son", 0);
        if (!zorla && System.currentTimeMillis() - son < KONTROL_ARALIGI) return bekleyen(c) != null;
        try {
            String metin = getir(GUNCEL_URL, 64 * 1024);
            Surum s = coz(new JSONObject(metin));
            JSONObject kayit = new JSONObject();
            if (s != null) {
                kayit.put("android", new JSONObject().put("surum", s.surum).put("kod", s.kod).put("apk", s.apk)
                        .put("sha256", s.sha256).put("notlar", s.notlar));
            }
            p(c).edit().putString("guncelleme", kayit.toString()).putLong("guncelleme_son", System.currentTimeMillis()).apply();
        } catch (Exception e) {
            Kayit.log(c, "Güncelleme bilgisi alınamadı: " + e.getClass().getSimpleName());
        }
        return bekleyen(c) != null;
    }

    interface Durum { void bildir(String metin); }

    /** İndirir, özeti denetler, Android yükleyicisine verir. Arka plan iş parçacığında çağrılır. */
    private static final java.util.concurrent.atomic.AtomicBoolean SURUYOR = new java.util.concurrent.atomic.AtomicBoolean(false);

    static void indirVeKur(Context c, Durum d) {
        if (!SURUYOR.compareAndSet(false, true)) { d.bildir("Güncelleme zaten indiriliyor."); return; }
        try { indirVeKur0(c, d); } finally { SURUYOR.set(false); }
    }

    private static void indirVeKur0(Context c, Durum d) {
        Surum s = bekleyen(c);
        if (s == null) { d.bildir("Yeni sürüm yok."); return; }
        File apk = new File(c.getCacheDir(), "guncelleme.apk");
        try {
            d.bildir("İndiriliyor: " + s.surum + "…");
            indir(s.apk, apk);
            String ozet = sha256(apk);
            if (!ozet.equals(s.sha256)) {
                apk.delete();
                Kayit.log(c, "Güncelleme özeti tutmadı; kurulmadı.");
                d.bildir("İndirilen dosya doğrulanamadı; kurulmadı.");
                return;
            }
            PackageInstaller pi = c.getPackageManager().getPackageInstaller();
            PackageInstaller.SessionParams sp = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
            sp.setAppPackageName(c.getPackageName());
            int id = pi.createSession(sp);
            boolean verildi = false;
            try (PackageInstaller.Session ss = pi.openSession(id);
                 InputStream in = new FileInputStream(apk);
                 OutputStream out = ss.openWrite("seri", 0, apk.length())) {
                byte[] b = new byte[64 * 1024];
                int n;
                while ((n = in.read(b)) > 0) out.write(b, 0, n);
                ss.fsync(out);
                out.close();
                int bayrak = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
                PendingIntent sonuc = PendingIntent.getBroadcast(c, id, new Intent(c, GuncellemeAlici.class), bayrak);
                ss.commit(sonuc.getIntentSender());
                verildi = true;
            } finally {
                if (!verildi) pi.abandonSession(id);  // Yarım oturum kalmasın
            }
            Kayit.log(c, "Güncelleme yükleyiciye verildi: " + s.surum);
            d.bildir("Kurulum ekranı açılıyor…");
        } catch (Exception e) {
            Kayit.log(c, "Güncelleme kurulamadı: " + e.getClass().getSimpleName() + " " + e.getMessage());
            d.bildir("Güncelleme indirilemedi; internetini denetleyip yeniden dene.");
        } finally {
            apk.delete();  // Yükleyici kendi kopyasını aldı; 60 MB'a kadar dosya önbellekte kalmasın
        }
    }

    static String getir(String adres, int sinir) throws Exception {
        HttpURLConnection h = (HttpURLConnection) new URL(adres).openConnection();
        h.setConnectTimeout(15000);
        h.setReadTimeout(20000);
        h.setRequestProperty("User-Agent", ISTEMCI);
        if (h.getResponseCode() != 200) throw new IllegalStateException("HTTP " + h.getResponseCode());
        try (InputStream in = h.getInputStream()) {
            byte[] b = new byte[sinir];
            int toplam = 0, n;
            while (toplam < sinir && (n = in.read(b, toplam, sinir - toplam)) > 0) toplam += n;
            return new String(b, 0, toplam, StandardCharsets.UTF_8);
        }
    }

    private static void indir(String adres, File hedef) throws Exception {
        HttpURLConnection h = (HttpURLConnection) new URL(adres).openConnection();  // GitHub başka adrese yönlendirir (https → https)
        h.setInstanceFollowRedirects(true);
        h.setConnectTimeout(15000);
        h.setReadTimeout(30000);
        h.setRequestProperty("User-Agent", ISTEMCI);
        if (h.getResponseCode() != 200) throw new IllegalStateException("HTTP " + h.getResponseCode());
        try (InputStream in = h.getInputStream(); OutputStream out = new FileOutputStream(hedef)) {
            byte[] b = new byte[64 * 1024];
            long toplam = 0;
            int n;
            while ((n = in.read(b)) > 0) {
                toplam += n;
                if (toplam > APK_SINIRI) throw new IllegalStateException("dosya çok büyük");
                out.write(b, 0, n);
            }
        }
    }

    static String sha256(File f) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream in = new FileInputStream(f)) {
            byte[] b = new byte[64 * 1024];
            int n;
            while ((n = in.read(b)) > 0) md.update(b, 0, n);
        }
        StringBuilder s = new StringBuilder();
        for (byte x : md.digest()) s.append(String.format("%02x", x));
        return s.toString();
    }
}
