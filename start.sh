#!/bin/bash
cd "$(dirname "$0")"

# Szukaj claude w PATH
if command -v claude &> /dev/null; then
    claude
    exit
fi

# Szukaj w typowych lokalizacjach
for P in \
    "$HOME/.local/bin/claude" \
    "$HOME/.claude/local/bin/claude" \
    "/usr/local/bin/claude" \
    "/opt/homebrew/bin/claude"
do
    if [ -x "$P" ]; then
        echo "  Znaleziono Claude Code: $P"
        DIR=$(dirname "$P")
        echo "  Dodaje do PATH na stale..."
        if ! grep -q "$DIR" ~/.zshrc 2>/dev/null; then
            echo "export PATH=\"$DIR:\$PATH\"" >> ~/.zshrc
        fi
        if ! grep -q "$DIR" ~/.bashrc 2>/dev/null; then
            echo "export PATH=\"$DIR:\$PATH\"" >> ~/.bashrc
        fi
        export PATH="$DIR:$PATH"
        claude
        exit
    fi
done

# Nie znaleziono — zainstaluj
echo "  Claude Code nie znaleziony. Instaluje..."
echo ""
curl -fsSL https://claude.ai/install.sh | bash

# Odswiez PATH
export PATH="$HOME/.local/bin:$HOME/.claude/local/bin:$PATH"

if command -v claude &> /dev/null; then
    claude
    exit
fi

echo ""
echo "  Nie udalo sie znalezc Claude Code po instalacji."
echo "  Zamknij terminal, otworz nowy i wpisz: claude"
