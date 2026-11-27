package com.seribekcisi.kesif;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;
import android.view.View;
import android.webkit.WebView;

/**
 * Gönderimi arka planda, ekranda görünmeyen bir tarayıcıda yapar; telefon kilitliyken de çalışır (W1/W2 27.11).
 * Otomatik çağrıda: Otomatik kapalıysa ya da bugün herkese gittiyse hiçbir şey yapmaz.
 */
public class RobotServisi extends Service {
    static final String KANAL = "seri", KANAL_UYARI = "seri_uyari";
    static volatile boolean calisiyor = false;
    private PowerManager.WakeLock uyanik;
    private String tek;  // "Yalnız ona gönder": bildirim yalnız o kişiden söz eder, yeniden deneme kurulmaz
    private WebView w;

    static void baslat(Context c, boolean elle) { baslat(c, elle, null); }

    static void baslat(Context c, boolean elle, String tekAd) {
        Intent i = new Intent(c, RobotServisi.class).putExtra("elle", elle).putExtra("tek", tekAd);
        if (Build.VERSION.SDK_INT >= 26) c.startForegroundService(i); else c.startService(i);
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        kanallar(this);
        Notification n = new Notification.Builder(this, KANAL).setSmallIcon(android.R.drawable.stat_notify_sync)
                .setContentTitle("Seri Bekçisi gönderiyor").setContentText("Bugünün mesajları gidiyor.").build();
        if (Build.VERSION.SDK_INT >= 34) startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        else startForeground(1, n);
        if (calisiyor) return START_NOT_STICKY;  // Aynı anda iki gönderim olmaz (süreç kilidi, kural 1)

        boolean elle = intent != null && intent.getBooleanExtra("elle", false);
        Ayarlar a = Kayit.ayarlar(this);
        Gunluk g = Kayit.gunluk(this);
        if (!elle && (!a.otomatik || Kayit.bugun().equals(g.sonGun))) {
            Zamanlayici.planla(this);  // Bugün tamamsa yedek alarm boşuna saat başı uyanmasın: yarını kur
            kapat();
            return START_NOT_STICKY;
        }

        calisiyor = true;
        uyanik = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "seribekcisi:gonder");
        uyanik.acquire(Robot.SURE_SINIRI + 5 * 60 * 1000L);  // Robotun süre sınırından uzun: Kilitliyken iş donmasın
        w = new WebView(this);
        Kesif.ayarla(w);
        // Ekrana bağlı olmayan tarayıcıya masaüstü boyutu: Boyutsuz sayfa listeyi çizmeyebilir.
        w.measure(View.MeasureSpec.makeMeasureSpec(1280, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(860, View.MeasureSpec.EXACTLY));
        w.layout(0, 0, 1280, 860);
        w.onResume();
        w.resumeTimers();
        Kayit.log(this, elle ? "Elle başlatıldı." : "Otomatik başladı.");
        Kayit.dogrulamaYaz(this, false);
        tek = intent == null ? null : intent.getStringExtra("tek");
        new Robot(this, w, tek, this::bitti).calis();
        return START_NOT_STICKY;
    }

    private void bitti(String ozet, boolean tamam, boolean dogrulama) {
        Kayit.dogrulamaYaz(this, dogrulama);  // Arayüz "doğrulama istiyor" kartını göstersin
        if (tek != null) {
            // Tek kişi: Günün geneli değil yalnız o kişi; yeniden deneme yok (kullanıcı kendisi bastı).
            boolean gitti = Kayit.gunluk(this).giden.contains(tek);
            bildir(this, gitti ? tek + "'e gitti ✅" : tek + "'e gidemedi",
                    gitti ? "Mesaj sohbette görüldü." : ozet, !gitti);
            kapat();
            return;
        }
        Ayarlar a = Kayit.ayarlar(this);
        Gunluk g = Kayit.gunluk(this);
        // "Yeniden denenecek" yalnız gerçekten denenecekse: Otomatik açık ve gün kapanmamış (yarından başlasın seçildiyse kapalı).
        boolean yenidenDenenecek = !tamam && a.otomatik && !Kayit.bugun().equals(g.sonGun);
        int saat = java.util.Calendar.getInstance().get(java.util.Calendar.HOUR_OF_DAY);
        String baslik;
        if (tamam) baslik = "Bugünün mesajları gitti ✅";
        else if (dogrulama) baslik = "TikTok doğrulama istiyor: uygulamayı aç";
        else if (saat >= 23) baslik = "⚠️ Gece 12'den önce elle yaz";
        else if (yenidenDenenecek) baslik = "Bazılarına gidemedi, yaklaşık 1 saat sonra yeniden denenecek";
        else baslik = "Bazılarına gidemedi";
        bildir(this, baslik, ozet, !tamam);
        if (a.otomatik) {
            if (tamam) Zamanlayici.planla(this);
            else Zamanlayici.yenidenDene(this);  // Gün kapalıysa (yarından) yenidenDene yalnız yarını kurar
        }
        kapat();
    }

    private void kapat() {
        // Günün işinden sonra sessizce güncelleme var mı bak (en çok 6 saatte bir ağa çıkar); varsa bir kez haber ver.
        Context c = getApplicationContext();
        new Thread(() -> {
            if (Guncelleme.kontrolEt(c, false)) {
                Guncelleme.Surum s = Guncelleme.bekleyen(c);
                android.content.SharedPreferences sp = c.getSharedPreferences("seri", MODE_PRIVATE);
                if (s != null && sp.getInt("guncelleme_haber", 0) != s.kod) {
                    sp.edit().putInt("guncelleme_haber", s.kod).apply();
                    bildir(c, "Yeni sürüm var: " + s.surum, "Uygulamayı aç, \"Güncelle\"ye dokun.", false);
                }
            }
        }).start();
        if (w != null) { w.destroy(); w = null; }
        if (uyanik != null && uyanik.isHeld()) uyanik.release();
        calisiyor = false;
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }

    static void kanallar(Context c) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel(KANAL, "Gönderim", NotificationManager.IMPORTANCE_LOW));
        nm.createNotificationChannel(new NotificationChannel(KANAL_UYARI, "Sorunlar", NotificationManager.IMPORTANCE_HIGH));
    }

    /** Bildirime dokununca uygulama açılır (doğrulama ya da elle gönderim için). */
    static void bildir(Context c, String baslik, String metin, boolean onemli) {
        kanallar(c);
        PendingIntent ac = PendingIntent.getActivity(c, 0, new Intent(c, MainActivity.class),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        Notification n = new Notification.Builder(c, onemli ? KANAL_UYARI : KANAL)
                .setSmallIcon(android.R.drawable.stat_notify_chat).setContentTitle(baslik)
                .setContentText(metin.split("\n")[0]).setStyle(new Notification.BigTextStyle().bigText(metin))
                .setContentIntent(ac).setAutoCancel(true)
                .setVisibility(Notification.VISIBILITY_PRIVATE)  // Kilit ekranında arkadaş adları görünmesin
                .setPublicVersion(new Notification.Builder(c, onemli ? KANAL_UYARI : KANAL)
                        .setSmallIcon(android.R.drawable.stat_notify_chat).setContentTitle("Seri Bekçisi").build())
                .build();
        c.getSystemService(NotificationManager.class).notify(2, n);
    }

    @Override
    public IBinder onBind(Intent intent) { return null; }
}
