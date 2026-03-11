---
description: Aktualizacja BDOS — sprawdź nową wersję, zaktualizuj core, CLAUDE.md i skille
---

Aktualizacja systemu BDOS do najnowszej wersji.

## Krok 0 — Przygotowanie

**Fork mode** (użytkownik ma własne repo):
Przed aktualizacją zacommituj lokalne zmiany:

```bash
git status --short
git add my/ bdos_config.yaml && git commit -m "Lokalne zmiany przed aktualizacją BDOS"
```

**Standard mode** (bez własnego repo):
Nie trzeba nic commitować. Jeśli masz lokalne zmiany w core — `bdos update --force` automatycznie zrobi `git stash` (backup) przed aktualizacją i przywróci po niej.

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

## Krok 3 — Sprawdź intenty (OBOWIĄZKOWE po aktualizacji, POMIŃ w fork mode)

**Pomiń ten krok w fork mode** — tam zmiany core idą przez git merge, intenty nie są potrzebne.

**Zaraz po aktualizacji** (nie czekaj na następną sesję!) sprawdź czy użytkownik ma intenty do przywrócenia:

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.updater import get_pending_intents
pending = get_pending_intents()
if pending:
    for p in pending:
        print(f"- {p.get('file')}: {p.get('goal')}")
else:
    print("Brak intentów do przywrócenia.")
```

**Jeśli są pending intenty:**

Pokaż użytkownikowi listę:

> Po aktualizacji masz zmiany do przywrócenia:
>
> | Plik | Zmiana | Status |
> |------|--------|--------|
> | bdos/core/client.py | Dodaj retry 3x przy timeout | do wdrożenia |
> | bdos/engine/query_engine.py | Fix agregacji | już w kodzie ✓ |
>
> Chcesz przywrócić zmiany które jeszcze nie są w kodzie?

**Intenty ze statusem `already_in_code`** — kod z intentu jest już w aktualnym pliku (deweloper wdrożył tę samą zmianę w releaseie). **Od razu usuń** te intenty z `my/intents.yaml` — nie pytaj użytkownika o reimplementację. Poinformuj: "X zmian było już w nowej wersji — usunięte automatycznie."

**Pozostałe intenty** — jeśli użytkownik się zgodzi, dla każdego:

1. Przeczytaj **nową wersję pliku** (po aktualizacji)
2. Użyj pola `code` z intentu, aby wstawić snippet w odpowiednie miejsce (`where`)
3. Po wdrożeniu **każdego** intentu uruchom testy żeby upewnić się, że nic nie zepsuło
4. Usuń wdrożony intent z `my/intents.yaml`

**Jeśli użytkownik odmówi** — zostaw intenty w pliku. Będą czekać na kolejną sesję.

**Jeśli brak intentów** — pomiń ten krok, nie mów o nim użytkownikowi.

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

## Jak działają intenty

Intenty to mechanizm który **chroni Twoje zmiany w core** przed nadpisaniem przez aktualizację.

1. Edytujesz plik w `bdos/` → hook zapisuje intent w `my/intents.yaml` (cel + snippet kodu)
2. Robisz `bdos update` → core nadpisany nową wersją, Twoja zmiana zniknęła
3. **Krok 3 tego skilla** → od razu po update sprawdza intenty i proponuje przywrócenie
4. Claude reimplementuje zmianę na nowym kodzie (z pola `code` w intencie) → testy → gotowe

Intenty są w `my/` (nie nadpisywane przez update), więc przetrwają każdą aktualizację.

## Ważne

- **NIE edytuj plików w `bdos/`** — aktualizacja je nadpisze (ale intenty zapamiętają Twoje zmiany)
- Pliki użytkownika w `my/` **NIE są nadpisywane** przez aktualizację
- Po aktualizacji warto uruchomić `/bdos-check` na aktywnych kontach żeby sprawdzić czy wszystko działa
