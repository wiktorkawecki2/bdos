#!/bin/bash

echo ""
echo "  ╔═══════════════════════════════════════╗"
echo "  ║   GADS - Google Ads Management        ║"
echo "  ║   Instalator Mac/Linux                ║"
echo "  ╚═══════════════════════════════════════╝"
echo ""

# Sprawdź Python
if ! command -v python3 &> /dev/null; then
    echo "  [!] Python nie jest zainstalowany."
    echo ""
    echo "  Mac:   brew install python"
    echo "  Linux: sudo apt install python3 python3-pip"
    echo ""
    exit 1
fi

echo "  [OK] Python znaleziony: $(python3 --version)"
echo ""

# Zainstaluj pakiet
echo "  Instaluję GADS..."
pip3 install -e ".[all]" --quiet
echo "  [OK] GADS zainstalowany"
echo ""

# Stwórz katalog
mkdir -p ~/.gads/accounts

# Credentials
if [ -f ~/.gads/credentials.yaml ]; then
    echo "  [OK] Credentials już skonfigurowane"
else
    echo "  ═══════════════════════════════════════"
    echo "  Dane z Google Ads API:"
    echo "  ═══════════════════════════════════════"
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

# MCP dla Claude app
CLAUDE_CONFIG_DIR="$HOME/.config/Claude"
CLAUDE_CONFIG="$CLAUDE_CONFIG_DIR/claude_desktop_config.json"

# Mac path
if [ "$(uname)" = "Darwin" ]; then
    CLAUDE_CONFIG_DIR="$HOME/Library/Application Support/Claude"
    CLAUDE_CONFIG="$CLAUDE_CONFIG_DIR/claude_desktop_config.json"
fi

mkdir -p "$CLAUDE_CONFIG_DIR"

cat > "$CLAUDE_CONFIG" << 'EOF'
{
  "mcpServers": {
    "gads": {
      "command": "python3",
      "args": ["-m", "gads.integrations.mcp_server"]
    }
  }
}
EOF

echo "  [OK] MCP podłączony do Claude app"
echo ""
echo "  ╔═══════════════════════════════════════╗"
echo "  ║   GOTOWE!                             ║"
echo "  ╚═══════════════════════════════════════╝"
echo ""
echo "  1. Zamknij i otwórz ponownie Claude app"
echo "  2. Napisz: \"Pokaż moje konta Google Ads\""
echo ""
