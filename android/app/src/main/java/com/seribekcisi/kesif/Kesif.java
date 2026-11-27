package com.seribekcisi.kesif;

import android.app.KeyguardManager;
import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.os.PowerManager;
import android.webkit.CookieManager;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/**
 * W1 keşfi: TikTok'un masaüstü mesaj sayfasını OKUR. Hiçbir şey yazmaz, Enter'a basmaz, mesaj göndermez.
 * Yaptığı tek etkileşim ilk sohbete dokunmaktır (başlıktaki @ad yalnız açık sohbette görünür).
 * Seçiciler bilgisayar robotuyla aynıdır (seri.py VARSAYILAN_SECICILER).
 */
final class Kesif {
    interface Sonuc { void bitti(String rapor); }

    /** Telefondaki Chrome'un "Masaüstü sitesi" seçeneğinin yaptığının aynısı. */
    static final String MASAUSTU_UA =
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";
    static final String MESAJLAR = "https://www.tiktok.com/messages";

    private static final String JS_LISTE = "(function(){"
            + "function gor(e){return !!(e.offsetWidth||e.offsetHeight||e.getClientRects().length);}"
            + "var o=document.querySelectorAll('[data-e2e=\"dm-new-conversation-item\"]');"
            + "var a=document.querySelectorAll('[data-e2e=\"dm-new-conversation-nickname\"]');"
            + "var dolu=0;for(var i=0;i<a.length;i++){if(a[i].innerText.trim())dolu++;}"
            + "var c=0,cs=document.querySelectorAll('[id*=\"captcha\" i],[class*=\"captcha\" i]');"
            + "for(var j=0;j<cs.length;j++){if(gor(cs[j]))c++;}"
            + "return JSON.stringify({adres:location.href.split('?')[0],sohbet:o.length,ad_dolu:dolu,dogrulama:c,"
            + "ilk_ad:a.length?a[0].innerText.trim():'',gorunurluk:document.visibilityState});})()";
    private static final String JS_AC = "(function(){var o=document.querySelector('[data-e2e=\"dm-new-conversation-item\"]');"
            + "if(o){o.click();return 'tamam';}return 'yok';})()";
    private static final String JS_BASLIK = "(function(){"
            + "var b=document.querySelector('[data-e2e=\"dm-new-chat-nickname\"]');"
            + "var u=document.querySelectorAll('[data-e2e=\"chat-uniqueid\"]');"
            + "var k=document.querySelector('[data-e2e=\"message-input-area\"] [contenteditable=\"true\"]');"
            + "return JSON.stringify({baslik:b?b.innerText.trim():'',tanitici:u.length?u[0].innerText.trim():'',"
            + "tanitici_sayisi:u.length,yazma_kutusu:!!k});})()";

    private final Context baglam;
    private final WebView w;
    private final String etiket;
    private final Sonuc sonuc;
    private final Handler h = new Handler(Looper.getMainLooper());
    private final StringBuilder rapor = new StringBuilder();
    private int deneme = 0;
    private boolean bitti = false;

    Kesif(Context baglam, WebView w, String etiket, Sonuc sonuc) {
        this.baglam = baglam;
        this.w = w;
        this.etiket = etiket;
        this.sonuc = sonuc;
    }

    static void ayarla(WebView w) {
        w.getSettings().setJavaScriptEnabled(true);
        w.getSettings().setDomStorageEnabled(true);
        w.getSettings().setUseWideViewPort(true);
        w.getSettings().setLoadWithOverviewMode(true);
        w.getSettings().setUserAgentString(MASAUSTU_UA);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(w, true);
        w.setWebViewClient(new WebViewClient());
    }

    void basla() {
        satir("[" + etiket + "] başladı " + saat());
        satir(kilitDurumu());
        w.loadUrl(MESAJLAR);
        h.postDelayed(this::listeyiOku, 15000);
        h.postDelayed(() -> bitir("ZAMAN AŞIMI: 120 sn içinde bitmedi"), 120000);
    }

    private void listeyiOku() {
        if (bitti) return;
        w.evaluateJavascript(JS_LISTE, v -> {
            JSONObject j = coz(v);
            int sohbet = j == null ? 0 : j.optInt("sohbet");
            if (sohbet == 0 && ++deneme < 5) {
                h.postDelayed(this::listeyiOku, 5000);  // Liste geç gelebilir
                return;
            }
            if (j == null) { bitir("Sayfa okunamadı: " + v); return; }
            satir("adres: " + j.optString("adres"));
            satir("sohbet sayısı: " + sohbet + " (adı dolu: " + j.optInt("ad_dolu") + ")");
            satir("ilk sohbetin adı: " + maskele(j.optString("ilk_ad")));
            satir("doğrulama ekranı: " + (j.optInt("dogrulama") > 0 ? "VAR" : "yok"));
            satir("sayfa görünürlüğü: " + j.optString("gorunurluk"));
            if (sohbet == 0) { bitir("Sohbet listesi gelmedi."); return; }
            w.evaluateJavascript(JS_AC, x -> h.postDelayed(this::basligiOku, 7000));
        });
    }

    private void basligiOku() {
        if (bitti) return;
        w.evaluateJavascript(JS_BASLIK, v -> {
            JSONObject j = coz(v);
            if (j == null) { bitir("Başlık okunamadı: " + v); return; }
            String t = j.optString("tanitici");
            satir("açılan sohbet başlığı: " + maskele(j.optString("baslik")));
            satir("başlıkta @ad: " + (t.isEmpty() ? "YOK" : "okundu " + maskele(t))
                    + " (sayfada " + j.optInt("tanitici_sayisi") + " tane)");
            satir("yazma kutusu: " + (j.optBoolean("yazma_kutusu") ? "var (dokunulmadı)" : "YOK"));
            bitir(null);
        });
    }

    private void bitir(String hata) {
        if (bitti) return;
        bitti = true;
        h.removeCallbacksAndMessages(null);
        if (hata != null) satir(hata);
        satir(kilitDurumu());
        satir("[" + etiket + "] bitti " + saat());
        sonuc.bitti(rapor.toString());
    }

    private String kilitDurumu() { return kilit(baglam); }

    static String kilit(Context baglam) {
        KeyguardManager k = (KeyguardManager) baglam.getSystemService(Context.KEYGUARD_SERVICE);
        PowerManager p = (PowerManager) baglam.getSystemService(Context.POWER_SERVICE);
        return "ekran kilitli: " + (k.isKeyguardLocked() ? "EVET" : "hayır")
                + " · ekran açık: " + (p.isInteractive() ? "evet" : "HAYIR");
    }

    private void satir(String s) { rapor.append(s).append('\n'); }

    static String saat() { return new SimpleDateFormat("HH:mm:ss", Locale.ROOT).format(new Date()); }

    /** evaluateJavascript sonucu JSON metninin kendisi tırnaklı gelir: önce metne, sonra nesneye çevrilir. */
    static JSONObject coz(String v) {
        try {
            return new JSONObject(new JSONArray("[" + v + "]").getString(0));
        } catch (Exception e) {
            return null;
        }
    }

    /** Arkadaş adı telefondan çıkmasın: Rapor kopyalanıp paylaşılabilir. */
    static String maskele(String s) {
        if (s == null || s.isEmpty()) return "(boş)";
        int ilk = s.codePointAt(0);
        String bas = (ilk == '@' && s.length() > 1) ? "@" + new String(Character.toChars(s.codePointAt(1))) : new String(Character.toChars(ilk));
        return bas + "*** (" + s.codePointCount(0, s.length()) + " karakter)";
    }
}
