---
description: Aktualizacja BDOS — sprawdź nową wersję, zaktualizuj core, CLAUDE.md i skille
---

Aktualizacja systemu BDOS do najnowszej wersji. Sprawdza dostępność aktualizacji, tworzy backup, pobiera zmiany z repozytorium, instaluje zależności i regeneruje konfigurację.

## Krok 1 — Sprawdź aktualną wersję

```bash
bdos update --check
```

Pokaż użytkownikowi wynik:
- **Jest aktualizacja** → przejdź do Kroku 2
- **Najnowsza wersja** → poinformuj i zakończ

## Krok 2 — Zaktualizuj

Zapytaj użytkownika czy chce zaktualizować. Jeśli tak:

```bash
bdos update
```

Komenda automatycznie:
1. Tworzy backup w `_backup/`
2. Pobiera zmiany (`git pull`)
3. Instaluje zależności (`pip install`)
4. Regeneruje CLAUDE.md i synchronizuje skille/komendy

Jeśli są lokalne zmiany w plikach core — komenda ostrzeże. Użytkownik decyduje:
- `bdos update --force` — kontynuuj mimo zmian (backup i tak się tworzy)
- Anuluj i sprawdź zmiany ręcznie

## Krok 3 — Pokaż co się zmieniło

Po udanej aktualizacji pokaż podsumowanie z outputu komendy:
- Czy backup został utworzony
- Co pobrał git pull (ile commitów, jakie pliki)
- Czy zależności się zmieniły
- Czy CLAUDE.md i skille zostały zsynchronizowane

## Dodatkowe flagi

| Flaga | Co robi |
|-------|---------|
| `bdos update --check` | Tylko sprawdza czy jest nowa wersja |
| `bdos update --force` | Aktualizuje mimo lokalnych zmian w core |
| `bdos update --regenerate` | Tylko regeneruje CLAUDE.md i skille (bez git pull) |
| `bdos update --rollback` | Przywraca z backupu (`_backup/`) |
| `bdos update --remote bidz` | Pull z innego remote'a (domyślnie: origin) |

## Rollback

Jeśli coś poszło nie tak po aktualizacji:

```bash
bdos update --rollback
```

## Ważne

- **NIE edytuj plików w `bdos/`** — aktualizacja je nadpisze
- Pliki użytkownika w `my/` **NIE są nadpisywane** przez aktualizację
- Po aktualizacji warto uruchomić `/bdos-check` na aktywnych kontach żeby sprawdzić czy wszystko działa
