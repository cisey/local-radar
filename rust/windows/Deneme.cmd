@echo off
setlocal
cd /d "%~dp0"
if not exist "local-radar.exe" (
  echo local-radar.exe bulunamadi.
  pause
  exit /b 1
)
echo Local Radar Rust - cevrimdisi deneme
echo Gercek tarama veya yayin yapilmaz.
if exist "rust\output\demo" (
  echo Deneme klasoru zaten var. Mevcut dosyalar degistirilmeyecek.
  echo Yeniden denemek icin klasoru yeniden adlandirin.
  pause
  exit /b 1
)
local-radar.exe bundle --file offline_request.json
if errorlevel 1 (
  echo Islem basarisiz. Yukaridaki hata mesajini kontrol edin.
  pause
  exit /b 1
)
start "" "%~dp0rust\output\demo\guide.html"
echo Ciktilar: rust\output\demo
pause
