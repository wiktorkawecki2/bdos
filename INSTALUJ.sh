#!/bin/bash
cd "$(dirname "$0")"

# Homebrew na Apple Silicon jest w /opt/homebrew, na Intel w /usr/local
# bash nie ładuje .zshrc, więc trzeba dodać ręcznie
if [ -f /opt/homebrew/bin/brew ]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
    if ! grep -q "brew shellenv" ~/.zprofile 2>/dev/null; then
        echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
        echo "  [OK] Homebrew dodany do PATH na stale"
    fi
elif [ -f /usr/local/bin/brew ]; then
    eval "$(/usr/local/bin/brew shellenv)"
    if ! grep -q "brew shellenv" ~/.zprofile 2>/dev/null; then
        echo 'eval "$(/usr/local/bin/brew shellenv)"' >> ~/.zprofile
    fi
fi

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


MIN_MINOR=12  # wymagany Python 3.12+

# --- Znajdz najlepszy Python (Homebrew > systemowy) ---
find_python() {
    local BREW_PREFIX=""
    if command -v brew &> /dev/null; then
        BREW_PREFIX="$(brew --prefix)"
    fi

    # Homebrew python3 (priorytet)
    if [ -n "$BREW_PREFIX" ] && [ -x "$BREW_PREFIX/bin/python3" ]; then
        local VER=$("$BREW_PREFIX/bin/python3" -c "import sys; print(sys.version_info.minor)" 2>/dev/null)
        if [ -n "$VER" ] && [ "$VER" -ge "$MIN_MINOR" ]; then
            echo "$BREW_PREFIX/bin/python3"
            return
        fi
    fi

    # python3 w PATH
    if command -v python3 &> /dev/null; then
        local VER=$(python3 -c "import sys; print(sys.version_info.minor)" 2>/dev/null)
        if [ -n "$VER" ] && [ "$VER" -ge "$MIN_MINOR" ]; then
            echo "python3"
            return
        fi
    fi
}

# --- Instaluj Python przez Homebrew ---
install_python() {
    if [ "$(uname)" != "Darwin" ]; then
        echo "  [!] Ten instalator jest tylko dla Maca."
        exit 1
    fi

    if ! command -v brew &> /dev/null; then
        echo "  Homebrew nie jest zainstalowany. Instaluje..."
        echo "  To moze potrwac kilka minut (pobiera ~1-2 GB)."
        echo "  Terminal poprosi o haslo do Maca — wpisz je i nacisnij Enter."
        echo ""
        /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
        if [ -f /opt/homebrew/bin/brew ]; then
            eval "$(/opt/homebrew/bin/brew shellenv)"
            if ! grep -q "brew shellenv" ~/.zprofile 2>/dev/null; then
                echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
            fi
        elif [ -f /usr/local/bin/brew ]; then
            eval "$(/usr/local/bin/brew shellenv)"
        fi
        if ! command -v brew &> /dev/null; then
            echo "  [!] Nie udalo sie zainstalowac Homebrew."
            echo "  Sprobuj recznie:"
            echo '    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
            echo "  Potem uruchom ten skrypt ponownie."
            exit 1
        fi
        echo "  [OK] Homebrew zainstalowany"
    fi

    echo "  Instaluje Python przez Homebrew..."
    echo "  To moze zajac kilka minut."
    echo ""
    brew install python
    brew link python --overwrite 2>/dev/null
}

# --- Szukaj Pythona ---
PYTHON=$(find_python)

if [ -z "$PYTHON" ]; then
    echo "  [!] Python 3.${MIN_MINOR}+ nie znaleziony."
    echo ""
    install_python

    PYTHON=$(find_python)
    if [ -z "$PYTHON" ]; then
        echo ""
        echo "  [!] Nie udalo sie zainstalowac Python 3.${MIN_MINOR}+"
        echo "  Sprobuj recznie: brew install python"
        exit 1
    fi
fi

PY_VERSION=$($PYTHON -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>/dev/null)
echo "  [OK] Python $PY_VERSION ($PYTHON)"
echo ""

# --- Instalacja BDOS ---
echo "  Instaluje BDOS..."
echo "  Pobieranie i instalacja pakietow — to moze zajac do 10 minut."
echo "  Prosze czekac..."
echo ""
$PYTHON -m pip install -e ".[all]" --quiet --disable-pip-version-check --no-warn-script-location --break-system-packages 2>/dev/null
if [ $? -ne 0 ]; then
    echo "  Ponawiam probe instalacji..."
    $PYTHON -m pip install -e ".[all]" --disable-pip-version-check --no-warn-script-location --break-system-packages
fi
if [ $? -ne 0 ]; then
    echo "  [!] Blad instalacji."
    echo ""
    echo "  Sprobuj:"
    echo "    $PYTHON -m pip install -e \".[all]\" --break-system-packages"
    echo ""
    exit 1
fi
echo "  [OK] BDOS zainstalowany"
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
    bdos auth
    if [ $? -eq 0 ]; then
        echo "  [OK] Refresh token zapisany"
    else
        echo ""
        echo "  [!] Cos poszlo nie tak. Sprobuj pozniej: bdos auth"
    fi
    echo ""
fi

# --- Git hooks ---
echo "  Konfiguruje auto-aktualizacje po git pull..."

REGEN_CMD='cd "$(git rev-parse --show-toplevel)" && (python3 -m bdos.updater regenerate 2>/dev/null || python -m bdos.updater regenerate) > /dev/null 2>&1'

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
    bdos update --regenerate > /dev/null 2>&1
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
