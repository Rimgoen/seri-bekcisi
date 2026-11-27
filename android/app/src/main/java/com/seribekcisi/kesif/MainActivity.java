package com.seribekcisi.kesif;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.NotificationManager;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.PowerManager;
import android.provider.Settings;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.Date;
import java.util.List;
import java.util.Locale;

/**
 * Seri Bekçisi (telefon). Arayüz uygulamanın kendi sayfasıdır (assets/arayuz.html); Android'e yalnız "Seri" köprüsüyle
 * konuşur. Köprü YALNIZ bu yerel sayfaya açılır; TikTok sayfasının köprüye erişimi yoktur. Gönderim arka plandaki
 * servistedir; TikTok ekranı yalnız giriş ve doğrulama için açılır.
 */
public class MainActivity extends Activity {
    private static final int ICE_AKTAR = 7;
    private static final String ARAYUZ = "file:///android_asset/arayuz.html";
    private WebView arayuz, tiktok;
    private LinearLayout tiktokKatman;

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        getWindow().setStatusBarColor(Color.rgb(11, 10, 16));
        getWindow().setNavigationBarColor(Color.rgb(11, 10, 16));
        if (Build.VERSION.SDK_INT >= 33) requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);

        FrameLayout kok = new FrameLayout(this);
        kok.setBackgroundColor(Color.rgb(11, 10, 16));
        if (Build.VERSION.SDK_INT >= 30) {
            kok.setOnApplyWindowInsetsListener((v, ic) -> {
                Insets s = ic.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.ime());
                v.setPadding(s.left, s.top, s.right, s.bottom);
                return WindowInsets.CONSUMED;
            });
        }

        arayuz = new WebView(this);
        arayuz.setBackgroundColor(Color.rgb(11, 10, 16));
        arayuz.getSettings().setJavaScriptEnabled(true);
        arayuz.getSettings().setDomStorageEnabled(true);
        arayuz.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) { return true; }  // Arayüz başka yere gitmez
        });
        arayuz.addJavascriptInterface(new Kopru(), "Seri");
        kok.addView(arayuz, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        // TikTok ekranı: giriş ve doğrulama. Köprü yok.
        tiktokKatman = new LinearLayout(this);
        tiktokKatman.setOrientation(LinearLayout.VERTICAL);
        tiktokKatman.setBackgroundColor(Color.rgb(11, 10, 16));
        LinearLayout ust = new LinearLayout(this);
        ust.setGravity(Gravity.CENTER_VERTICAL);
        ust.setPadding(16, 8, 16, 8);
        Button geri = new Button(this);
        geri.setText("← Seri Bekçisi");
        geri.setAllCaps(false);
        geri.setOnClickListener(v -> tiktokKapat());
        ust.addView(geri);
        TextView ipucu = new TextView(this);
        ipucu.setText("  Giriş yap ya da doğrulamayı çöz");
        ipucu.setTextColor(Color.rgb(166, 157, 184));
        ust.addView(ipucu);
        tiktokKatman.addView(ust);
        tiktok = new WebView(this);
        Kesif.ayarla(tiktok);
        tiktokKatman.addView(tiktok, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        tiktokKatman.setVisibility(View.GONE);
        kok.addView(tiktokKatman, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        setContentView(kok);
        tiktok.loadUrl(Kesif.MESAJLAR);  // Liste okumak için arka planda hazır dursun
        arayuz.loadUrl(ARAYUZ);
        riskOnayi();
    }

    @Override
    protected void onResume() {
        super.onResume();
        // Güncelleme var mı (en çok 6 saatte bir ağa çıkar); arayüz 2 sn'de bir durumu okuyup kartı gösterir.
        new Thread(() -> Guncelleme.kontrolEt(getApplicationContext(), false)).start();
    }

    @Override
    protected void onPause() {
        super.onPause();
        CookieManager.getInstance().flush();  // Arka plandaki tarayıcı aynı girişi kullansın
    }

    private void tiktokAc() {
        tiktokKatman.setVisibility(View.VISIBLE);
        if (tiktok.getUrl() == null || !tiktok.getUrl().contains("/messages")) tiktok.loadUrl(Kesif.MESAJLAR);
    }

    private void tiktokKapat() {
        tiktokKatman.setVisibility(View.GONE);
        CookieManager.getInstance().flush();
        Kayit.dogrulamaYaz(this, false);
    }

    private void js(String kod) { runOnUiThread(() -> arayuz.evaluateJavascript(kod, null)); }

    private void bildir(String m) { js("bildir(" + JSONObject.quote(m) + ")"); }

    /** İlk açılışta risk onayı (kural 11). */
    private void riskOnayi() {
        if (Kayit.ayarlar(this).riskOnay) return;
        new AlertDialog.Builder(this).setTitle("Başlamadan önce").setCancelable(false)
                .setMessage("• TikTok'un mesaj için resmi bir yolu yok; bu uygulama TikTok'un web sitesini senin hesabınla kullanır. "
                        + "Bu büyük olasılıkla kullanım şartlarına aykırıdır, hesabın kısıtlanabilir.\n"
                        + "• Yalnız seninle seri yapan arkadaşlarını ekle; en çok 20 kişi, toplu mesaj yok.\n"
                        + "• Doğrulama (captcha) çıkarsa uygulama geçmeye çalışmaz; durur ve seni çağırır.\n"
                        + "• Bir kişiye günde en çok 2 deneme yapılır; şüphede gönderilmez.")
                .setPositiveButton("Anladım, kabul", (d, x) -> Kayit.ayarDegistir(this, a -> a.riskOnay = true))
                .setNegativeButton("Vazgeç", (d, x) -> finish()).show();
    }

    private static final String RAPOR = "https://seri-bekcisi-rapor.seribekcisi.workers.dev";

    private JSONObject guncellemeJson() throws org.json.JSONException {
        Guncelleme.Surum s = Guncelleme.bekleyen(this);
        return s == null ? new JSONObject() : new JSONObject().put("surum", s.surum).put("notlar", s.notlar);
    }

    private String surum() {
        try { return getPackageManager().getPackageInfo(getPackageName(), 0).versionName; } catch (Exception e) { return ""; }
    }

    private static boolean girisli() {
        String c = CookieManager.getInstance().getCookie("https://www.tiktok.com");
        return c != null && c.matches("(?s).*\\bsessionid=[^;]+.*");
    }

    private String sonrakiMetni() {
        long t = Kayit.sonraki(this);
        if (t <= System.currentTimeMillis()) return "";
        Calendar k = Calendar.getInstance();
        int bugun = k.get(Calendar.DAY_OF_YEAR);
        k.setTimeInMillis(t);
        String gun = k.get(Calendar.DAY_OF_YEAR) == bugun ? "bugün " : "yarın ";
        return gun + new SimpleDateFormat("HH:mm", Locale.ROOT).format(new Date(t));
    }

    /** Arayüzün Android'e açılan tek kapısı. Yöntemler arka plan iş parçacığında çağrılır. */
    private final class Kopru {
        @JavascriptInterface public String durum() {
            try {
                Ayarlar a = Kayit.ayarlar(MainActivity.this);
                Gunluk g = Kayit.gunluk(MainActivity.this);
                g.gunuAyarla(Kayit.bugun());
                List<String> k = a.kisiler();
                JSONArray kisiler = new JSONArray();
                for (String ad : k) {
                    kisiler.put(new JSONObject().put("ad", ad)
                            .put("durum", g.giden.contains(ad) ? "gitti" : g.deneme(ad) >= Gunluk.DENEME_SINIRI ? "kilitli" : "bekliyor")
                            .put("kimlik", a.taniticiler.containsKey(ad))
                            .put("mesajlar", new JSONArray(a.arkadaslar.get(ad))));
                }
                return new JSONObject()
                        .put("surum", surum())
                        .put("girisli", girisli())
                        .put("dogrulama", Kayit.dogrulama(MainActivity.this))
                        .put("bildirimKapali", !getSystemService(NotificationManager.class).areNotificationsEnabled())
                        .put("calisiyor", RobotServisi.calisiyor)
                        .put("otomatik", a.otomatik)
                        .put("sonraki", a.otomatik ? sonrakiMetni() : "")
                        .put("gitti", k.size() - g.eksikler(k).size())
                        .put("toplam", k.size())
                        .put("bekleyen", g.gidecekler(k).size())
                        .put("sinir", Ayarlar.KISI_SINIRI)
                        .put("emojiler", new JSONArray(a.emojiler))
                        .put("kisiler", kisiler)
                        .put("guncelleme", guncellemeJson())
                        .put("kurulum", Kayit.kurulum(MainActivity.this)).toString();
            } catch (Exception e) {
                return "{}";
            }
        }

        @JavascriptInterface public void guncelle() {
            if (Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) {
                // Bir kerelik izin: "Bu kaynaktan yüklemeye izin ver"
                bildir("Açılan ekranda \"Bu kaynaktan izin ver\"i aç, sonra yeniden \"Güncelle\"ye dokun.");
                runOnUiThread(() -> startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + getPackageName()))));
                return;
            }
            new Thread(() -> Guncelleme.indirVeKur(getApplicationContext(), MainActivity.this::bildir)).start();
        }

        @JavascriptInterface public void geriBildirim(String metin) {
            String m = metin == null ? "" : metin.trim();
            if (m.isEmpty()) { bildir("Bir şey yaz."); return; }
            if (m.length() > 1000) { bildir("En çok 1000 karakter."); return; }
            new Thread(() -> {
                try {
                    String cihaz = (Build.MANUFACTURER + " " + Build.MODEL).replaceAll("[^\\w .()+-]", "");
                    JSONObject v = new JSONObject().put("metin", m).put("surum", surum()).put("platform", "android")
                            .put("cihaz", cihaz.length() > 40 ? cihaz.substring(0, 40) : cihaz).put("kurulum", Kayit.kurulum(MainActivity.this));
                    java.net.HttpURLConnection h = (java.net.HttpURLConnection) new java.net.URL(RAPOR + "/geri-bildirim").openConnection();
                    h.setRequestMethod("POST");
                    h.setDoOutput(true);
                    h.setConnectTimeout(15000);
                    h.setReadTimeout(20000);
                    h.setRequestProperty("Content-Type", "application/json");
                    h.setRequestProperty("User-Agent", Guncelleme.ISTEMCI);
                    try (java.io.OutputStream o = h.getOutputStream()) { o.write(v.toString().getBytes(StandardCharsets.UTF_8)); }
                    int kod = h.getResponseCode();
                    bildir(kod == 204 ? "Teşekkürler, geri bildirimin geliştiriciye ulaştı. 🔥"
                            : kod == 429 ? "Bugünlük geri bildirim sınırına ulaştın; yarın yeniden dene."
                            : "Gönderilemedi (" + kod + "); biraz sonra yeniden dene.");
                } catch (Exception e) {
                    bildir("Gönderilemedi; internet bağlantını denetle.");
                }
            }).start();
        }

        @JavascriptInterface public String bugunGonder() {
            if (RobotServisi.calisiyor) return "Zaten gönderiyor; bitince bildirim gelir.";
            CookieManager.getInstance().flush();
            RobotServisi.baslat(MainActivity.this, true);
            return "Gönderim başladı. Bitince bildirim gelir; telefonu kilitleyebilirsin.";
        }

        @JavascriptInterface public String tekGonder(String ad) {
            if (RobotServisi.calisiyor) return "Zaten gönderiyor; bitince dene.";
            CookieManager.getInstance().flush();
            RobotServisi.baslat(MainActivity.this, true, ad);
            return ad + " için gönderim başladı. Bitince bildirim gelir.";
        }

        @JavascriptInterface public String otomatik(boolean ac, boolean yarindan) {
            if (!ac) {
                Kayit.ayarDegistir(MainActivity.this, a -> a.otomatik = false);
                Zamanlayici.planla(MainActivity.this);
                Kayit.log(MainActivity.this, "Otomatik kapatıldı.");
                return "Otomatik kapatıldı.";
            }
            if (yarindan) {
                // Bugün tamam sayılır: Bilgisayar robotu bugün yazdıysa telefon herkese ikinci mesaj atmasın (kural 1).
                Kayit.gunlukDegistir(MainActivity.this, g -> { g.gunuAyarla(Kayit.bugun()); g.sonGun = Kayit.bugun(); });
            }
            Kayit.ayarDegistir(MainActivity.this, a -> a.otomatik = true);
            Zamanlayici.planla(MainActivity.this);
            Kayit.log(MainActivity.this, "Otomatik açıldı" + (yarindan ? " (yarından)." : " (bugünden)."));
            runOnUiThread(MainActivity.this::pilMuafiyeti);
            String s = sonrakiMetni();
            return "Otomatik açık." + (s.isEmpty() ? "" : " İlk gönderim " + s + ".");
        }

        @JavascriptInterface public void listeIste() {
            runOnUiThread(() -> tiktok.evaluateJavascript(
                    "(function(){var a=document.querySelectorAll('[data-e2e=\"dm-new-conversation-nickname\"]');var r=[];"
                            + "for(var i=0;i<a.length;i++){var t=a[i].innerText.trim();if(t&&r.indexOf(t)<0)r.push(t);}return JSON.stringify(r);})()",
                    v -> js("listeGeldi(" + JSONObject.quote(Gonderici.metin(v)) + ")")));
        }

        @JavascriptInterface public String listeyiKaydet(String json) {
            if (RobotServisi.calisiyor) return "Gönderim sürüyor; bitince dene.";
            try {
                JSONArray j = new JSONArray(json);
                List<String> sec = new ArrayList<>();
                for (int i = 0; i < j.length(); i++) sec.add(j.getString(i));
                Kayit.ayarDegistir(MainActivity.this, a -> a.listeyiKoy(sec));
                return sec.size() + " kişi kaydedildi.";
            } catch (Exception e) {
                return "Kaydedilemedi: " + e.getMessage();
            }
        }

        @JavascriptInterface public String mesajlariKaydet(String ad, String json) {
            try {
                JSONArray j = new JSONArray(json);
                List<String> m = new ArrayList<>();
                for (int i = 0; i < j.length(); i++) if (!j.getString(i).trim().isEmpty()) m.add(j.getString(i).trim());
                Kayit.ayarDegistir(MainActivity.this, a -> { if (a.arkadaslar.containsKey(ad)) a.arkadaslar.put(ad, m); });
                return "Mesajlar kaydedildi.";
            } catch (Exception e) {
                return "Kaydedilemedi.";
            }
        }

        @JavascriptInterface public String cikar(String ad) {
            if (RobotServisi.calisiyor) return "Gönderim sürüyor; bitince dene.";
            Kayit.ayarDegistir(MainActivity.this, a -> {
                List<String> kalan = a.kisiler();
                kalan.remove(ad);
                a.listeyiKoy(kalan);
            });
            return ad + " listeden çıkarıldı.";
        }

        @JavascriptInterface public void iceAktar() {
            if (RobotServisi.calisiyor) { bildir("Gönderim sürüyor; bitince dene."); return; }
            Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
            runOnUiThread(() -> startActivityForResult(i, ICE_AKTAR));
        }

        @JavascriptInterface public String kayit() { return Kayit.logSon(MainActivity.this, 120); }

        @JavascriptInterface public void tiktokAc() { runOnUiThread(MainActivity.this::tiktokAc); }

        @JavascriptInterface public void bildirimAyari() {
            Intent i = new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName());
            runOnUiThread(() -> startActivity(i));
        }
    }

    /** Samsung arka plandaki uygulamayı kapatmasın: Pil kısıtından muafiyet istenir. */
    private void pilMuafiyeti() {
        PowerManager pm = getSystemService(PowerManager.class);
        if (pm.isIgnoringBatteryOptimizations(getPackageName())) return;
        try {
            startActivity(new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + getPackageName())));
        } catch (Exception e) {
            bildir("Ayarlar → Uygulamalar → Seri Bekçisi → Pil → Kısıtlanmamış yap.");
        }
    }

    @Override
    protected void onActivityResult(int istek, int sonuc, Intent veri) {
        super.onActivityResult(istek, sonuc, veri);
        if (istek != ICE_AKTAR || sonuc != RESULT_OK || veri == null || veri.getData() == null) return;
        try (InputStream in = getContentResolver().openInputStream(veri.getData())) {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] tampon = new byte[8192];
            int n;
            while ((n = in.read(tampon)) > 0 && o.size() < 1_000_000) o.write(tampon, 0, n);
            String metin = o.toString(StandardCharsets.UTF_8.name());
            if (!metin.isEmpty() && metin.charAt(0) == (char) 0xFEFF) metin = metin.substring(1);  // Not Defteri BOM'u
            String m = metin;
            Ayarlar a = Kayit.ayarDegistir(this, x -> {
                try { x.iceAktar(m); } catch (Exception e) { throw new IllegalArgumentException(e.getMessage()); }
            });
            Kayit.log(this, "İçe aktarıldı: " + a.kisiler().size() + " kişi");
            bildir(a.kisiler().size() + " kişi ve mesajları alındı.");
        } catch (Exception e) {
            bildir("İçe aktarılamadı: " + e.getMessage());
        }
    }

    @Override
    public void onBackPressed() {
        if (tiktokKatman.getVisibility() == View.VISIBLE) {
            if (tiktok.canGoBack()) tiktok.goBack(); else tiktokKapat();
            return;
        }
        // Açık alt sayfa varsa önce o kapanır; yoksa uygulamadan çıkılır.
        arayuz.evaluateJavascript("(function(){var s=document.getElementById('sayfa');if(s&&s.classList.contains('acik')){kapat();return true;}return false;})()",
                v -> { if (!"true".equals(v)) MainActivity.super.onBackPressed(); });
    }
}
