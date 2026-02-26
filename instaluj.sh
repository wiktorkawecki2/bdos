#!/bin/bash

# Homebrew na Apple Silicon jest w /opt/homebrew, na Intel w /usr/local
# bash nie ładuje .zshrc, więc trzeba dodać ręcznie
if [ -f /opt/homebrew/bin/brew ]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
    # Dodaj do .zprofile na stałe (żeby zsh też widział brew, node, claude)
    if ! grep -q "brew shellenv" ~/.zprofile 2>/dev/null; then
        echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
        echo "  [OK] Homebrew dodany do PATH na stałe"
    fi
elif [ -f /usr/local/bin/brew ]; then
    eval "$(/usr/local/bin/brew shellenv)"
    if ! grep -q "brew shellenv" ~/.zprofile 2>/dev/null; then
        echo 'eval "$(/usr/local/bin/brew shellenv)"' >> ~/.zprofile
    fi
fi

echo ""
echo "  ╔══════════════════════════════════════════════════════╗"
echo "  ║   BDOS AI by Krzysztof Bycina & Karol Dziedzic   ║"
echo "  ║   Instalator Mac                                 ║"
echo "  ╚══════════════════════════════════════════════════╝"
echo ""

MIN_MINOR=12  # wymagany Python 3.12+

