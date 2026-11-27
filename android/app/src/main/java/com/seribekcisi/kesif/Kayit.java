package com.seribekcisi.kesif;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Iterator;
import java.util.Locale;

/** Telefondaki kalıcı kayıtlar: ayarlar, günlük gönderim kaydı, olay günlüğü (seri.log). Hepsi yalnız bu telefonda. */
final class Kayit {
    private static final long LOG_SINIRI = 200_000;

    private static SharedPreferences p(Context c) { return c.getSharedPreferences("seri", Context.MODE_PRIVATE); }

    static String bugun() { return new SimpleDateFormat("yyyy-MM-dd", Locale.ROOT).format(new Date()); }

    static synchronized Ayarlar ayarlar(Context c) {
        try {
            return Ayarlar.coz(p(c).getString("ayarlar", ""));
        } catch (Exception e) {
            log(c, "Ayarlar okunamadı: " + e.getMessage());
            return new Ayarlar();
        }
    }

    static synchronized void ayarlariYaz(Context c, Ayarlar a) { p(c).edit().putString("ayarlar", a.json()).commit(); }

    static synchronized Gunluk gunluk(Context c) {
        Gunluk g = new Gunluk();
        try {
            JSONObject o = new JSONObject(p(c).getString("gunluk", "{}"));
            g.gun = o.optString("gun");
            g.hedef = o.optString("hedef");
            g.sonGun = o.optString("son_gun");
            JSONArray gd = o.optJSONArray("giden");
            if (gd != null) for (int i = 0; i < gd.length(); i++) g.giden.add(gd.getString(i));
            JSONObject d = o.optJSONObject("deneme");
            if (d != null) {
                Iterator<String> it = d.keys();
                while (it.hasNext()) { String k = it.next(); g.deneme.put(k, d.optInt(k)); }
            }
        } catch (Exception e) {
            log(c, "Günlük kayıt okunamadı: " + e.getMessage());
        }
        return g;
    }

    /** commit(): Diske yazılmadan dönmez. "Gitti" kaydı kaybolursa ikinci mesaj gider (kural 1). */
    static synchronized void gunlukYaz(Context c, Gunluk g) {
        try {
            JSONObject o = new JSONObject();
            o.put("gun", g.gun);
            o.put("hedef", g.hedef);
            o.put("son_gun", g.sonGun);
            o.put("giden", new JSONArray(g.giden));
            o.put("deneme", new JSONObject(g.deneme));
            p(c).edit().putString("gunluk", o.toString()).commit();
        } catch (Exception e) {
            log(c, "Günlük kayıt yazılamadı: " + e.getMessage());
        }
    }

    /** Taze oku, değiştir, yaz (tek kapı): Uzun çalışan robot eski kopyayla başkasının değişikliğini ezmesin. */
    static synchronized Gunluk gunlukDegistir(Context c, java.util.function.Consumer<Gunluk> f) {
        Gunluk g = gunluk(c);
        f.accept(g);
        gunlukYaz(c, g);
        return g;
    }

    static synchronized Ayarlar ayarDegistir(Context c, java.util.function.Consumer<Ayarlar> f) {
        Ayarlar a = ayarlar(c);
        f.accept(a);
        ayarlariYaz(c, a);
        return a;
    }

    static synchronized void log(Context c, String s) {
        try {
            File f = new File(c.getFilesDir(), "seri.log");
            if (f.length() > LOG_SINIRI) {
                byte[] b = Files.readAllBytes(f.toPath());
                Files.write(f.toPath(), java.util.Arrays.copyOfRange(b, b.length / 2, b.length));
            }
            String satir = new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.ROOT).format(new Date()) + " " + s + "\n";
            try (FileOutputStream o = new FileOutputStream(f, true)) { o.write(satir.getBytes(StandardCharsets.UTF_8)); }
        } catch (Exception ignored) { }
    }

    /** Rastgele kurulum numarası (8 onaltılık): Geri bildirimde aynı kişinin mesajlarını gruplamak için; kimliği açık etmez. */
    static synchronized String kurulum(Context c) {
        String k = p(c).getString("kurulum", "");
        if (!k.matches("[0-9a-f]{8}")) {
            k = String.format("%08x", new java.security.SecureRandom().nextInt());
            p(c).edit().putString("kurulum", k).apply();
        }
        return k;
    }

    static long sonraki(Context c) { return p(c).getLong("sonraki", 0); }

    static void sonrakiYaz(Context c, long t) { p(c).edit().putLong("sonraki", t).apply(); }

    static boolean dogrulama(Context c) { return p(c).getBoolean("dogrulama", false); }

    static void dogrulamaYaz(Context c, boolean v) { p(c).edit().putBoolean("dogrulama", v).apply(); }

    static String logSon(Context c, int satirSayisi) {
        try {
            File f = new File(c.getFilesDir(), "seri.log");
            if (!f.exists()) return "(kayıt boş)";
            String[] s = new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8).split("\n");
            StringBuilder b = new StringBuilder();
            for (int i = Math.max(0, s.length - satirSayisi); i < s.length; i++) b.append(s[i]).append('\n');
            return b.toString();
        } catch (Exception e) {
            return "(kayıt okunamadı)";
        }
    }
}
