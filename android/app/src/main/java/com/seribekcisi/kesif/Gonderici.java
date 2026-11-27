package com.seribekcisi.kesif;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.KeyCharacterMap;
import android.view.KeyEvent;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputConnection;
import android.webkit.WebView;

import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Tek kişiye tek mesaj. Bilgisayar robotunun kuralları (seri.py):
 * - Ad listede TEK olmalı, açılan sohbetin başlığı adla aynı olmalı; @ad biliniyorsa o da tutmalı. Şüphede gönderme.
 * - Deneme sayacı Enter'dan ÖNCE yazılır (olaylar.enterOncesi).
 * - "Gitti" yalnız mesaj sohbette görünürse denir; yazı kutuda kalırsa kutu temizlenir ve hak geri verilir.
 * Yazma: Android giriş bağlantısı (27.11'de hem ekranlı hem kilitli denemede çalıştı), olmazsa üç yedek yol.
 */
final class Gonderici {
    interface Olaylar {
        void enterOncesi();
        void kesinGitmedi();
        void bitti(Gonderici g);
    }

    // Sonuç kodları
    static final String GITTI = "gitti", YOK = "sohbet_yok", CIFT = "ad_cift", BASLIK = "baslik_uyusmuyor",
            YAZILAMADI = "yazilamadi", GONDERILEMEDI = "gonderilemedi", BELIRSIZ = "mesaj_gorunmedi",
            UYARI = "teslim_uyarisi", DOGRULAMA = "dogrulama", LISTE = "liste_yuklenmedi", ZAMAN = "zaman_asimi";

    private static final String SOHBET = "[data-e2e=\"dm-new-conversation-item\"]";
    private static final String AD = "[data-e2e=\"dm-new-conversation-nickname\"]";
    private static final String BASLIK_S = "[data-e2e=\"dm-new-chat-nickname\"]";
    private static final String TANITICI = "[data-e2e=\"chat-uniqueid\"]";
    private static final String KUTU = "[data-e2e=\"message-input-area\"] [contenteditable=\"true\"]";
    private static final String MESAJ = "[data-e2e=\"dm-new-message-text\"]";
    private static final String OGE = "[data-e2e=\"dm-new-chat-item\"]";
    private static final String UYARI_S = "[data-e2e=\"dm-warning\"]";
    static final String JS_DOGRULAMA = "(function(){function g(e){return !!(e.offsetWidth||e.offsetHeight||e.getClientRects().length);}"
            + "var c=document.querySelectorAll('[id*=\"captcha\" i],[class*=\"captcha\" i]');for(var i=0;i<c.length;i++){if(g(c[i]))return true;}return false;})()";
    // 27.11 (0.7.1 kaydı): Arka plandaki tarayıcıda klavye bağlantısı açılmayabiliyor; execCommand('insertText') yazıyı
    // kutuya GÖRÜNÜR koyuyor ama Draft.js kendi durumuna almıyor, Enter boşa gidiyor. Draft.js'in dinlediği olaylar:
    // textInput (React onBeforeInput) ve paste (onPaste). "Yazıldı" yalnız Draft'ın kendi metin düğümünde görülürse denir.
    private static final String[] YOLLAR = {"Android giriş", "Draft yazı girişi olayı", "Draft yapıştırma olayı", "çok karakterli tuş"};
    /** Draft.js'in KABUL ettiği metin: data-text="true" düğümleri. Düz DOM metni yanıltır. */
    private static final String JS_DRAFT_METNI = "(function(){var k=document.querySelector('" + "[data-e2e=\"message-input-area\"] [contenteditable=\"true\"]"
            + "');if(!k)return '';var d=k.querySelectorAll('[data-text=\"true\"]');var s='';for(var i=0;i<d.length;i++)s+=d[i].textContent;return s.trim();})()";

    private final Context baglam;
    private final WebView w;
    final String ad, mesaj;
    private final String beklenenTanitici;
    private final boolean sayfayiYukle;
    private final Olaylar olaylar;
    private final Handler h = new Handler(Looper.getMainLooper());
    private final StringBuilder rapor = new StringBuilder();
    private int deneme = 0, onceki = -1, yol = 0, enterYolu = 0;
    private InputConnection ic;  // Yazının girdiği klavye bağlantısı; Enter da önce bununla verilir
    private long bitis;
    private boolean bitti = false;
    /** Enter'a basıldı mı: Basıldıysa "gitti" ya da "kesin gitmedi" dışındaki her sonuçta kişi o gün kilitlenir (kural 1). */
    boolean enterBasildi = false;
    String kod = "";
    String okunanTanitici = "";

    Gonderici(Context baglam, WebView w, String ad, String mesaj, String beklenenTanitici, boolean sayfayiYukle, Olaylar olaylar) {
        this.baglam = baglam;
        this.w = w;
        this.ad = ad.trim();
        this.mesaj = mesaj;
        this.beklenenTanitici = beklenenTanitici == null ? "" : beklenenTanitici.replace("@", "").trim();
        this.sayfayiYukle = sayfayiYukle;
        this.olaylar = olaylar;
    }

    String rapor() { return rapor.toString(); }

    private static String js(String s) { return JSONObject.quote(s); }

    void basla() {
        h.postDelayed(() -> bitir(ZAMAN, "Zaman aşımı (150 sn)."), 150000);
        if (sayfayiYukle) {
            w.loadUrl(Kesif.MESAJLAR);
            h.postDelayed(this::sohbetiBul, 15000);
        } else {
            h.postDelayed(this::sohbetiBul, 1500);
        }
    }

    private void sohbetiBul() {
        if (bitti) return;
        String kod = "(function(){var ad=" + js(ad) + ";var o=document.querySelectorAll('" + SOHBET + "');var es=[];"
                + "for(var i=0;i<o.length;i++){var n=o[i].querySelector('" + AD + "');if(n&&n.innerText.trim()===ad)es.push(o[i]);}"
                + "if(es.length===1)es[0].click();return JSON.stringify({toplam:o.length,eslesen:es.length,dogrulama:" + JS_DOGRULAMA + "});})()";
        w.evaluateJavascript(kod, v -> {
            JSONObject j = Kesif.coz(v);
            if (j != null && j.optBoolean("dogrulama")) { bitir(DOGRULAMA, "TikTok doğrulama istiyor."); return; }
            int toplam = j == null ? 0 : j.optInt("toplam");
            if (toplam == 0 && ++deneme < 5) { h.postDelayed(this::sohbetiBul, 5000); return; }
            int es = j == null ? 0 : j.optInt("eslesen");
            if (toplam == 0) { bitir(LISTE, "Sohbet listesi yüklenmedi."); return; }
            if (es == 0) { bitir(YOK, "Bu adla sohbet listede yok."); return; }
            if (es > 1) { bitir(CIFT, "Bu adla birden çok sohbet var; yanlış kişiye yazmamak için gönderilmedi."); return; }
            h.postDelayed(this::dogrulaVeYaz, 7000);
        });
    }

    private void dogrulaVeYaz() {
        if (bitti) return;
        String kod = "(function(){var b=document.querySelector('" + BASLIK_S + "');var u=document.querySelector('" + TANITICI + "');"
                + "var k=document.querySelector('" + KUTU + "');"
                + "return JSON.stringify({baslik:b?b.innerText.split('\\n')[0].trim():'',tanitici:u?u.innerText.trim():'',"
                + "kutu:!!k,kutu_metni:k?k.innerText.trim():'',mesaj_sayisi:document.querySelectorAll('" + MESAJ + "').length});})()";
        w.evaluateJavascript(kod, v -> {
            JSONObject j = Kesif.coz(v);
            if (j == null) { bitir(BASLIK, "Sohbet okunamadı."); return; }
            okunanTanitici = j.optString("tanitici").replace("@", "").trim();
            if (!ad.equals(j.optString("baslik"))) { bitir(BASLIK, "Açılan sohbet beklenen kişi değil; gönderilmedi."); return; }
            if (!beklenenTanitici.isEmpty() && !beklenenTanitici.equalsIgnoreCase(okunanTanitici)) {
                bitir(BASLIK, "Sohbetin @adı kayıtlı kişiyle tutmuyor; gönderilmedi."); return;
            }
            if (!j.optBoolean("kutu")) { bitir(YAZILAMADI, "Yazma kutusu yok."); return; }
            // Eski taslak: Tarayıcı komutuyla silmek Draft.js'i bozar (27.11 kanıtlandı). Gönderilmez; robot sayfayı yeniden yükler.
            if (!j.optString("kutu_metni").isEmpty()) { bitir(YAZILAMADI, "Sohbette yarım kalmış bir yazı var; karışmasın diye gönderilmedi. TikTok'tan o sohbetteki yazıyı sil."); return; }
            onceki = j.optInt("mesaj_sayisi");
            yaz();
        });
    }

    private void yaz() {
        if (bitti) return;
        if (yol >= YOLLAR.length) { temizleVeBitir(YAZILAMADI, "Mesaj hiçbir yolla kutuya yazılamadı; gönderilmedi."); return; }
        odakla(() -> {
            switch (yol) {
                case 0: {
                    ic = w.onCreateInputConnection(new EditorInfo());
                    boolean y = ic != null && ic.commitText(mesaj, 1);
                    satir("yazma 1 (Android giriş): bağlantı " + (ic != null ? "var" : "YOK") + ", commitText " + y);
                    h.postDelayed(this::denetle, 1200);
                    break;
                }
                case 1:
                    w.evaluateJavascript("(function(){var k=document.querySelector('" + KUTU + "');if(!k)return 'kutu yok';k.focus();"
                            + "var e=document.createEvent('TextEvent');e.initTextEvent('textInput',true,true,window," + js(mesaj) + ");"
                            + "return 'gönderildi:'+k.dispatchEvent(e);})()",
                            x -> { satir("yazma 2 (Draft yazı girişi olayı): " + metin(x)); h.postDelayed(this::denetle, 1200); });
                    break;
                case 2:
                    w.evaluateJavascript("(function(){var k=document.querySelector('" + KUTU + "');if(!k)return 'kutu yok';k.focus();"
                            + "var dt=new DataTransfer();dt.setData('text/plain'," + js(mesaj) + ");"
                            + "var e=new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true});"
                            + "return 'gönderildi:'+k.dispatchEvent(e);})()",
                            x -> { satir("yazma 3 (Draft yapıştırma olayı): " + metin(x)); h.postDelayed(this::denetle, 1200); });
                    break;
                default: {
                    boolean r = w.dispatchKeyEvent(new KeyEvent(SystemClock.uptimeMillis(), mesaj, KeyCharacterMap.VIRTUAL_KEYBOARD, 0));
                    satir("yazma 4 (çok karakterli tuş): " + r);
                    h.postDelayed(this::denetle, 1200);
                }
            }
        });
    }

    /** Android odağı + kutuya odak, imleç sona; klavye bağlantısı geç açılır, biraz beklenir. */
    private void odakla(Runnable sonra) {
        w.requestFocus();
        w.evaluateJavascript("(function(){var k=document.querySelector('" + KUTU + "');if(!k)return;k.click();k.focus();"
                + "var r=document.createRange();r.selectNodeContents(k);r.collapse(false);var s=getSelection();s.removeAllRanges();s.addRange(r);})()",
                v -> h.postDelayed(sonra, 800));
    }

    private void denetle() {
        if (bitti) return;
        w.evaluateJavascript(JS_DRAFT_METNI, v -> {
            String metin = metin(v);
            if (metin.equals(mesaj.trim())) {
                satir("yazıldı: " + YOLLAR[yol]);
                gonder();
            } else if (metin.isEmpty()) {
                satir("kutuda: boş");
                yol++;
                yaz();  // Temizlik YOK: execCommand Draft.js'i bozuyordu (0.7.2'de bütün yollar bu yüzden boşa gitti)
            } else {
                bitir(YAZILAMADI, "Kutuda beklenmeyen metin var; karışmasın diye gönderilmedi.");
            }
        });
    }

    private void gonder() {
        if (bitti) return;  // Süre dolduysa Enter basılmaz (denetim 27.11 bulgu 6)
        olaylar.enterOncesi();  // Kural 1: Sayaç Enter'dan ÖNCE (bir kez; yedek Enter'lar aynı denemedir)
        enterBasildi = true;
        enterVer();
    }

    /**
     * Enter yolları: 1) yazının girdiği klavye bağlantısının Enter'ı, 2) tarayıcıya Android tuşu, 3) sayfadaki gönder
     * düğmesi. Bir sonrakine YALNIZ yazı hâlâ kutudaysa geçilir: Yazı kutudaysa mesaj gitmemiştir, ikinci mesaj olmaz.
     */
    private void enterVer() {
        if (bitti) return;
        long t = SystemClock.uptimeMillis();
        KeyEvent asagi = new KeyEvent(t, t, KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_ENTER, 0);
        KeyEvent yukari = new KeyEvent(t, t + 50, KeyEvent.ACTION_UP, KeyEvent.KEYCODE_ENTER, 0);
        if (enterYolu == 0 && ic == null) enterYolu = 1;
        if (enterYolu == 0) {
            boolean a = ic.sendKeyEvent(asagi), b = ic.sendKeyEvent(yukari);
            satir("Enter 1 (klavye bağlantısı): " + (a && b));
        } else if (enterYolu == 1) {
            w.requestFocus();
            boolean a = w.dispatchKeyEvent(asagi), b = w.dispatchKeyEvent(yukari);
            satir("Enter 2 (tarayıcıya tuş): " + (a && b));
        } else {
            w.evaluateJavascript("(function(){var k=document.querySelector('" + KUTU + "');if(!k)return 'kutu yok';"
                    + "var alan=k.closest('[data-e2e=\"message-input-area\"]')||k.parentElement;var kap=alan.parentElement||alan;"
                    + "var adaylar=kap.querySelectorAll('[data-e2e*=\"send\" i],[aria-label*=\"send\" i],[aria-label*=\"gönder\" i]');var es=[];"
                    + "for(var i=0;i<adaylar.length;i++){var d=adaylar[i];if(d.contains(k)||k.contains(d))continue;"
                    + "var e=(d.getAttribute('data-e2e')||'')+' '+(d.getAttribute('aria-label')||'');"
                    + "if(/gift|gif|sticker|hediye|çıkartma|emoji|image|resim|foto/i.test(e))continue;"
                    + "if(!(d.offsetWidth||d.offsetHeight||d.getClientRects().length))continue;es.push([d,e]);}"
                    // Şüphede tıklama yok (kural 2): Tam bir görünür eşleşme olmalı
                    + "if(es.length!==1)return 'gönder düğmesi tek değil ('+es.length+'), tıklanmadı';es[0][0].click();return 'tıklandı: '+es[0][1].trim();})()",
                    v -> satir("Enter 3 (gönder düğmesi): " + metin(v)));
        }
        bitis = SystemClock.uptimeMillis() + (enterYolu < 2 ? 6000 : 15000);
        h.postDelayed(this::gittiMi, 1500);
    }

    /**
     * seri.py _mesaj_gorundu ile aynı: Yeni öge varsa metin yenilerin içinde aranır (karşı taraf o an yazmış olabilir);
     * uzun sohbette sayı artmayabilir, o zaman kutunun boşalması ve son öge birlikte aranır. İkisinde de kutu boş olmalı
     * (karşı taraf aynı emojiyi yazarsa yanlış "gitti" denmesin).
     */
    private void gittiMi() {
        if (bitti) return;
        String kod = "(function(){var m=document.querySelectorAll('" + MESAJ + "');var k=document.querySelector('" + KUTU + "');"
                + "var onceki=" + onceki + ",ms=" + js(mesaj.trim()) + ",yeni=false,son=false;"
                + "for(var i=Math.max(onceki,m.length-5);i<m.length;i++){if(m[i].innerText.indexOf(ms)>=0)yeni=true;}"
                + "if(m.length)son=m[m.length-1].innerText.indexOf(ms)>=0;"
                + "var o=document.querySelectorAll('" + OGE + "');var u=o.length?o[o.length-1].querySelector('" + UYARI_S + " svg'):null;"
                + "return JSON.stringify({sayi:m.length,yeni:yeni,son:son,kutu:k?k.innerText.trim():'',uyari:!!u});})()";
        w.evaluateJavascript(kod, v -> {
            JSONObject j = Kesif.coz(v);
            boolean kutuBos = j != null && j.optString("kutu").isEmpty();
            boolean izVar = j != null && ((j.optInt("sayi") > onceki && j.optBoolean("yeni")) || (j.optInt("sayi") > 0 && j.optBoolean("son")));
            boolean gorundu = kutuBos && izVar;
            boolean kutudaKaldi = j != null && j.optString("kutu").equals(mesaj.trim());
            if (gorundu) {
                if (j.optBoolean("uyari")) { bitir(UYARI, "Mesajın yanında TikTok uyarısı var; gitmemiş olabilir."); return; }
                satir("gitti (Enter yolu " + (enterYolu + 1) + ")");
                bitir(GITTI, null);
            } else if (SystemClock.uptimeMillis() < bitis) {
                h.postDelayed(this::gittiMi, 1000);
            } else if (izVar) {
                // Mesaj sohbette görünüyor ama kutu boşalmadı: Gitmiş olabilir; bir daha Enter yok, hak geri verilmez (denetim 27.11)
                bitir(BELIRSIZ, "Mesaj sohbette görünüyor ama kutu boşalmadı; gitmiş olabilir.");
            } else if (kutudaKaldi && enterYolu < 2) {
                enterYolu++;  // Yazı kutuda ve sohbette iz yok: Mesaj gitmedi, sıradaki Enter yolu denenir
                enterVer();
            } else if (kutudaKaldi) {
                olaylar.kesinGitmedi();  // Metin kutuda, sohbette iz yok: Kesin gitmedi, hak yanmasın
                kesinGitmedi = true;
                temizleVeBitir(GONDERILEMEDI, "Enter işe yaramadı, mesaj kutuda kaldı.");
            } else {
                bitir(BELIRSIZ, "Kutu boşaldı ama mesaj sohbette görülemedi; gitmiş olabilir.");
            }
        });
    }

    /** Kutuya dokunulmaz (tarayıcı komutu Draft.js'i bozar); robot sıradaki kişide sayfayı yeniden yükler, taslak da gider. */
    private void temizleVeBitir(String k, String neden) { bitir(k, neden); }

    private void bitir(String k, String neden) {
        if (bitti) return;
        bitti = true;
        kod = k;
        h.removeCallbacksAndMessages(null);
        if (neden != null) satir(neden);
        olaylar.bitti(this);
    }

    private void satir(String s) { rapor.append(s).append('\n'); }

    boolean kesinGitmedi = false;

    /** Robot süre sınırında süren gönderimi durdurur: Sonradan Enter basılmasın. */
    void iptal() {
        if (bitti) return;
        bitti = true;
        kod = ZAMAN;
        h.removeCallbacksAndMessages(null);
    }

    boolean bittiMi() { return bitti; }

    static String metin(String jsDegeri) {
        try { return new JSONArray("[" + jsDegeri + "]").getString(0).trim(); } catch (Exception e) { return ""; }
    }
}
