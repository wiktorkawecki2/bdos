@echo off
chcp 65001 >nul
title GADS - Instalacja

echo.
echo  ========================================
echo   GADS - Google Ads Management
echo   Instalator Windows
echo  ========================================
echo.

python --version >nul 2>&1
if %errorlevel% neq 0 goto :nopython

echo  [OK] Python znaleziony
python --version
echo.
goto :install

:nopython
echo  [!] Python nie jest zainstalowany.
echo.
echo  Pobierz z: https://python.org/downloads
echo  WAZNE: Zaznacz "Add Python to PATH"
echo.
echo  Po zainstalowaniu uruchom ten plik ponownie.
pause
start https://python.org/downloads
exit /b 1

:install
echo  Instaluje GADS...
echo.
pip install -e ".[all]" --quiet
if %errorlevel% neq 0 goto :installerr
echo  [OK] GADS zainstalowany
echo.
goto :dirs

:installerr
echo  [!] Blad instalacji. Sprobuj uruchomic jako administrator.
pause
exit /b 1

:dirs
if not exist "%USERPROFILE%\.gads" mkdir "%USERPROFILE%\.gads"
if not exist "%USERPROFILE%\.gads\accounts" mkdir "%USERPROFILE%\.gads\accounts"

if exist "%USERPROFILE%\.gads\credentials.yaml" goto :credok

echo  ========================================
echo  Teraz potrzebuje dane z Google Ads API.
echo  ========================================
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

set CLAUDE_CONFIG_DIR=%APPDATA%\Claude
if not exist "%CLAUDE_CONFIG_DIR%" mkdir "%CLAUDE_CONFIG_DIR%"

set CLAUDE_CONFIG=%CLAUDE_CONFIG_DIR%\claude_desktop_config.json

echo {> "%CLAUDE_CONFIG%"
echo   "mcpServers": {>> "%CLAUDE_CONFIG%"
echo     "gads": {>> "%CLAUDE_CONFIG%"
echo       "command": "python",>> "%CLAUDE_CONFIG%"
echo       "args": ["-m", "gads.integrations.mcp_server"]>> "%CLAUDE_CONFIG%"
echo     }>> "%CLAUDE_CONFIG%"
echo   }>> "%CLAUDE_CONFIG%"
echo }>> "%CLAUDE_CONFIG%"

echo  [OK] MCP podlaczony do Claude app
echo.
echo  ========================================
echo   GOTOWE!
echo  ========================================
echo.
echo  Co teraz:
echo    1. Zamknij i otworz ponownie Claude app
echo    2. Napisz: "Pokaz moje konta Google Ads"
echo.
echo  Zeby dodac konto:
echo    Napisz w Claude: "Dodaj konto, ID: 1234567890"
echo    Albo w terminalu: gads init nazwaKonta
echo.
pause
