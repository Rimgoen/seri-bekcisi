package com.seribekcisi.kesif;

import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.webkit.WebView;

import org.json.JSONObject;

/**
 * Adı değişen kişiyi bulmak için profil sorgusu: tiktok.com/@<anahtar> (anahtar @ad ya da sayısal kimlik; kimlik güncel
 * profile yönlenir). Profilin gömülü verisinden güncel görünen ad ve @ad okunur. Tahmin yok: Okunamazsa null.
 */
final class ProfilSorgu {
    static final class Profil {
        String ad = "", tanitici = "";
        boolean dogrulama;
    }

    interface Sonuc { void bitti(Profil p); }

    private static final String JS = "(function(){var d=" + Gonderici.JS_DOGRULAMA + ";"
            + "var e=document.getElementById('__UNIVERSAL_DATA_FOR_REHYDRATION__');var r={dogrulama:d,ad:'',t:''};"
            + "if(e){try{var u=JSON.parse(e.textContent).__DEFAULT_SCOPE__['webapp.user-detail'].userInfo.user;"
            + "r.ad=(u.nickname||'').trim();r.t=u.uniqueId||'';}catch(x){}}return JSON.stringify(r);})()";

    static void sorgula(WebView w, String anahtar, Sonuc s0) {
        Handler h = new Handler(Looper.getMainLooper());
        boolean[] bitti = {false};
        Sonuc s = p -> { if (!bitti[0]) { bitti[0] = true; s0.bitti(p); } };  // Tek sonuç; zaman aşımıyla yarışmasın
        h.postDelayed(() -> s.bitti(null), 25000);  // Denetim 27.11 bulgu 5: Yanıt hiç dönmezse robot takılmasın
        w.loadUrl("https://www.tiktok.com/@" + Uri.encode(anahtar.replace("@", "").trim()));
        h.postDelayed(() -> w.evaluateJavascript(JS, v -> {
            JSONObject j = Kesif.coz(v);
            Profil p = new Profil();
            if (j != null) {
                p.dogrulama = j.optBoolean("dogrulama");
                p.ad = j.optString("ad");
                p.tanitici = j.optString("t");
            }
            s.bitti(p.ad.isEmpty() || p.tanitici.isEmpty() ? (p.dogrulama ? p : null) : p);
        }), 9000);
    }
}
