Pokaż listę kont Google Ads w systemie.

Użyj modułu `gads.core.registry`:

```python
from gads.core.registry import Registry
registry = Registry()
accounts = registry.all()
```

Wyświetl tabelkę markdown z kolumnami:
- Nazwa (account.name — bez części po "|" jeśli jest)
- ID
- Waluta
- Reguł (len(account.rules))

Na końcu pokaż podsumowanie: ile kont, pod jakim MCC.
