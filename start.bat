@echo off
cd /d "%~dp0"

:: Szukaj claude w typowych lokalizacjach
if exist "%USERPROFILE%\.local\bin\claude.exe" goto :found_local
if exist "%USERPROFILE%\.claude\local\bin\claude.exe" goto :found_claude
if exist "%APPDATA%\npm\claude.cmd" goto :found_npm

:: Nie znaleziono — zainstaluj
echo  Claude Code nie znaleziony. Instaluje...
echo.
powershell -Command "irm https://claude.ai/install.ps1 | iex"

if exist "%USERPROFILE%\.local\bin\claude.exe" goto :found_local
if exist "%USERPROFILE%\.claude\local\bin\claude.exe" goto :found_claude

echo.
echo  Nie udalo sie znalezc Claude Code po instalacji.
echo  Zamknij terminal, otworz nowy i wpisz: claude
pause
goto :eof

:found_local
set "CLAUDE_PATH=%USERPROFILE%\.local\bin"
goto :run

:found_claude
set "CLAUDE_PATH=%USERPROFILE%\.claude\local\bin"
goto :run

:found_npm
set "CLAUDE_PATH=%APPDATA%\npm"
set "CLAUDE_EXE=%APPDATA%\npm\claude.cmd"
goto :run

:run
echo  Znaleziono Claude Code: %CLAUDE_PATH%
:: Dodaj do PATH w bieżącej sesji
set "PATH=%CLAUDE_PATH%;%PATH%"
:: Dodaj do PATH na stałe (nowe terminale)
powershell -Command "[Environment]::SetEnvironmentVariable('Path', [Environment]::GetEnvironmentVariable('Path', 'User') + ';%CLAUDE_PATH%', 'User')"
echo  Dodano do PATH (biezaca sesja + na stale).
echo.
if defined CLAUDE_EXE (
    call "%CLAUDE_EXE%"
) else (
    claude
)