# --- Znajdź najlepszy Python (Homebrew > systemowy) ---
find_python() {
    # Homebrew python3 ma priorytet (jest w PATH dzięki brew shellenv)
    local BREW_PREFIX=""
    if command -v brew &> /dev/null; then
        BREW_PREFIX="$(brew --prefix)"
    fi

    # Sprawdź Homebrew python3 (najnowszy zainstalowany)
    if [ -n "$BREW_PREFIX" ] && [ -x "$BREW_PREFIX/bin/python3" ]; then
        local VER=$("$BREW_PREFIX/bin/python3" -c "import sys; print(sys.version_info.minor)" 2>/dev/null)
        if [ -n "$VER" ] && [ "$VER" -ge "$MIN_MINOR" ]; then
            echo "$BREW_PREFIX/bin/python3"
            return
        fi
    fi

    # Sprawdź python3 w PATH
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
        echo "  Homebrew nie jest zainstalowany. Instaluję..."
        echo "  To może potrwać kilka minut (pobiera ~1-2 GB)."
        echo "  Terminal poprosi o hasło do Maca — wpisz je i naciśnij Enter."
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
            echo "  [!] Nie udało się zainstalować Homebrew."
            echo "  Spróbuj ręcznie:"
            echo '    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
            echo "  Potem uruchom ten skrypt ponownie."
            exit 1
        fi
        echo "  [OK] Homebrew zainstalowany"
    fi

    echo "  Instaluję Python przez Homebrew (najnowsza wersja)..."
    echo "  To może zająć kilka minut."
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
        echo "  [!] Nie udało się zainstalować Python 3.${MIN_MINOR}+"
        echo "  Spróbuj ręcznie: brew install python"
        exit 1
    fi
fi

PY_VERSION=$($PYTHON -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>/dev/null)
echo "  [OK] Python $PY_VERSION ($PYTHON)"
echo ""

# --- Instalacja BDOS ---
echo "  Instaluję BDOS..."
echo "  Pobieranie i instalacja pakietów — to może zająć 2-3 minuty."
echo "  Proszę czekać..."
echo ""
$PYTHON -m pip install -e ".[all]" --quiet --disable-pip-version-check --no-warn-script-location --break-system-packages 2>/dev/null
if [ $? -ne 0 ]; then
    $PYTHON -m pip install -e ".[all]" --disable-pip-version-check --no-warn-script-location --break-system-packages
fi
if [ $? -ne 0 ]; then
    echo "  [!] Błąd instalacji."
    echo ""
    echo "  Spróbuj:"
    echo "    $PYTHON -m pip install -e \".[all]\" --break-system-packages"
    echo ""
    exit 1
fi
echo "  [OK] BDOS zainstalowany"
echo ""

# --- Katalog konfiguracji ---
mkdir -p ~/.bdos

# Kopiuj szablon credentials jeśli jeszcze nie istnieje
if [ ! -f ~/.bdos/credentials.yaml ]; then
    cp bdos/data/templates/credentials.yaml ~/.bdos/credentials.yaml
    chmod 600 ~/.bdos/credentials.yaml
    echo "  [OK] Plik credentials.yaml utworzony"
fi

# Otwórz plik jeśli nie ma refresh_token (nie przeszedł bdos auth)
if ! grep -q "refresh_token" ~/.bdos/credentials.yaml 2>/dev/null; then
    echo ""
    echo "  Otwieram plik credentials — uzupełnij swoimi danymi i zapisz."
    echo "  Potem wróć tutaj i naciśnij Enter."
    echo ""
    echo "  (Jeśli plik się nie otworzył, w nowym terminalu wpisz: bdos config)"
    echo ""
    open -t ~/.bdos/credentials.yaml
    read -r
    echo ""
    echo "  Teraz wygeneruję refresh token — otworzy się przeglądarka."
    echo "  Zaloguj się na konto Google i kliknij \"Zezwól\"."
    echo ""
    bdos auth
    if [ $? -eq 0 ]; then
        echo "  [OK] Refresh token zapisany"
    else
        echo ""
        echo "  [!] Coś poszło nie tak. Spróbuj później ręcznie: bdos auth"
    fi
    echo ""
fi

# --- Git hooks: auto-regenerate po git pull (merge i rebase) ---
echo "  Konfiguruję auto-aktualizację po git pull..."
REGEN_CMD='cd "$(git rev-parse --show-toplevel)" && (python3 -m bdos.updater regenerate 2>/dev/null || python -m bdos.updater regenerate) > /dev/null 2>&1'

# post-merge — odpala się po git pull (domyślny merge)
printf '#!/bin/sh\n%s\n' "$REGEN_CMD" > .git/hooks/post-merge
chmod +x .git/hooks/post-merge

# post-rewrite — odpala się po git pull --rebase
printf '#!/bin/sh\n%s\n' "$REGEN_CMD" > .git/hooks/post-rewrite
chmod +x .git/hooks/post-rewrite

if [ -f ".git/hooks/post-merge" ]; then
    echo "  [OK] Auto-aktualizacja skonfigurowana (merge + rebase)"
else
    echo "  [!] Nie udało się — po git pull uruchamiaj ręcznie: bdos update --regenerate"
fi
echo ""

# --- Przestrzeń użytkownika (my/) ---
echo "  Przygotowuję Twoją przestrzeń..."
$PYTHON -m bdos.updater regenerate > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "  [OK] CLAUDE.md i komendy wygenerowane"
else
    echo "  [!] Nie udało się wygenerować — uruchom później: bdos update --regenerate"
fi
echo ""

# --- Sprawdź Claude Code ---
if command -v claude &> /dev/null; then
    echo "  [OK] Claude Code znaleziony"
else
    echo "  Claude Code nie jest zainstalowany."
    echo ""
    if command -v npm &> /dev/null; then
        echo "  Instaluję Claude Code..."
        npm install -g @anthropic-ai/claude-code 2>/dev/null
    elif command -v brew &> /dev/null; then
        echo "  Instaluję Node.js i Claude Code..."
        brew install node
        npm install -g @anthropic-ai/claude-code 2>/dev/null
    fi

    if command -v claude &> /dev/null; then
        echo "  [OK] Claude Code zainstalowany"
    else
        echo ""
        echo "  [!] Nie udało się zainstalować Claude Code automatycznie."
        echo "  Zainstaluj ręcznie:"
        echo "    brew install node"
        echo "    npm install -g @anthropic-ai/claude-code"
        echo ""
    fi
fi
echo ""

echo ""
echo "  ╔═══════════════════════════════════════╗"
echo "  ║   GOTOWE!                             ║"
echo "  ╚═══════════════════════════════════════╝"
echo ""
echo "  Twoja przestrzeń (pliki, które NIGDY nie są nadpisywane):"
echo "    my/knowledge/  — Twoja wiedza (.md)"
echo "    my/skills/     — Twoje skille"
echo "    my/commands/   — Twoje komendy"
echo "    my/CLAUDE.md   — Twoje instrukcje dla Claude"
echo ""
echo "  Naciśnij Enter aby uruchomić Claude Code."
echo "  Po uruchomieniu napisz: \"Dodaj konto\" lub \"Pokaż moje konta\""
echo ""
read -r
claude
