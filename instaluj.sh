#!/bin/bash

# Homebrew na Apple Silicon jest w /opt/homebrew, na Intel w /usr/local
# bash nie ładuje .zshrc, więc trzeba dodać ręcznie
if [ -f /opt/homebrew/bin/brew ]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
elif [ -f /usr/local/bin/brew ]; then
    eval "$(/usr/local/bin/brew shellenv)"
fi

echo ""
echo "  ╔═══════════════════════════════════════╗"
echo "  ║   GADS - Google Ads Management        ║"
echo "  ║   Instalator Mac                      ║"
echo "  ╚═══════════════════════════════════════╝"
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
            echo "  Homebrew nie jest zainstalowany."
            echo "  Zainstaluj Homebrew:"
            echo ""
            echo "    /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
            echo ""
            echo "  Potem uruchom ten skrypt ponownie."
            exit 1
        fi
    fi

    echo "  Nie udało się zainstalować automatycznie."
    echo ""
    echo "  Zainstaluj ręcznie:"
    echo "    Mac:   brew install python"
    echo ""
    exit 1
}

# Szukaj python3 lub python
PYTHON=""
if command -v python3 &> /dev/null; then
    PYTHON="python3"
elif command -v python &> /dev/null; then
    PYTHON="python"
fi

if [ -z "$PYTHON" ]; then
    install_python
    # Po instalacji sprawdź ponownie
    if command -v python3 &> /dev/null; then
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
        if command -v python3.12 &> /dev/null; then
            PYTHON="python3.12"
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

# --- Środowisko wirtualne (venv) ---
VENV_DIR=".venv"
if [ ! -d "$VENV_DIR" ]; then
    echo "  Tworzę środowisko Python..."
    $PYTHON -m venv "$VENV_DIR"
fi
source "$VENV_DIR/bin/activate"
echo "  [OK] Środowisko Python gotowe"
echo ""

# --- Instalacja GADS ---
echo "  Instaluję GADS..."
echo "  Pobieranie i instalacja pakietów — to może zająć 2-3 minuty."
echo "  Proszę czekać..."
echo ""
pip install -e ".[all]" --quiet --disable-pip-version-check --no-warn-script-location 2>/dev/null
if [ $? -ne 0 ]; then
    pip install -e ".[all]" --disable-pip-version-check --no-warn-script-location
fi
if [ $? -ne 0 ]; then
    echo "  [!] Błąd instalacji."
    echo ""
    echo "  Spróbuj:"
    echo "    source .venv/bin/activate && pip install -e \".[all]\""
    echo ""
    exit 1
fi
echo "  [OK] GADS zainstalowany"
echo ""

# --- Katalog konfiguracji ---
mkdir -p ~/.gads

# --- Przestrzeń użytkownika (my/) ---
echo "  Przygotowuję Twoją przestrzeń..."
python update.py regenerate > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "  [OK] CLAUDE.md i komendy wygenerowane"
else
    echo "  [!] Nie udało się wygenerować — uruchom później: gads update --regenerate"
fi
echo ""

echo ""
echo "  ╔═══════════════════════════════════════╗"
echo "  ║   GOTOWE!                             ║"
echo "  ╚═══════════════════════════════════════╝"
echo ""
echo "  Następny krok — dane uwierzytelniające Google Ads API:"
echo ""
echo "    1. Aktywuj środowisko:  source .venv/bin/activate"
echo "    2. Uruchom Claude Code: claude"
echo "    3. Napisz: \"Pomóż mi skonfigurować dane do Google Ads API\""
echo "       Claude przeprowadzi Cię przez cały proces krok po kroku."
echo ""
echo "  WAŻNE: Przy każdym nowym terminalu najpierw:"
echo "    cd $(pwd)"
echo "    source .venv/bin/activate"
echo ""
echo "  Twoja przestrzeń (pliki, które NIGDY nie są nadpisywane):"
echo "    my/knowledge/  — Twoja wiedza (.md)"
echo "    my/skills/     — Twoje skille"
echo "    my/commands/   — Twoje komendy"
echo "    my/CLAUDE.md   — Twoje instrukcje dla Claude"
echo ""
