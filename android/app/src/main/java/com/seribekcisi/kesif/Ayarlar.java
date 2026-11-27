package com.seribekcisi.kesif;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Arkadaş listesi ve ayarlar. Biçim bilgisayar robotunun ayarlar.json'uyla uyumludur (içe aktarılabilir):
 * {"arkadaslar": {"Ad": ["mesaj", ...]}, "emojiler": [...]}; telefona özel: "taniticiler" (ad -> @ad ya da sayısal kimlik; profil anahtarı), "otomatik", "risk_onay".
 * Android'e bağlı değildir (birim testli).
 */
final class Ayarlar {
    static final int KISI_SINIRI = 20;  // Robot seri korur, toplu mesaj aracı değildir (kural 11)
    static final List<String> VARSAYILAN_EMOJILER = Arrays.asList("🔥", "👋", "✨", "😄", "🫶", "⭐", "🙌", "😎");

    final LinkedHashMap<String, List<String>> arkadaslar = new LinkedHashMap<>();
    final List<String> emojiler = new ArrayList<>(VARSAYILAN_EMOJILER);
    final Map<String, String> taniticiler = new LinkedHashMap<>();
    boolean otomatik = false;
    boolean riskOnay = false;

    List<String> kisiler() { return new ArrayList<>(arkadaslar.keySet()); }

    /** Kişiye özel mesajlar; yoksa ortak emojiler. */
    List<String> mesajlar(String ad) {
        List<String> m = arkadaslar.get(ad);
        if (m != null && !m.isEmpty()) return m;
        return emojiler.isEmpty() ? VARSAYILAN_EMOJILER : emojiler;  // Boş liste gönderimi çökertmesin
    }

    /** Listeyi seçimle değiştirir: Kalanların mesajları ve @adları korunur, çıkanlarınki silinir. */
    void listeyiKoy(List<String> secilen) {
        if (secilen.size() > KISI_SINIRI) throw new IllegalArgumentException("En çok " + KISI_SINIRI + " kişi seçilebilir.");
        LinkedHashMap<String, List<String>> yeni = new LinkedHashMap<>();
        for (String a : secilen) {
            List<String> m = arkadaslar.get(a);
            yeni.put(a, m == null ? new ArrayList<>() : m);
        }
        arkadaslar.clear();
        arkadaslar.putAll(yeni);
        taniticiler.keySet().retainAll(arkadaslar.keySet());
    }

    /** Kişi adını değiştirdiyse kayıt yeni ada taşınır (sıra, mesajlar, @ad korunur). Yeni ad listede başkasınınsa taşınmaz. */
    boolean adDegistir(String eski, String yeni) {
        if (!arkadaslar.containsKey(eski) || arkadaslar.containsKey(yeni) || yeni.trim().isEmpty()) return false;
        LinkedHashMap<String, List<String>> yeniListe = new LinkedHashMap<>();
        for (Map.Entry<String, List<String>> e : arkadaslar.entrySet()) {
            yeniListe.put(e.getKey().equals(eski) ? yeni : e.getKey(), e.getValue());
        }
        arkadaslar.clear();
        arkadaslar.putAll(yeniListe);
        String t = taniticiler.remove(eski);
        taniticiler.remove(yeni);
        if (t != null) taniticiler.put(yeni, t);
        return true;
    }

    // ---- JSON ----

    static Ayarlar coz(String json) throws JSONException {
        Ayarlar a = new Ayarlar();
        if (json == null || json.trim().isEmpty()) return a;
        JSONObject o = new JSONObject(json);
        JSONObject ark = o.optJSONObject("arkadaslar");
        if (ark != null) {
            Iterator<String> it = ark.keys();
            while (it.hasNext()) {
                String ad = it.next();
                JSONArray m = ark.optJSONArray(ad);
                if (m == null) throw new JSONException("'" + ad + "' için mesajlar liste olmalı.");
                a.arkadaslar.put(ad, metinler(m));
            }
        }
        if (a.arkadaslar.size() > KISI_SINIRI) throw new JSONException("En çok " + KISI_SINIRI + " kişi olabilir.");
        JSONArray e = o.optJSONArray("emojiler");
        if (e != null && e.length() > 0) {
            a.emojiler.clear();
            a.emojiler.addAll(metinler(e));
        }
        // Bilgisayardaki sayısal kimlikler de anahtar olur: tiktok.com/@<kimlik> kişinin güncel profiline yönlenir.
        JSONObject k = o.optJSONObject("kimlikler");
        if (k != null) {
            Iterator<String> it = k.keys();
            while (it.hasNext()) {
                String ad = it.next();
                if (a.arkadaslar.containsKey(ad)) a.taniticiler.put(ad, k.optString(ad));
            }
        }
        JSONObject t = o.optJSONObject("taniticiler");
        if (t != null) {
            Iterator<String> it = t.keys();
            while (it.hasNext()) {
                String ad = it.next();
                if (a.arkadaslar.containsKey(ad)) a.taniticiler.put(ad, t.optString(ad));
            }
        }
        a.otomatik = o.optBoolean("otomatik", false);
        a.riskOnay = o.optBoolean("risk_onay", false);
        return a;
    }

    /** Bilgisayardaki ayarlar.json içe aktarılır: Yalnız arkadaşlar ve mesajlar alınır (otomatik kapalı kalır). */
    void iceAktar(String json) throws JSONException {
        Ayarlar g = coz(json);
        if (g.arkadaslar.isEmpty()) throw new JSONException("Dosyada arkadaş listesi yok.");
        arkadaslar.clear();
        arkadaslar.putAll(g.arkadaslar);
        emojiler.clear();
        emojiler.addAll(g.emojiler);
        taniticiler.clear();
        taniticiler.putAll(g.taniticiler);
    }

    String json() {
        try {
            JSONObject o = new JSONObject();
            JSONObject ark = new JSONObject();
            for (Map.Entry<String, List<String>> e : arkadaslar.entrySet()) ark.put(e.getKey(), new JSONArray(e.getValue()));
            o.put("arkadaslar", ark);
            o.put("emojiler", new JSONArray(emojiler));
            o.put("taniticiler", new JSONObject(taniticiler));
            o.put("otomatik", otomatik);
            o.put("risk_onay", riskOnay);
            return o.toString();
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
    }

    private static List<String> metinler(JSONArray a) throws JSONException {
        List<String> l = new ArrayList<>();
        for (int i = 0; i < a.length(); i++) {
            Object x = a.get(i);
            if (!(x instanceof String)) throw new JSONException("Mesajlar metin olmalı.");
            if (!((String) x).trim().isEmpty()) l.add((String) x);
        }
        return l;
    }
}
