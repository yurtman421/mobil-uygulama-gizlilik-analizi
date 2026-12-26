@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ====================================================================
echo   Mobil Uygulama Izin ve Gizlilik Analiz Sistemi - .exe Derleyici
echo ====================================================================
echo.

REM Calisan Python yorumlayicisini tespit et
set "PY_CMD="
where python >nul 2>&1
if %errorlevel%==0 (
    python -c "import sys" >nul 2>&1
    if !errorlevel!==0 set "PY_CMD=python"
)

if "%PY_CMD%"=="" (
    where py >nul 2>&1
    if !errorlevel!==0 (
        py -3 -c "import sys" >nul 2>&1
        if !errorlevel!==0 set "PY_CMD=py -3"
    )
)

if "%PY_CMD%"=="" (
    echo [HATA] Calisan bir Python 3 kurulumu bulunamadi!
    echo Lutfen Python'i PATH'e ekleyin veya sanal ortami aktif edin.
    pause
    exit /b 1
)

echo [1/3] Masaustu ve paketleme bagimliliklari kontrol ediliyor...
%PY_CMD% -c "import customtkinter, PyInstaller, PIL, matplotlib" >nul 2>&1
if errorlevel 1 (
    echo Gerekli paketler kuruluyor: requirements-desktop.txt
    %PY_CMD% -m pip install -r requirements-desktop.txt
    if errorlevel 1 (
        echo [HATA] Paket kurulumu basarisiz oldu.
        pause
        exit /b 1
    )
)

echo [2/3] CustomTkinter kaynak dizini tespit ediliyor...
for /f "delims=" %%i in ('%PY_CMD% -c "import customtkinter, os; print(os.path.dirname(customtkinter.__file__))"') do set "CTK_DIR=%%i"

if not exist "%CTK_DIR%" (
    echo [HATA] CustomTkinter dizini bulunamadi.
    pause
    exit /b 1
)
echo CustomTkinter dizini: %CTK_DIR%

echo [3/3] PyInstaller ile tek dosya (MobilGizlilikAnaliz.exe) derleniyor...
%PY_CMD% -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --onefile ^
    --windowed ^
    --name "MobilGizlilikAnaliz" ^
    --add-data "%CTK_DIR%;customtkinter" ^
    --add-data "data\mobil_uygulama_izinleri.csv;data" ^
    --hidden-import "PIL._tkinter_finder" ^
    desktop_app.py

if errorlevel 1 (
    echo.
    echo [HATA] Derleme sirasinda bir hata olustu!
    pause
    exit /b 1
)

echo.
echo ====================================================================
echo [BASARILI] Calistirilabilir dosya olusturuldu:
echo   dist\MobilGizlilikAnaliz.exe
echo Not: Veritabani (kutuphane.db) ilk acilista .exe yaninda olusturulur.
echo ====================================================================
pause
endlocal
