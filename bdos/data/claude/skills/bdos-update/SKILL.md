---
description: Aktualizacja BDOS — sprawdź nową wersję, zaktualizuj core, CLAUDE.md i skille
---

Aktualizacja systemu BDOS do najnowszej wersji.

## Krok 1 — Zaktualizuj

```bash
bdos update
```

Komenda automatycznie:
1. Sprawdza czy jest nowa wersja
2. Jeśli nie ma — informuje i kończy
3. Jeśli jest — tworzy backup, pobiera zmiany, instaluje zależności, regeneruje CLAUDE.md i skille

Jeśli są lokalne zmiany w plikach core — komenda ostrzeże. Użytkownik decyduje:
- `bdos update --force` — kontynuuj mimo zmian (backup i tak się tworzy)
- Anuluj i sprawdź zmiany ręcznie

## Krok 2 — Pokaż wynik

Przekaż użytkownikowi output komendy. Jeśli była aktualizacja — podsumuj co się zmieniło.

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

## Intenty

Jeśli przed aktualizacją Claude wprowadził zmiany w plikach `bdos/` (core), system:
1. Zapisał **intenty** (cele zmian) w `my/intents.yaml`
2. Po update porównuje SHA sprzed/po i sprawdza które pliki się zmieniły
3. Przy następnej sesji informuje: „Intenty: N do ponownego wdrożenia"
4. Claude proponuje reimplementację na nowym kodzie — za zgodą użytkownika

Intenty pozwalają zachować Twoje ulepszenia core po aktualizacji.

## Ważne

- **NIE edytuj plików w `bdos/`** — aktualizacja je nadpisze (ale intenty zapamiętają Twoje zmiany)
- Pliki użytkownika w `my/` **NIE są nadpisywane** przez aktualizację
- Po aktualizacji warto uruchomić `/bdos-check` na aktywnych kontach żeby sprawdzić czy wszystko działa
