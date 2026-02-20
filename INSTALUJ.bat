@echo off
chcp 65001 >nul
title GADS - Instalacja

echo.
echo  ========================================
echo   GADS - Google Ads Management
echo   Instalator Windows
echo  ========================================
echo.

:: --- Sprawdz Python ---
python --version >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] Python znaleziony
    python --version
    echo.
    goto :install
)

echo  [!] Python nie jest zainstalowany.
echo.

:: --- Sprobuj zainstalowac przez winget ---
winget --version >nul 2>&1
if %errorlevel% neq 0 goto :nowinget

echo  Instaluje Python automatycznie (winget)...
echo  To moze zajac kilka minut.
echo.
winget install Python.Python.3.12 --accept-package-agreements --accept-source-agreements --silent
if %errorlevel% neq 0 goto :nowinget

:: Odswiez PATH po instalacji
set "PATH=%LOCALAPPDATA%\Programs\Python\Python312\;%LOCALAPPDATA%\Programs\Python\Python312\Scripts\;%PATH%"

python --version >nul 2>&1
if %errorlevel% equ 0 (
    echo.
    echo  [OK] Python zainstalowany automatycznie
    python --version
    echo.
    echo  WAZNE: Po zakonczeniu instalacji GADS zamknij
    echo  ten terminal i otworz nowy, zeby PATH sie
    echo  odswiezyl. Potem mozesz uzywac komendy "gads".
    echo.
    goto :install
)

:nowinget
echo  Nie udalo sie zainstalowac automatycznie.
echo.
echo  Zainstaluj recznie:
echo    1. Wejdz na https://python.org/downloads
echo    2. Pobierz Python 3.12+
echo    3. WAZNE: Zaznacz "Add Python to PATH"
echo    4. Uruchom ten plik ponownie
echo.
pause
start https://python.org/downloads
exit /b 1

:: --- Instalacja GADS ---
:install
echo  Instaluje GADS...
echo.
pip install -e ".[all]" --quiet 2>nul
if %errorlevel% neq 0 (
    python -m pip install -e ".[all]" --quiet
)
if %errorlevel% neq 0 goto :installerr
echo  [OK] GADS zainstalowany
echo.
goto :dirs

:installerr
echo  [!] Blad instalacji.
echo.
echo  Sprobuj:
echo    1. Uruchom jako administrator (klik prawym, "Uruchom jako administrator")
echo    2. Sprawdz czy pip jest zainstalowany: python -m pip --version
echo.
pause
exit /b 1

:: --- Katalog konfiguracji ---
:dirs
if not exist "%USERPROFILE%\.gads" mkdir "%USERPROFILE%\.gads"

if exist "%USERPROFILE%\.gads\credentials.yaml" goto :credok

echo  ========================================
echo  Dane z Google Ads API
echo  ========================================
echo.
echo  Skad wziac te dane? Napisz w Claude:
echo  "Pomoz mi uzyskac dane do Google Ads API"
echo.

set /p CLIENT_ID="  Client ID: "
set /p CLIENT_SECRET="  Client Secret: "
set /p DEV_TOKEN="  Developer Token: "
set /p REFRESH_TOKEN="  Refresh Token: "
set /p MCC_ID="  MCC ID (Enter jesli brak): "

echo client_id: "%CLIENT_ID%"> "%USERPROFILE%\.gads\credentials.yaml"
echo client_secret: "%CLIENT_SECRET%">> "%USERPROFILE%\.gads\credentials.yaml"
echo refresh_token: "%REFRESH_TOKEN%">> "%USERPROFILE%\.gads\credentials.yaml"
echo developer_token: "%DEV_TOKEN%">> "%USERPROFILE%\.gads\credentials.yaml"

if not "%MCC_ID%"=="" echo mcc_id: "%MCC_ID%">> "%USERPROFILE%\.gads\credentials.yaml"

echo.
echo  [OK] Credentials zapisane
echo.

:credok
echo  [OK] Credentials skonfigurowane
echo.

:: --- Przestrzen uzytkownika (my/) ---
echo  Przygotowuje Twoja przestrzen...
python update.py regenerate >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] CLAUDE.md i komendy wygenerowane
) else (
    echo  [!] Nie udalo sie wygenerowac — uruchom pozniej: gads update --regenerate
)
echo.

:done
echo.
echo  ========================================
echo   GOTOWE!
echo  ========================================
echo.
echo  Co teraz:
echo    1. Otworz terminal w katalogu projektu
echo    2. Uruchom Claude Code: claude
echo    3. Napisz: "Pokaz moje konta Google Ads"
echo.
echo  Zeby dodac konto:
echo    Napisz w Claude Code: "Dodaj konto, ID: 1234567890"
echo    Albo w terminalu: gads init nazwaKonta
echo.
echo  Twoja przestrzen:
echo    my/knowledge/  — Twoja wiedza (.md)
echo    my/commands/   — Twoje komendy dla Claude
echo    my/CLAUDE.md   — Twoje instrukcje dla Claude
echo.
pause
