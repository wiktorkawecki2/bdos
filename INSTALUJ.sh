#!/bin/bash
cd "$(dirname "$0")"

echo ""
echo "  ============================================"
echo "   BDOS AI by Krzysztof Bycina & Karol Dziedzic"
echo "   Instalator Mac"
echo "  ============================================"
echo ""

# --- Sprawdz Git ---
if command -v git &> /dev/null; then
    echo "  [OK] Git znaleziony"
    echo ""
else
    echo "  [!] Git nie jest zainstalowany."
    echo ""
    echo "  Na Macu Git instaluje sie razem z Xcode Command Line Tools."
    echo "  Instaluje..."
    echo ""
    xcode-select --install 2>/dev/null
    echo ""
    echo "  Poczekaj az instalacja sie zakonczy (okno systemowe),"
    echo "  potem uruchom ten skrypt ponownie."
    echo ""
    exit 1
fi

# --- Sprawdz/zainstaluj uv ---
if command -v uv &> /dev/null; then
    echo "  [OK] uv znaleziony"
else
    echo "  Instaluje uv (menedzer pakietow Python)..."
    echo ""
    curl -LsSf https://astral.sh/uv/install.sh | sh
    # Dodaj uv do PATH w biezacej sesji
    export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
    if ! command -v uv &> /dev/null; then
        echo ""
        echo "  [!] Nie udalo sie zainstalowac uv."
        echo "  Sprobuj recznie:"
        echo '    curl -LsSf https://astral.sh/uv/install.sh | sh'
        echo "  Potem uruchom ten skrypt ponownie."
        exit 1
    fi
fi
echo ""

# --- Instalacja BDOS (uv sync --all-extras pobiera Python + tworzy .venv + instaluje paczki) ---
echo "  Instaluje BDOS..."
echo "  uv pobiera Python 3.12 i instaluje pakiety — to moze zajac do 5 minut."
echo "  Prosze czekac..."
echo ""
uv sync --all-extras
if [ $? -ne 0 ]; then
    echo ""
    echo "  Ponawiam probe instalacji..."
    uv sync --all-extras --verbose
fi
if [ $? -ne 0 ]; then
    echo "  [!] Blad instalacji."
    echo ""
    echo "  Sprobuj:"
    echo "    uv sync --all-extras"
    echo ""
    exit 1
fi

PYTHON=".venv/bin/python"
PY_VERSION=$($PYTHON -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>/dev/null)
echo "  [OK] BDOS zainstalowany (Python $PY_VERSION)"
echo ""

# --- Wrapper bdos w /usr/local/bin ---
echo "  Konfiguruje komende bdos..."
BDOS_DIR="$(pwd)"
WRAPPER="/usr/local/bin/bdos"

# Sprobuj bez sudo, jesli nie ma uprawnien — z sudo
cat > /tmp/bdos-wrapper << WRAPEOF
#!/bin/sh
exec "$BDOS_DIR/.venv/bin/bdos" "\$@"
WRAPEOF

if [ -w /usr/local/bin ] || [ ! -d /usr/local/bin ]; then
    mkdir -p /usr/local/bin 2>/dev/null
    mv /tmp/bdos-wrapper "$WRAPPER"
    chmod +x "$WRAPPER"
else
    sudo mv /tmp/bdos-wrapper "$WRAPPER"
    sudo chmod +x "$WRAPPER"
fi

if [ -x "$WRAPPER" ]; then
    echo "  [OK] Komenda bdos dostepna globalnie"
else
    echo "  [!] Nie udalo sie utworzyc komendy bdos."
    echo "  Mozesz uzyc: .venv/bin/bdos"
fi
echo ""

# --- Zabezpieczenia credentials ---
mkdir -p .claude
if [ ! -f .claude/settings.local.json ]; then
    cat > .claude/settings.local.json << 'ENDJSON'
{
  "permissions": {
    "deny": [
      "Read(~/.bdos/credentials.yaml)"
    ]
  }
}
ENDJSON
    echo "  [OK] Blokada odczytu credentials aktywna"
fi

# --- Katalog konfiguracji ---
mkdir -p ~/.bdos

if [ ! -f ~/.bdos/credentials.yaml ]; then
    cp bdos/data/templates/credentials.yaml ~/.bdos/credentials.yaml
    chmod 600 ~/.bdos/credentials.yaml
    echo "  [OK] Plik credentials.yaml utworzony"
