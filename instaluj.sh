#!/bin/bash

echo ""
echo "  ╔═══════════════════════════════════════╗"
echo "  ║   GADS - Google Ads Management        ║"
echo "  ║   Instalator Mac/Linux                ║"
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

    # Linux — apt lub dnf
    if command -v apt &> /dev/null; then
        echo "  Instaluję Python (apt)..."
        sudo apt update -qq && sudo apt install -y python3 python3-pip python3-venv
        if [ $? -eq 0 ]; then
            echo "  [OK] Python zainstalowany"
            return 0
        fi
    elif command -v dnf &> /dev/null; then
        echo "  Instaluję Python (dnf)..."
        sudo dnf install -y python3 python3-pip
        if [ $? -eq 0 ]; then
            echo "  [OK] Python zainstalowany"
            return 0
        fi
    fi

    echo "  Nie udało się zainstalować automatycznie."
    echo ""
    echo "  Zainstaluj ręcznie:"
    echo "    Mac:   brew install python"
    echo "    Ubuntu/Debian: sudo apt install python3 python3-pip"
    echo "    Fedora: sudo dnf install python3 python3-pip"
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
    if [ "$(uname)" = "Darwin" ]; then
        echo "  Zaktualizuj: brew install python@3.12"
    else
        echo "  Zaktualizuj Python do wersji 3.12+"
    fi
    exit 1
fi

echo "  [OK] Python $PY_VERSION"
echo ""

# --- Pip ---
PIP=""
if command -v pip3 &> /dev/null; then
    PIP="pip3"
elif command -v pip &> /dev/null; then
    PIP="pip"
else
    PIP="$PYTHON -m pip"
fi

# --- Instalacja GADS ---
echo "  Instaluję GADS..."
$PIP install -e ".[all]" --quiet 2>/dev/null
if [ $? -ne 0 ]; then
    $PYTHON -m pip install -e ".[all]" --quiet
fi
if [ $? -ne 0 ]; then
    echo "  [!] Błąd instalacji."
    echo ""
    echo "  Spróbuj:"
    echo "    $PYTHON -m pip install -e \".[all]\""
    echo ""
    exit 1
fi
echo "  [OK] GADS zainstalowany"
echo ""

# --- Katalog konfiguracji ---
mkdir -p ~/.gads

# --- Credentials ---
if [ -f ~/.gads/credentials.yaml ]; then
    echo "  [OK] Credentials już skonfigurowane"
else
    echo "  ═══════════════════════════════════════"
    echo "  Dane z Google Ads API"
    echo "  ═══════════════════════════════════════"
    echo ""
    echo "  Skąd wziąć te dane? Napisz w Claude:"
    echo "  \"Pomóż mi uzyskać dane do Google Ads API\""
    echo ""
    read -p "  Client ID: " CLIENT_ID
    read -p "  Client Secret: " CLIENT_SECRET
    read -p "  Developer Token: " DEV_TOKEN
    read -p "  Refresh Token: " REFRESH_TOKEN
    read -p "  MCC ID (Enter jeśli brak): " MCC_ID

    cat > ~/.gads/credentials.yaml << EOF
client_id: "$CLIENT_ID"
client_secret: "$CLIENT_SECRET"
refresh_token: "$REFRESH_TOKEN"
developer_token: "$DEV_TOKEN"
EOF

    if [ -n "$MCC_ID" ]; then
        echo "mcc_id: \"$MCC_ID\"" >> ~/.gads/credentials.yaml
    fi

    echo "  [OK] Credentials zapisane"
fi

echo ""

# --- Przestrzeń użytkownika (my/) ---
echo "  Przygotowuję Twoją przestrzeń..."
$PYTHON update.py regenerate > /dev/null 2>&1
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
echo "  Co teraz:"
echo "    1. Otwórz terminal w katalogu projektu"
echo "    2. Uruchom Claude Code: claude"
echo "    3. Napisz: \"Pokaż moje konta Google Ads\""
echo ""
echo "  Żeby dodać konto:"
echo "    Napisz w Claude Code: \"Dodaj konto, ID: 1234567890\""
echo "    Albo w terminalu: gads init nazwaKonta"
echo ""
echo "  Twoja przestrzeń:"
echo "    my/knowledge/  — Twoja wiedza (.md)"
echo "    my/commands/   — Twoje komendy dla Claude"
echo "    my/CLAUDE.md   — Twoje instrukcje dla Claude"
echo ""
