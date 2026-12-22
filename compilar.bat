@echo off
cd /d "%~dp0"
echo === Compilando minish_downloader.exe ===
py -3 -m PyInstaller --clean descargador.spec
if errorlevel 1 (
  echo.
  echo No se pudo compilar. Instala PyInstaller con:
  echo   py -3 -m pip install -U pyinstaller
  pause
  exit /b 1
)
copy /Y "%~dp0dist\minish_downloader.exe" "%~dp0minish_downloader.exe" >nul
echo.
echo Listo: %~dp0minish_downloader.exe
pause
