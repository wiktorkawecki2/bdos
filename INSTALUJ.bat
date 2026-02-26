@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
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
    goto :checkpython
)

echo  [!] Git nie jest zainstalowany.
echo.

winget --version >nul 2>&1
if %errorlevel% neq 0 goto :nogitwinget

echo  Instaluje Git automatycznie (winget)...
winget install Git.Git --accept-package-agreements --accept-source-agreements --silent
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

:: --- Sprawdz Python ---
:checkpython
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

:: Probuj od najnowszej wersji
set "PY_INSTALLED=0"
for %%V in (3.14 3.13 3.12) do (
    if "!PY_INSTALLED!"=="0" (
        winget install Python.Python.%%V --accept-package-agreements --accept-source-agreements --silent >nul 2>&1
        if !errorlevel! equ 0 set "PY_INSTALLED=1"
    )
)
if "%PY_INSTALLED%"=="0" goto :nowinget

:: Odswiez PATH — szukaj zainstalowanego Pythona
for /f "delims=" %%p in ('dir /b /o-n "%LOCALAPPDATA%\Programs\Python\Python3*" 2^>nul') do (
    set "PATH=%LOCALAPPDATA%\Programs\Python\%%p\;%LOCALAPPDATA%\Programs\Python\%%p\Scripts\;%PATH%"
    goto :checkpyinstalled
)
:checkpyinstalled

python --version >nul 2>&1
if %errorlevel% equ 0 (
    echo.
    echo  [OK] Python zainstalowany automatycznie
    python --version
    echo.
    echo  WAZNE: Po zakonczeniu instalacji BDOS zamknij
    echo  ten terminal i otworz nowy, zeby PATH sie
    echo  odswiezyl. Potem mozesz uzywac komendy "bdos".
    echo.
    goto :install
)

:nowinget
echo  Nie udalo sie zainstalowac automatycznie.
echo.
echo  Zainstaluj recznie:
echo    1. Wejdz na https://python.org/downloads
echo    2. Pobierz najnowszego Pythona (min. 3.12)
echo    3. WAZNE: Zaznacz "Add Python to PATH"
echo    4. Uruchom ten plik ponownie
echo.
pause
start https://python.org/downloads
exit /b 1

:: --- Instalacja BDOS ---
:install
echo  Instaluje BDOS...
echo  Pobieranie i instalacja pakietow — to moze zajac 2-3 minuty.
echo  Prosze czekac...
echo.
python -m pip install -e ".[all]" --quiet --disable-pip-version-check --no-warn-script-location 2>nul
if %errorlevel% neq 0 (
    echo  Ponawiam probe instalacji...
    python -m pip install -e ".[all]" --disable-pip-version-check --no-warn-script-location 2>nul
)
if %errorlevel% neq 0 goto :installerr
echo  [OK] BDOS zainstalowany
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
if not exist "%USERPROFILE%\.bdos" mkdir "%USERPROFILE%\.bdos"

:: Kopiuj szablon credentials jesli jeszcze nie istnieje
if not exist "%USERPROFILE%\.bdos\credentials.yaml" (
    copy bdos\data\templates\credentials.yaml "%USERPROFILE%\.bdos\credentials.yaml" >nul
    echo  [OK] Plik credentials.yaml utworzony
)

:: Otworz plik jesli nie ma refresh_token (nie przeszedl bdos auth)
findstr /C:"refresh_token" "%USERPROFILE%\.bdos\credentials.yaml" >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo  Otwieram plik credentials — uzupelnij swoimi danymi i zapisz.
    echo  Potem wroc tutaj i nacisnij dowolny klawisz.
    echo.
    start notepad "%USERPROFILE%\.bdos\credentials.yaml"
    pause >nul
    echo.
    echo  Teraz wygeneruje refresh token — otworzy sie przegladarka.
    echo  Zaloguj sie na konto Google i kliknij "Zezwol".
    echo.
    bdos auth
    if %errorlevel% neq 0 (
        echo.
        echo  [!] Cos poszlo nie tak. Sprobuj pozniej recznie: bdos auth
        echo.
    ) else (
        echo  [OK] Refresh token zapisany
        echo.
    )
)

