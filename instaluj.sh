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

# --- Sprawdź Python ---
install_python() {
    echo "  [!] Python nie jest zainstalowany."
    echo ""

    # Mac — Homebrew
    if [ "$(uname)" = "Darwin" ]; then
        if command -v brew &> /dev/null; then
            echo "  Instaluję Python przez Homebrew..."
            echo "  To może zająć kilka minut."
            echo ""
            brew install python@3.12
            if [ $? -eq 0 ]; then
                echo ""
                echo "  [OK] Python zainstalowany"
                return 0
            fi
        else
            echo "  Homebrew nie jest zainstalowany. Instaluję..."
            echo "  To może potrwać kilka minut (pobiera ~1-2 GB)."
            echo "  Terminal poprosi o hasło do Maca — wpisz je i naciśnij Enter."
            echo ""
            /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
            # Dodaj brew do PATH w tej sesji
            if [ -f /opt/homebrew/bin/brew ]; then
                eval "$(/opt/homebrew/bin/brew shellenv)"
            elif [ -f /usr/local/bin/brew ]; then
                eval "$(/usr/local/bin/brew shellenv)"
            fi
            # Dodaj brew do .zprofile na stałe (jeśli jeszcze nie ma)
            if [ -f /opt/homebrew/bin/brew ]; then
                if ! grep -q "brew shellenv" ~/.zprofile 2>/dev/null; then
                    echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
                fi
            fi
            if command -v brew &> /dev/null; then
                echo ""
                echo "  [OK] Homebrew zainstalowany"
                echo "  Instaluję Python przez Homebrew..."
                brew install python@3.12
                if [ $? -eq 0 ]; then
                    echo ""
                    echo "  [OK] Python zainstalowany"
                    return 0
                fi
            else
                echo ""
                echo "  [!] Nie udało się zainstalować Homebrew."
                echo "  Spróbuj ręcznie:"
                echo "    /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
                echo "  Potem uruchom ten skrypt ponownie."
                exit 1
            fi
        fi
    fi

    echo "  Nie udało się zainstalować automatycznie."
    echo ""
    echo "  Zainstaluj ręcznie:"
    echo "    Mac:   brew install python"
    echo ""
    exit 1
}

# Szukaj python — preferuj python3.12 (Homebrew) nad systemowym python3
PYTHON=""
if command -v python3.12 &> /dev/null; then
    PYTHON="python3.12"
elif command -v python3 &> /dev/null; then
    PYTHON="python3"
elif command -v python &> /dev/null; then
    PYTHON="python"
fi

if [ -z "$PYTHON" ]; then
    install_python
    # Po instalacji sprawdź ponownie — preferuj 3.12
    if command -v python3.12 &> /dev/null; then
        PYTHON="python3.12"
    elif command -v python3 &> /dev/null; then
        PYTHON="python3"
    elif command -v python &> /dev/null; then
        PYTHON="python"
    else
        echo "  [!] Python nadal niedostępny. Uruchom skrypt ponownie."
        exit 1
    fi
fi

# Sprawdź wersję (min 3.12)
PY_VERSION=$($PYTHON -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>/dev/null)
PY_MAJOR=$($PYTHON -c "import sys; print(sys.version_info.major)" 2>/dev/null)
PY_MINOR=$($PYTHON -c "import sys; print(sys.version_info.minor)" 2>/dev/null)

if [ "$PY_MAJOR" -lt 3 ] || ([ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 12 ]); then
    echo "  [!] Python $PY_VERSION — wymagany 3.12+"
    echo ""
    if command -v brew &> /dev/null; then
        echo "  Instaluję Python 3.12 przez Homebrew..."
        echo "  To może zająć kilka minut."
        echo ""
        brew install python@3.12
        # Homebrew python3.12 może nie być w PATH — dodaj symlinki
        brew link python@3.12 --overwrite 2>/dev/null
        if command -v python3.12 &> /dev/null; then
            PYTHON="python3.12"
        elif [ -x /opt/homebrew/bin/python3.12 ]; then
            PYTHON="/opt/homebrew/bin/python3.12"
        elif command -v python3 &> /dev/null; then
            PYTHON="python3"
        fi
        PY_MAJOR=$($PYTHON -c "import sys; print(sys.version_info.major)" 2>/dev/null)
        PY_MINOR=$($PYTHON -c "import sys; print(sys.version_info.minor)" 2>/dev/null)
        PY_VERSION="$PY_MAJOR.$PY_MINOR"
        if [ "$PY_MAJOR" -lt 3 ] || ([ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 12 ]); then
            echo "  [!] Nie udało się zainstalować Python 3.12+"
            echo "  Spróbuj ręcznie: brew install python@3.12"
            exit 1
        fi
        echo "  [OK] Python $PY_VERSION zainstalowany"
        echo ""
    else
        echo "  Zainstaluj ręcznie: brew install python@3.12"
        exit 1
    fi
fi

echo "  [OK] Python $PY_VERSION"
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
    cp examples/credentials.yaml ~/.bdos/credentials.yaml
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

# --- Git hook: auto-regenerate po git pull ---
echo "  Konfiguruję auto-aktualizację po git pull..."
HOOK_FILE=".git/hooks/post-merge"
cat > "$HOOK_FILE" << 'HOOK'
#!/bin/sh
cd "$(git rev-parse --show-toplevel)" && python update.py regenerate > /dev/null 2>&1
HOOK
chmod +x "$HOOK_FILE"
if [ -f "$HOOK_FILE" ]; then
    echo "  [OK] Auto-aktualizacja skonfigurowana"
else
    echo "  [!] Nie udało się — po git pull uruchamiaj ręcznie: bdos update --regenerate"
fi
echo ""

# --- Przestrzeń użytkownika (my/) ---
echo "  Przygotowuję Twoją przestrzeń..."
$PYTHON update.py regenerate > /dev/null 2>&1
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
