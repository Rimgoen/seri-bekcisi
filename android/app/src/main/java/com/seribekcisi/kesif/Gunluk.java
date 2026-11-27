package com.seribekcisi.kesif;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Bir günün gönderim kaydı. Android'e bağlı değildir (birim testli). Bilgisayar robotunun kuralları (seri.py):
 * - Kural 1: Deneme sayacı Enter'dan ÖNCE artar; kişi başı günde en çok DENEME_SINIRI deneme. "Gitti" hemen yazılır.
 * - Ad taşınırken bugünkü kayıtta iki ad birden tutulur: Taşıma yarıda kalsa da ikinci mesaj gitmez.
 */
final class Gunluk {
    static final int DENEME_SINIRI = 2;

    String gun = "";
    String hedef = "";       // Bugünün rastgele hedef saati, "HH:mm"
    String sonGun = "";      // Herkese gittiği son gün
    final Set<String> giden = new LinkedHashSet<>();
    final Map<String, Integer> deneme = new HashMap<>();

    /** Gün değiştiyse kayıt sıfırlanır (sonGun korunur). */
    void gunuAyarla(String bugun) {
        if (!bugun.equals(gun)) {
            gun = bugun;
            hedef = "";
            giden.clear();
            deneme.clear();
        }
    }

    int deneme(String ad) {
        Integer d = deneme.get(ad);
        return d == null ? 0 : d;
    }

    /** Bugün gitmemiş ve deneme hakkı kalmış kişiler, listedeki sırayla. */
    List<String> gidecekler(List<String> kisiler) {
        List<String> l = new ArrayList<>();
        for (String k : kisiler) if (!giden.contains(k) && deneme(k) < DENEME_SINIRI) l.add(k);
        return l;
    }

    /** Hakkı bitmiş ama gittiği görülmemiş kişiler: Mesaj gitmiş olabilir, telefondan bakılmalı. */
    List<String> kilitliler(List<String> kisiler) {
        List<String> l = new ArrayList<>();
        for (String k : kisiler) if (!giden.contains(k) && deneme(k) >= DENEME_SINIRI) l.add(k);
        return l;
    }

    List<String> eksikler(List<String> kisiler) {
        List<String> l = new ArrayList<>();
        for (String k : kisiler) if (!giden.contains(k)) l.add(k);
        return l;
    }

    void denemeArtir(String ad) { deneme.put(ad, deneme(ad) + 1); }

    void denemeAzalt(String ad) { deneme.put(ad, Math.max(0, deneme(ad) - 1)); }

    void gitti(String ad) { giden.add(ad); }

    /** Mesaj gitmiş olabilir ama görülemedi: Bugün bir daha denenmez (ikinci mesaj gitmesin), "telefondan bak" denir. */
    void kilitle(String ad) { deneme.put(ad, Math.max(deneme(ad), DENEME_SINIRI)); }

    boolean tamam(List<String> kisiler) { return !kisiler.isEmpty() && giden.containsAll(kisiler); }

    /** Ad değişince bugünkü kayıt yeni ada da yazılır; eski ad da kalır. */
    void adTasi(String eski, String yeni) {
        if (giden.contains(eski)) giden.add(yeni);
        if (deneme.containsKey(eski)) deneme.put(yeni, Math.max(deneme(yeni), deneme(eski)));
    }
}