:: --- Git hooks: auto-regenerate po git pull (merge i rebase) ---
echo  Konfiguruję auto-aktualizację po git pull...
set "REGEN_CMD=cd "$(git rev-parse --show-toplevel)" ^&^& python -m bdos.updater regenerate ^> /dev/null 2^>^&1"

:: post-merge — odpala sie po git pull (domyslny merge)
(
    echo #!/bin/sh
    echo cd "$(git rev-parse --show-toplevel)" ^&^& python -m bdos.updater regenerate ^> /dev/null 2^>^&1
) > .git\hooks\post-merge

:: post-rewrite — odpala sie po git pull --rebase
(
    echo #!/bin/sh
    echo cd "$(git rev-parse --show-toplevel)" ^&^& python -m bdos.updater regenerate ^> /dev/null 2^>^&1
) > .git\hooks\post-rewrite

if exist .git\hooks\post-merge (
    echo  [OK] Auto-aktualizacja skonfigurowana (merge + rebase)
) else (
    echo  [!] Nie udalo sie — po git pull uruchamiaj recznie: bdos update --regenerate
)
echo.

:: --- Przestrzen uzytkownika (my/) ---
echo  Przygotowuje Twoja przestrzen...
python -m bdos.updater regenerate >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] CLAUDE.md i komendy wygenerowane
) else (
    echo  [!] Nie udalo sie wygenerowac — uruchom pozniej: bdos update --regenerate
)
echo.

:done
echo.
echo  ========================================
echo   GOTOWE!
echo  ========================================
echo.
echo  Twoja przestrzen (pliki, ktore NIGDY nie sa nadpisywane):
echo    my/knowledge/  — Twoja wiedza (.md)
echo    my/skills/     — Twoje skille
echo    my/commands/   — Twoje komendy
echo    my/CLAUDE.md   — Twoje instrukcje dla Claude
echo.

:: --- Sprawdz Claude Code ---
echo  Szukam Claude Code...

:: Dodaj typowe sciezki instalacji do PATH
set "PATH=%USERPROFILE%\.local\bin;%USERPROFILE%\.claude\local\bin;%APPDATA%\npm;%PATH%"
:: Odswiez PATH z rejestru (lapiemy sciezki dodane przez instalatory)
for /f "tokens=2*" %%a in ('reg query "HKCU\Environment" /v Path 2^>nul') do set "PATH=%%b;%PATH%"

where claude >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] Claude Code znaleziony
    goto :launchclaude
)

echo  Claude Code nie jest zainstalowany. Instaluje...
echo.
powershell -Command "irm https://claude.ai/install.ps1 | iex"

:: Odswiez PATH po instalacji
for /f "tokens=2*" %%a in ('reg query "HKCU\Environment" /v Path 2^>nul') do set "PATH=%%b;%PATH%"
set "PATH=%USERPROFILE%\.local\bin;%USERPROFILE%\.claude\local\bin;%APPDATA%\npm;%PATH%"

where claude >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] Claude Code zainstalowany
    goto :launchclaude
)

echo.
echo  ========================================
echo  Claude Code wymaga nowego okna terminala.
echo.
echo  Co zrobic:
echo    1. Zamknij to okno
echo    2. Otworz nowy terminal (cmd lub PowerShell)
echo    3. Wpisz:
echo       cd %CD%
echo       claude
echo    4. Napisz: "Dodaj konto" lub "Pokaz moje konta"
echo  ========================================
echo.
pause
goto :eof

:launchclaude
echo.
echo  Nacisnij dowolny klawisz aby uruchomic Claude Code.
echo  Po uruchomieniu napisz: "Dodaj konto" lub "Pokaz moje konta"
echo.
pause >nul
claude
