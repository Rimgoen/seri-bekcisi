# TikTok seri robotunu zamanlar. Bir kez calistirman yeter, tekrar calistirmak guvenlidir.
# Gorev saat basi, oturum acilinca ve uykudan uyaninca `seri.py zamanli` cagirir. Gunun rastgele saatini
# robot secer (en gec 21:00); saat gectiyse hemen gonderir, gunde bir kez. Bilgisayar kapaliyken gonderemez.
# 23:30 kontrolu: O gun gonderim tamamlanmadiysa son kez dener, olmazsa uyarir.
# Kaldirmak icin:
#   Unregister-ScheduledTask -TaskName "TikTok Seri Robotu" -Confirm:$false
#   Unregister-ScheduledTask -TaskName "TikTok Seri Kontrol" -Confirm:$false
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pyw = (Get-Command pyw).Source
$action = New-ScheduledTaskAction -Execute $pyw -Argument "-3 `"$dir\seri.py`" zamanli" -WorkingDirectory $dir

# Saat basi, suresiz: Eski "her gun 08:00'den 15 saat" tetigi 08:00 kacinca o gunun tekrarlarini da kaciriyordu.
$saatBasi = New-ScheduledTaskTrigger -Once -At (Get-Date).Date.AddHours((Get-Date).Hour + 1) -RepetitionInterval (New-TimeSpan -Hours 1)
$oturum = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
# Uykudan uyanma: Windows bunu olay gunlugune yazar (Power-Troubleshooter, olay 1)
$uyanmaSinifi = Get-CimClass -Namespace ROOT\Microsoft\Windows\TaskScheduler -ClassName MSFT_TaskEventTrigger
$uyanma = New-CimInstance -CimClass $uyanmaSinifi -ClientOnly
$uyanma.Enabled = $true
$uyanma.Delay = "PT1M"  # Ag gelsin diye bir dakika bekle
$uyanma.Subscription = '<QueryList><Query Id="0" Path="System"><Select Path="System">*[System[Provider[@Name=''Microsoft-Windows-Power-Troubleshooter''] and EventID=1]]</Select></Query></QueryList>'

$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "TikTok Seri Robotu" -Action $action -Trigger @($saatBasi, $oturum, $uyanma) -Settings $settings -Description "Listedeki TikTok arkadaslarina gunde bir mesaj" -Force | Out-Null
"Kuruldu. Sonraki calisma: " + (Get-ScheduledTask "TikTok Seri Robotu" | Get-ScheduledTaskInfo).NextRunTime

$kAction = New-ScheduledTaskAction -Execute $pyw -Argument "-3 `"$dir\seri.py`" kontrol" -WorkingDirectory $dir
$kTrigger = New-ScheduledTaskTrigger -Daily -At 23:30
$kSettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 5)
Register-ScheduledTask -TaskName "TikTok Seri Kontrol" -Action $kAction -Trigger $kTrigger -Settings $kSettings -Description "Gonderim olmadiysa 23:30'da uyari" -Force | Out-Null
"Kontrol kuruldu. Sonraki: " + (Get-ScheduledTask "TikTok Seri Kontrol" | Get-ScheduledTaskInfo).NextRunTime
