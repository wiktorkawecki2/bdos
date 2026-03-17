# BDOS — Co nowego

Krótki opis nowych funkcji i jak ich używać. Pełne szczegóły techniczne → `CHANGELOG.md`.

---

## v1.0.4

### Analiza sezonowości

Nowa komenda: **`/bdos-sezonowosc`**

Odpowiada na pytanie: **czy wydajemy odpowiednie kwoty w tym miesiącu?** Porównuje ostatnie 30 dni z tym samym okresem rok temu na 4 poziomach:

1. **Kampanie** — pełny obraz konta, porównanie per kampania (wydatki, konwersje, ROAS teraz vs ub.r.)
2. **Typy produktów** — które kategorie rosną, które spadają
3. **Marki** — które marki sprzedają się lepiej/gorzej niż rok temu
4. **Konkretne produkty** — niedowydatki (top ub.r., teraz bez ruchu), marnotrawcy (wydatki bez konwersji), top performers

System automatycznie zapisuje wzorzec sezonowy do konta — przy kolejnych analizach i zmianach budżetu uwzględnia w jakiej fazie sezonu jesteśmy.

Jak użyć: *"sprawdź sezonowość konta X"* lub *"czy wydajemy odpowiednio?"* lub `/bdos-sezonowosc`

### Nowe mutacje

- **Harmonogram reklam** — gotowe mutacje `set_ad_schedule` / `remove_ad_schedule` do ustawiania dni i godzin wyświetlania reklam na kampaniach
- **Wykluczanie produktów po Item ID** — `manage_listing_groups` obsługuje teraz `item_ids` oprócz `product_types`

### Bezpieczeństwo — wstrzymywanie PMax z item_id

Przy wstrzymywaniu kampanii PMax, która ma listing groups per item_id, BDOS sprawdza czy te same produkty nie są wykluczone w innych kampaniach. Bez tego sprawdzenia produkty mogłyby przestać się wyświetlać.

---

## v1.0.3

### Analiza kanałów PMax

Nowa komenda: **`/bdos-pmax-channels`**

Pokaże gdzie idą wydatki w Twoich kampaniach PMax — ile na Shopping, ile na YouTube, Display, Search. Dla każdej kampanii:
- Rozpoznaje typ (feed-only / full PMax / no-feed) na podstawie zasobów
- Wykrywa wycieki — np. kampania feed-only która zaczęła wydawać na Display lub YouTube
- Pokazuje ile budżetu zjada Dynamic Remarketing i jaki ma ROAS
- Sprawdza engaged-view — ile konwersji Google przypisuje po obejrzeniu wideo bez kliknięcia, i jaki jest realny ROAS po ich odjęciu

Jak użyć: *"sprawdź kanały PMax na koncie X"* lub `/bdos-pmax-channels`

### Preferencje konta

Możesz ustalić stałe zasady dla konta — np. "nie chce broad match", "max 2000/msc na PMax", "focus na nowych klientach".

Jak użyć: po prostu powiedz *"zapisz w preferencjach konta że nie chcę broad match"* — w dowolnym momencie, przy dowolnym zadaniu. BDOS zapisze to na stałe i będzie respektować przy każdej analizie i zmianie na koncie.

Żeby zobaczyć aktualne preferencje: *"pokaż preferencje konta X"*
Żeby usunąć: *"usuń preferencję o broad match"*

### Kontekst konta

BDOS automatycznie uwzględnia konfigurację konta w każdej analizie:
- Odnosi wyniki do Twojego target ROAS/CPA — np. *"CPA 22 PLN — prawie 2x powyżej celu 12 PLN"*
- Ostrzega o sezonowości przy zmianach budżetu
- Przypomina o zaległych zadaniach

Nie musisz za każdym razem powtarzać swoich celów — wystarczy raz ustawić przez `/bdos-setup` lub dodać poszczególne elementy osobno (preferencje, target ROAS, sezonowość).

---

## v1.0.2

### Fork mode — intenty

Gdy aktualizacja BDOS nadpisuje Twoje zmiany w core, system automatycznie tworzy intent z opisem co zostało zmienione i dlaczego. Przy następnym uruchomieniu Claude zaproponuje reimplementację na nowym kodzie.

Nie musisz nic robić — BDOS sam wykryje i zaproponuje rozwiązanie.

---

## v1.0.1

### Instalacja przez uv

Nowy menedżer pakietów **uv** — automatycznie pobiera Python 3.12, tworzy izolowane środowisko, pinuje wersje paczek. Instalacja jest szybsza i bardziej niezawodna.

**Nowi użytkownicy**: `INSTALUJ.bat` (Windows) lub `bash INSTALUJ.sh` (Mac) — uv zainstaluje się automatycznie.

**Obecni użytkownicy**: `bdos update` działa bez zmian (pip). Jeśli chcesz przejść na uv — uruchom ponownie `INSTALUJ.bat` / `bash INSTALUJ.sh`. Nie jest to wymagane — pip nadal działa.

---

## v1.0.0

Pierwsza stabilna wersja BDOS.
