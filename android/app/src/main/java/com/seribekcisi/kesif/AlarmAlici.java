package com.seribekcisi.kesif;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Alarm gelince gönderimi başlatır; telefon açılınca ya da uygulama güncellenince alarmları yeniden kurar. */
public class AlarmAlici extends BroadcastReceiver {
    @Override
    public void onReceive(Context c, Intent i) {
        String e = i.getAction() == null ? "" : i.getAction();
        if (Intent.ACTION_BOOT_COMPLETED.equals(e) || Intent.ACTION_MY_PACKAGE_REPLACED.equals(e)) {
            Zamanlayici.planla(c);
            return;
        }
        if (!Kayit.ayarlar(c).otomatik) return;
        // Zincir kopmasın (bulgu 2): Çalışma yarıda ölse de bir sonraki alarm önceden kurulu olsun.
        if (Zamanlayici.KONTROL.equals(e)) Zamanlayici.planla(c);  // 23:30 sonrası: yarının saati ve 23:30'u
        else Zamanlayici.yenidenDene(c);
        try {
            RobotServisi.baslat(c, false);
        } catch (Exception hata) {
            // Android arka plandan başlatmaya izin vermediyse sessiz kalma: Tek dokunuşla gönderilsin (kural 17).
            Kayit.log(c, "Arka planda başlatılamadı: " + hata.getClass().getSimpleName());
            RobotServisi.bildir(c, "Bugünün mesajları bekliyor", "Telefon arka planda başlatmaya izin vermedi. Dokun, aç, \"Bugün gönder\"e bas.", true);
        }
    }
}