fi

# Sprawdz czy credentials sa uzupelnione (szablon nie ma refresh_token)
if ! grep -q "refresh_token" ~/.bdos/credentials.yaml 2>/dev/null; then
    echo ""
    echo "  ========================================"
    echo "   CREDENTIALS"
    echo "  ========================================"
    echo ""
    echo "  Otwieram plik credentials — uzupelnij swoimi danymi:"
    echo ""
    echo "    client_id      — Google Cloud Console, Credentials, OAuth 2.0"
    echo "    client_secret  — tam samo, obok client_id"
    echo "    developer_token — Google Ads, Narzedzia, Centrum API"
    echo ""
    echo "  Zapisz plik i wroc tutaj."
    echo ""
    open -t ~/.bdos/credentials.yaml
    echo "  Nacisnij Enter gdy uzupelnisz credentials..."
    read -r
    echo ""
    echo "  Generuje refresh token — otworzy sie przegladarka."
    echo "  Zaloguj sie na konto Google i kliknij \"Zezwol\"."
    echo ""
    .venv/bin/bdos auth
    if [ $? -eq 0 ]; then
        echo "  [OK] Refresh token zapisany"
    else
        echo ""
        echo "  [!] Cos poszlo nie tak. Sprobuj pozniej: bdos auth"
    fi
    echo ""
fi

# --- Git config ---
git config pull.rebase false 2>/dev/null

# --- Git hooks ---
echo "  Konfiguruje auto-aktualizacje po git pull..."

REGEN_CMD='cd "$(git rev-parse --show-toplevel)" && .venv/bin/python -m bdos.updater regenerate > /dev/null 2>&1'

printf '#!/bin/sh\n%s\n' "$REGEN_CMD" > .git/hooks/post-merge
chmod +x .git/hooks/post-merge

cp .git/hooks/post-merge .git/hooks/post-rewrite
chmod +x .git/hooks/post-rewrite

if [ -f ".git/hooks/post-merge" ]; then
    echo "  [OK] Auto-aktualizacja skonfigurowana"
else
    echo "  [!] Nie udalo sie — po git pull uruchamiaj: bdos update --regenerate"
fi
echo ""

# --- Generuj CLAUDE.md i skille ---
echo "  Generuje pliki konfiguracyjne..."
$PYTHON -m bdos.updater regenerate > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "  [OK] CLAUDE.md, skille i hooki wygenerowane"
else
    .venv/bin/bdos update --regenerate > /dev/null 2>&1
    if [ $? -eq 0 ]; then
        echo "  [OK] CLAUDE.md, skille i hooki wygenerowane"
    else
        echo "  [!] Nie udalo sie — uruchom pozniej: bdos update --regenerate"
    fi
fi
echo ""

# --- Sprawdz Claude Code ---
echo "  Szukam Claude Code..."

# Dodaj typowe lokalizacje do PATH
export PATH="$HOME/.local/bin:$HOME/.claude/local/bin:$PATH"

if command -v claude &> /dev/null; then
    echo "  [OK] Claude Code znaleziony"
else
    echo "  Claude Code nie jest zainstalowany. Instaluje..."
    echo "  UWAGA: To moze potrwac do 10 minut — nie zamykaj okna!"
    echo ""
    curl -fsSL https://claude.ai/install.sh | bash

    # Odswiez PATH
    export PATH="$HOME/.local/bin:$HOME/.claude/local/bin:$PATH"

    if command -v claude &> /dev/null; then
        echo "  [OK] Claude Code zainstalowany"
    else
        echo ""
        echo "  Claude Code wymaga nowego okna terminala."
        echo ""
        echo "  Co zrobic:"
        echo "    1. Zamknij to okno"
        echo "    2. Otworz nowy terminal"
        echo "    3. Wpisz:"
        echo "       cd $(pwd)"
        echo "       claude"
        echo '    4. Napisz: "Dodaj konto" lub "Pokaz moje konta"'
        echo ""
        exit 0
    fi
fi
echo ""

echo "  ========================================"
echo "   GOTOWE!"
echo "  ========================================"
echo ""
echo "  Nacisnij Enter aby uruchomic Claude Code."
echo '  Po uruchomieniu napisz: "Dodaj konto"'
echo ""
read -r
claude
