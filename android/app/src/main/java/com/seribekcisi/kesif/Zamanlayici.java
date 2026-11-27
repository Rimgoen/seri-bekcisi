package com.seribekcisi.kesif;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.os.Build;

import java.text.SimpleDateFormat;
import java.util.Calendar;
import java.util.Locale;
import java.util.Random;

/**
 * Günün rastgele hedef saati (08:00-21:00, en geç 21:00: başarısız olursa gece 12'den önce yeniden denemeye vakit kalsın),
 * başarısızlıkta 1 saat sonra yeniden deneme, 23:30 son deneme. Kural 7: saat başı izi kalmasın, dakika rastgele.
 */
final class Zamanlayici {
    static final String CALIS = "com.seribekcisi.CALIS", KONTROL = "com.seribekcisi.KONTROL";
    private static final int BAS = 8, SON = 21;

    static void planla(Context c) {
        AlarmManager am = c.getSystemService(AlarmManager.class);
        PendingIntent calis = pi(c, CALIS), kontrol = pi(c, KONTROL);
        Ayarlar a = Kayit.ayarlar(c);
        if (!a.otomatik) { am.cancel(calis); am.cancel(kontrol); Kayit.sonrakiYaz(c, 0); return; }
        Gunluk g = Kayit.gunluk(c);
        String bugun = Kayit.bugun();
        g.gunuAyarla(bugun);
        Calendar simdi = Calendar.getInstance();
        Calendar hedef;
        // Gün kapandıysa ya da 23:00 geçtiyse (bugün için yalnız 23:30 son deneme kalır) yarına rastgele saat (bulgu 2).
        boolean yarina = bugun.equals(g.sonGun) || simdi.get(Calendar.HOUR_OF_DAY) >= 23;
        if (yarina) {
            hedef = rastgele(gun(1, BAS), gun(1, SON));
        } else {
            if (g.hedef.isEmpty()) {
                Calendar bas = simdi.after(gun(0, BAS)) ? (Calendar) simdi.clone() : gun(0, BAS);
                Calendar t = bas.before(gun(0, SON)) ? rastgele(bas, gun(0, SON)) : (Calendar) simdi.clone();
                g.hedef = new SimpleDateFormat("HH:mm", Locale.ROOT).format(t.getTime());
                Kayit.gunlukYaz(c, g);
            }
            hedef = gun(0, 0);
            String[] p = g.hedef.split(":");
            hedef.set(Calendar.HOUR_OF_DAY, Integer.parseInt(p[0]));
            hedef.set(Calendar.MINUTE, Integer.parseInt(p[1]));
            hedef.set(Calendar.SECOND, new Random().nextInt(60));
            if (hedef.before(simdi)) { hedef = (Calendar) simdi.clone(); hedef.add(Calendar.MINUTE, 1); }
        }
        kur(am, hedef.getTimeInMillis(), calis);
        Kayit.sonrakiYaz(c, hedef.getTimeInMillis());
        Calendar k = gun(0, 23);
        k.set(Calendar.MINUTE, 30);
        if (bugun.equals(g.sonGun) || !k.after(simdi)) k.add(Calendar.DAY_OF_YEAR, 1);
        kur(am, k.getTimeInMillis(), kontrol);
        Kayit.log(c, "Zamanlandı: " + new SimpleDateFormat("dd.MM HH:mm", Locale.ROOT).format(hedef.getTime()));
    }

    /** Gidemeyen olduysa ~1 saat sonra; 23:00'ten sonraya düşerse yarına planlanır (23:30 son deneme ayrıca kurulu). */
    static void yenidenDene(Context c) {
        if (!Kayit.ayarlar(c).otomatik) return;
        if (Kayit.bugun().equals(Kayit.gunluk(c).sonGun)) { planla(c); return; }  // Gün kapalı ("yarından"): yarını kur
        Calendar t = Calendar.getInstance();
        t.add(Calendar.MINUTE, 55 + new Random().nextInt(10));
        if (t.get(Calendar.HOUR_OF_DAY) >= 23 || t.get(Calendar.DAY_OF_YEAR) != Calendar.getInstance().get(Calendar.DAY_OF_YEAR)) {
            planla(c);
            return;
        }
        kur(c.getSystemService(AlarmManager.class), t.getTimeInMillis(), pi(c, CALIS));
        Kayit.sonrakiYaz(c, t.getTimeInMillis());
        Kayit.log(c, "Yeniden deneme zamanlandı: " + new SimpleDateFormat("HH:mm", Locale.ROOT).format(t.getTime()));
    }

    /** Arka planda gönderim servisini başlatma izni yalnız tam saatli alarmda var; izin yoksa yaklaşık alarm kurulur. */
    private static void kur(AlarmManager am, long t, PendingIntent p) {
        if (Build.VERSION.SDK_INT >= 31 && !am.canScheduleExactAlarms()) am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t, p);
        else am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t, p);
    }

    private static PendingIntent pi(Context c, String eylem) {
        return PendingIntent.getBroadcast(c, eylem.hashCode(), new Intent(c, AlarmAlici.class).setAction(eylem),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    private static Calendar gun(int gunSonra, int saat) {
        Calendar k = Calendar.getInstance();
        k.add(Calendar.DAY_OF_YEAR, gunSonra);
        k.set(Calendar.HOUR_OF_DAY, saat);
        k.set(Calendar.MINUTE, 0);
        k.set(Calendar.SECOND, 0);
        k.set(Calendar.MILLISECOND, 0);
        return k;
    }

    private static Calendar rastgele(Calendar bas, Calendar son) {
        Calendar t = (Calendar) bas.clone();
        long fark = Math.max(0, son.getTimeInMillis() - bas.getTimeInMillis());
        t.setTimeInMillis(bas.getTimeInMillis() + (long) (new Random().nextDouble() * fark));
        return t;
    }
}
