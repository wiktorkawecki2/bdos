@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
cd /d "%~dp0"
title BDOS AI - Instalacja

echo.
echo  ============================================
echo   BDOS AI by Krzysztof Bycina ^& Karol Dziedzic
echo   Instalator Windows
echo  ============================================
echo.

:: --- Sprawdz Git ---
git --version >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] Git znaleziony
    echo.
    goto :checkuv
)

echo  [!] Git nie jest zainstalowany.
echo.

winget --version >nul 2>&1
if %errorlevel% neq 0 goto :nogitwinget

echo  Instaluje Git automatycznie (winget)...
winget install Git.Git --source winget --accept-package-agreements --accept-source-agreements --silent
if %errorlevel% equ 0 (
    echo.
    echo  [OK] Git zainstalowany
    echo  WAZNE: Zamknij ten terminal i otworz nowy,
    echo  zeby Git byl dostepny. Potem uruchom INSTALUJ.bat ponownie.
    echo.
    pause
    exit /b 0
)

:nogitwinget
echo  Zainstaluj Git recznie:
echo    1. Wejdz na https://git-scm.com/download/win
echo    2. Pobierz i zainstaluj (domyslne opcje OK)
echo    3. Uruchom ten plik ponownie
echo.
pause
start https://git-scm.com/download/win
exit /b 1

:: --- Sprawdz/zainstaluj uv ---
:checkuv
where uv >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] uv znaleziony
    echo.
    goto :install
)

echo  Instaluje uv (menedzer pakietow Python)...
echo.
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

:: Odswiez PATH
set "PATH=%USERPROFILE%\.local\bin;%USERPROFILE%\.cargo\bin;%PATH%"
for /f "tokens=2*" %%a in ('reg query "HKCU\Environment" /v Path 2^>nul') do set "PATH=%%b;%PATH%"

where uv >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] uv zainstalowany
    echo.
    goto :install
)

echo  [!] Nie udalo sie zainstalowac uv.
echo.
echo  Sprobuj recznie w PowerShell:
echo    irm https://astral.sh/uv/install.ps1 ^| iex
echo  Potem uruchom INSTALUJ.bat ponownie.
echo.
pause
exit /b 1

:: --- Instalacja BDOS ---
:install
echo  Instaluje BDOS...
echo  uv pobiera Python 3.12 i instaluje pakiety — to moze zajac do 5 minut.
echo  Prosze czekac...
echo.
uv sync --all-extras
if %errorlevel% neq 0 (
    echo  Ponawiam probe instalacji...
    uv sync --all-extras --verbose
)
if %errorlevel% neq 0 goto :installerr

for /f "delims=" %%v in ('.venv\Scripts\python.exe -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"') do set "PYVER=%%v"
echo  [OK] BDOS zainstalowany (Python !PYVER!)
echo.

:: Dodaj .venv\Scripts do PATH biezacej sesji
set "VENV_SCRIPTS=%CD%\.venv\Scripts"
set "PATH=!VENV_SCRIPTS!;%PATH%"

:: Dodaj do stalego PATH uzytkownika (jesli jeszcze nie ma)
:: Uzywa PowerShell zeby uniknac problemow z nawiasami w sciezce
powershell -Command "$venv='!VENV_SCRIPTS!'; $cur=[Environment]::GetEnvironmentVariable('Path','User'); if ($cur -and $cur.Contains($venv)) { exit 1 } else { [Environment]::SetEnvironmentVariable('Path', $cur + ';' + $venv, 'User') }"
if %errorlevel% equ 0 (
    echo  [OK] Sciezka .venv\Scripts dodana do PATH na stale
)

goto :security

:installerr
echo  [!] Blad instalacji.
echo.
echo  Sprobuj:
echo    uv sync --all-extras
echo.
pause
exit /b 1

:: --- Zabezpieczenia credentials ---
:security
if not exist ".claude" mkdir ".claude"
if not exist ".claude\settings.local.json" (
    (
        echo {
        echo   "permissions": {
        echo     "deny": [
        echo       "Read(~/.bdos/credentials.yaml)"
        echo     ]
        echo   }
        echo }
    ) > ".claude\settings.local.json"
    echo  [OK] Blokada odczytu credentials aktywna
)

:: --- Katalog konfiguracji ---
if not exist "%USERPROFILE%\.bdos" mkdir "%USERPROFILE%\.bdos"

if not exist "%USERPROFILE%\.bdos\credentials.yaml" (
    copy bdos\data\templates\credentials.yaml "%USERPROFILE%\.bdos\credentials.yaml" >nul
    echo  [OK] Plik credentials.yaml utworzony
)

