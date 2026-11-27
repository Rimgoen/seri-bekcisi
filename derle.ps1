# Tek dosyalik uygulamayi uretir: dist\SeriBekcisi.exe
# Once: py -3 -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
param([string]$Cikti = 'dist')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --distpath $Cikti --onefile --windowed --name SeriBekcisi --add-data "arayuz.html;." --hidden-import seri uygulama.py
Get-Item $Cikti\SeriBekcisi.exe | Select-Object Name, @{n='MB';e={[math]::Round($_.Length/1MB,1)}}
