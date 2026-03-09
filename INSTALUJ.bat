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
    goto :checkpython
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

:: --- Sprawdz Python ---
:checkpython
python --version >nul 2>&1
if %errorlevel% equ 0 (
    for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set "PYVER=%%v"
    echo  [OK] Python !PYVER! znaleziony
    :: Upewnij sie ze Scripts jest w PATH (tam laduje bdos.exe po pip install)
    for /f "delims=" %%p in ('python -c "import sys,os;print(os.path.join(os.path.dirname(sys.executable),'Scripts'))"') do set "PATH=%%p;!PATH!"
    echo.
    goto :install
)

:: Python nie w PATH — szukaj w AppData
for /f "delims=" %%p in ('dir /b /o-n "%LOCALAPPDATA%\Programs\Python\Python3*" 2^>nul') do (
    set "PYDIR=%LOCALAPPDATA%\Programs\Python\%%p"
    set "PATH=!PYDIR!;!PYDIR!\Scripts;!PATH!"
    python --version >nul 2>&1
    if !errorlevel! equ 0 (
        echo  [OK] Python znaleziony w !PYDIR!
        echo  Dodaje do PATH na stale...
        powershell -Command "[Environment]::SetEnvironmentVariable('Path', [Environment]::GetEnvironmentVariable('Path','User') + ';!PYDIR!;!PYDIR!\Scripts', 'User')"
        echo  [OK] PATH zaktualizowany
        echo.
        goto :install
    )
)

echo  [!] Python nie jest zainstalowany.
echo.

:: --- Sprobuj zainstalowac przez winget ---
winget --version >nul 2>&1
if %errorlevel% neq 0 goto :nowinget

echo  Instaluje Python automatycznie (winget)...
echo  To moze zajac kilka minut.
echo.

set "PY_INSTALLED=0"
for %%V in (3.13 3.12) do (
    if "!PY_INSTALLED!"=="0" (
        winget install Python.Python.%%V --source winget --accept-package-agreements --accept-source-agreements --silent >nul 2>&1
        if !errorlevel! equ 0 set "PY_INSTALLED=1"
    )
)
if "%PY_INSTALLED%"=="0" goto :nowinget

:: Odswiez PATH — szukaj zainstalowanego Pythona
for /f "delims=" %%p in ('dir /b /o-n "%LOCALAPPDATA%\Programs\Python\Python3*" 2^>nul') do (
    set "PYDIR=%LOCALAPPDATA%\Programs\Python\%%p"
    set "PATH=!PYDIR!;!PYDIR!\Scripts;!PATH!"
    goto :checkpyinstalled
)
:checkpyinstalled

python --version >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] Python zainstalowany
    python --version
    :: Dodaj do PATH na stale
    powershell -Command "[Environment]::SetEnvironmentVariable('Path', [Environment]::GetEnvironmentVariable('Path','User') + ';!PYDIR!;!PYDIR!\Scripts', 'User')"
    echo  [OK] Python dodany do PATH na stale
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
echo  Pobieranie i instalacja pakietow — to moze zajac do 10 minut.
echo  Prosze czekac...
echo.
python -m pip install -e ".[all]" --quiet --disable-pip-version-check --no-warn-script-location 2>nul
if %errorlevel% neq 0 (
    echo  Ponawiam probe instalacji...
    python -m pip install -e ".[all]" --disable-pip-version-check --no-warn-script-location
)
if %errorlevel% neq 0 goto :installerr
echo  [OK] BDOS zainstalowany
echo.
goto :security

:installerr
echo  [!] Blad instalacji.
echo.
echo  Sprobuj:
echo    1. Uruchom jako administrator (klik prawym, "Uruchom jako administrator")
echo    2. Sprawdz czy pip jest zainstalowany: python -m pip --version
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
    bdos auth
    if %errorlevel% neq 0 (
        echo.
        echo  [!] Cos poszlo nie tak. Sprobuj pozniej: bdos auth
        echo.
    ) else (
        echo  [OK] Refresh token zapisany
        echo.
    )
)

:: --- Git hooks ---
echo  Konfiguruje auto-aktualizacje po git pull...

(
    echo #!/bin/sh
    echo cd "$^(git rev-parse --show-toplevel^)" ^&^& ^(python3 -m bdos.updater regenerate 2^>/dev/null ^|^| python -m bdos.updater regenerate^) ^> /dev/null 2^>^&1
) > .git\hooks\post-merge

copy /Y .git\hooks\post-merge .git\hooks\post-rewrite >nul 2>&1

if exist .git\hooks\post-merge (
    echo  [OK] Auto-aktualizacja skonfigurowana
) else (
    echo  [!] Nie udalo sie — po git pull uruchamiaj: bdos update --regenerate
)
echo.

:: --- Generuj CLAUDE.md i skille ---
echo  Generuje pliki konfiguracyjne...
python -m bdos.updater regenerate >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] CLAUDE.md, skille i hooki wygenerowane
) else (
    bdos update --regenerate >nul 2>&1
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

:: Odswiez PATH z rejestru (installer dodaje sciezke do rejestru, ale biezacy terminal jej nie widzi)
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
