package com.seribekcisi.kesif;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;

/** Android yükleyicisinin cevabı: Onay isterse onay ekranını açar; hata olursa söyler. */
public class GuncellemeAlici extends BroadcastReceiver {
    @Override
    public void onReceive(Context c, Intent i) {
        int durum = i.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        if (durum == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            @SuppressWarnings("deprecation")  // Yeni sürüm işlevi Android 13+; uygulama Android 8+ destekler
            Intent onay = i.getParcelableExtra(Intent.EXTRA_INTENT);
            if (onay != null) {
                onay.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                try { c.startActivity(onay); } catch (Exception ignored) { }  // Son onayı kullanıcı verir
                // Android 14+ arka plandan ekran açmayabilir: Dokununca onay ekranı açılan bildirim de bırak.
                android.app.PendingIntent pi = android.app.PendingIntent.getActivity(c, 7, onay,
                        android.app.PendingIntent.FLAG_IMMUTABLE | android.app.PendingIntent.FLAG_UPDATE_CURRENT);
                RobotServisi.kanallar(c);
                android.app.Notification n = new android.app.Notification.Builder(c, RobotServisi.KANAL_UYARI)
                        .setSmallIcon(android.R.drawable.stat_sys_download_done).setContentTitle("Güncellemeyi onayla")
                        .setContentText("Dokun, kurulumu onayla.").setContentIntent(pi).setAutoCancel(true).build();
                c.getSystemService(android.app.NotificationManager.class).notify(3, n);
            }
            return;
        }
        if (durum == PackageInstaller.STATUS_SUCCESS) {
            Kayit.log(c, "Güncelleme kuruldu.");
            return;
        }
        String neden = i.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE);
        Kayit.log(c, "Güncelleme kurulmadı (" + durum + "): " + neden);
        if (durum != PackageInstaller.STATUS_FAILURE_ABORTED) {
            RobotServisi.bildir(c, "Güncelleme kurulamadı", "Uygulamadan yeniden dene. Ayrıntı: " + neden, true);
        }
    }
}