:: Sprawdz czy credentials sa uzupelnione
findstr /C:"refresh_token" "%USERPROFILE%\.bdos\credentials.yaml" >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo  ========================================
    echo   CREDENTIALS
    echo  ========================================
    echo.
    echo  Otwieram plik credentials — uzupelnij swoimi danymi:
    echo.
    echo    client_id      — Google Cloud Console, Credentials, OAuth 2.0
    echo    client_secret  — tam samo, obok client_id
    echo    developer_token — Google Ads, Narzedzia, Centrum API
    echo.
    echo  Zapisz plik i wroc tutaj.
    echo.
    start notepad "%USERPROFILE%\.bdos\credentials.yaml"
    echo  Nacisnij dowolny klawisz gdy uzupelnisz credentials...
    pause >nul
    echo.
    echo  Generuje refresh token — otworzy sie przegladarka.
    echo  Zaloguj sie na konto Google i kliknij "Zezwol".
    echo.
    .venv\Scripts\bdos.exe auth
    if %errorlevel% neq 0 (
        echo.
        echo  [!] Cos poszlo nie tak. Sprobuj pozniej: bdos auth
        echo.
    ) else (
        echo  [OK] Refresh token zapisany
        echo.
    )
)

:: --- Git config ---
git config pull.rebase false >nul 2>&1

:: --- Git hooks ---
echo  Konfiguruje auto-aktualizacje po git pull...

powershell -Command "[System.IO.File]::WriteAllText('.git\hooks\post-merge', \"#!/bin/sh`n.venv/bin/python -m bdos.updater regenerate 2>/dev/null || .venv/Scripts/python -m bdos.updater regenerate 2>/dev/null || python -m bdos.updater regenerate 2>/dev/null`n\")"

copy /Y .git\hooks\post-merge .git\hooks\post-rewrite >nul 2>&1

if exist .git\hooks\post-merge (
    echo  [OK] Auto-aktualizacja skonfigurowana
) else (
    echo  [!] Nie udalo sie — po git pull uruchamiaj: bdos update --regenerate
)
echo.

:: --- Generuj CLAUDE.md i skille ---
echo  Generuje pliki konfiguracyjne...
.venv\Scripts\python.exe -m bdos.updater regenerate >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] CLAUDE.md, skille i hooki wygenerowane
) else (
    .venv\Scripts\bdos.exe update --regenerate >nul 2>&1
    if !errorlevel! equ 0 (
        echo  [OK] CLAUDE.md, skille i hooki wygenerowane
    ) else (
        echo  [!] Nie udalo sie — uruchom pozniej: bdos update --regenerate
    )
)
echo.

:: --- Sprawdz Claude Code ---
echo  Szukam Claude Code...

set "PATH=%USERPROFILE%\.local\bin;%USERPROFILE%\.claude\local\bin;%APPDATA%\npm;%PATH%"
for /f "tokens=2*" %%a in ('reg query "HKCU\Environment" /v Path 2^>nul') do set "PATH=%%b;%PATH%"

where claude >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] Claude Code znaleziony
    goto :done
)

echo  Claude Code nie jest zainstalowany. Instaluje...
echo  UWAGA: To moze potrwac do 10 minut — nie zamykaj okna!
echo.
powershell -Command "irm https://claude.ai/install.ps1 | iex"

:: Odswiez PATH z rejestru
for /f "tokens=2*" %%a in ('reg query "HKCU\Environment" /v Path 2^>nul') do set "PATH=%%b;%PATH%"
set "PATH=%USERPROFILE%\.local\bin;%USERPROFILE%\.claude\local\bin;%APPDATA%\npm;%PATH%"

where claude >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] Claude Code zainstalowany
    goto :done
)

echo.
echo  [!] Claude Code zainstalowal sie, ale terminal nie widzi komendy "claude".
echo.
echo  Co zrobic:
echo    1. Zamknij to okno
echo    2. Otworz NOWY terminal (cmd lub PowerShell)
echo    3. Wpisz ponizsze komendy:
echo.
echo       cd %CD%
echo       claude
echo.
echo  Jesli "claude" nadal nie dziala — wklej to w nowym terminalu:
echo    powershell -Command "irm https://claude.ai/install.ps1 | iex"
echo.
pause
goto :eof

:done
echo.
echo  ========================================
echo   GOTOWE!
echo  ========================================
echo.
echo  Nacisnij dowolny klawisz aby uruchomic Claude Code.
echo  Po uruchomieniu napisz: "Dodaj konto"
echo.
pause >nul
claude
