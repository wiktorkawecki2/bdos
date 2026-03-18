# Integracje użytkownika

Miejsce na Twoje integracje z zewnętrznymi API (Merchant Center, MCP, inne).

## Jak dodać integrację

1. Utwórz plik `.py` w tym katalogu, np. `merchant_center.py`
2. Importuj w skillach lub skryptach:

```python
from my.integrations.merchant_center import get_products
```

3. Stwórz skill do integracji: `my/skills/merchant-center/SKILL.md`

## Dlaczego tu, nie w `bdos/integrations/`?

`bdos/integrations/` to core systemu — nadpisywane przy aktualizacji.
Pliki w `my/integrations/` przeżywają każdy update i są wersjonowane w fork mode.
