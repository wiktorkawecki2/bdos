# Kompendium Wiedzy Karola Dziedzica

**Wersja:** 2.0
**Data utworzenia:** 2026-02-21
**Źródła:** 126 webinarów, 71 lekcji kursowych (Google Ads + Analytics), 1048+ wątków Slack Q&A (6 kanałów), 2072 tematy z indeksu nagrań
**Zakres:** Kompletna baza wiedzy — PPC, GA4, GTM, Consent Mode, Looker Studio, Feed, Merchant Center, platformy e-commerce, diagnostyka

---

## SPIS TREŚCI

1. [Performance Max (PMax)](#1-performance-max-pmax)
2. [Kampanie Search / Tekstowe](#2-kampanie-search--tekstowe)
3. [Kampanie Produktowe (PLA / Standard Shopping)](#3-kampanie-produktowe-pla--standard-shopping)
4. [Optymalizatory konwersji (Bidding Strategies)](#4-optymalizatory-konwersji-bidding-strategies)
5. [Kampanie GDN (Sieć reklamowa)](#5-kampanie-gdn-sieć-reklamowa)
6. [Kampanie YouTube](#6-kampanie-youtube)
7. [Kampanie Demand Gen / Discovery](#7-kampanie-demand-gen--discovery)
8. [Remarketing i Audiences](#8-remarketing-i-audiences)
9. [Konwersje i Śledzenie](#9-konwersje-i-śledzenie)
10. [Google Analytics 4 (GA4)](#10-google-analytics-4-ga4)
11. [Google Tag Manager (GTM)](#11-google-tag-manager-gtm)
12. [Feed produktowy i Merchant Center](#12-feed-produktowy-i-merchant-center)
13. [Słowa kluczowe i Negatywy](#13-słowa-kluczowe-i-negatywy)
14. [Reklamy (RSA) i Zasoby](#14-reklamy-rsa-i-zasoby)
15. [Budżet i Skalowanie](#15-budżet-i-skalowanie)
16. [Struktura konta i Higiena](#16-struktura-konta-i-higiena)
17. [Consent Mode i Prywatność](#17-consent-mode-i-prywatność)
18. [Narzędzia i Automatyzacja](#18-narzędzia-i-automatyzacja)
19. [Branże i Przypadki Specjalne](#19-branże-i-przypadki-specjalne)
20. [Benchmarki i Liczby](#20-benchmarki-i-liczby)
21. [Błędne Praktyki (Czego NIE robić)](#21-błędne-praktyki-czego-nie-robić)
22. [Zmiany w Google Ads (2024-2026)](#22-zmiany-w-google-ads-2024-2026)
23. [Relacje z Klientami i Biznes](#23-relacje-z-klientami-i-biznes)
24. [Looker Studio i Raportowanie](#24-looker-studio-i-raportowanie)
25. [Platformy e-commerce](#25-platformy-e-commerce)
26. [Cross-domain i Multi-domain](#26-cross-domain-i-multi-domain)
27. [Call Tracking, Iframe i Zaawansowane Śledzenie](#27-call-tracking-iframe-i-zaawansowane-śledzenie)
28. [Zawieszenie konta, Wyklikiwanie, Weryfikacja](#28-zawieszenie-konta-wyklikiwanie-weryfikacja)
29. [Diagnostyka i Troubleshooting](#29-diagnostyka-i-troubleshooting)
30. [Zasady "Zawsze" i "Nigdy"](#30-zasady-zawsze-i-nigdy)

---

## 1. PERFORMANCE MAX (PMAX)

### Zasady fundamentalne

- **PMAX z feedem BEZ zasobów** = rekomendowany model dla e-commerce. To jest stara kampania produktowa inteligentna pod zmienioną nazwą.
- **PMAX z feedem + zasoby = zły pomysł** — dodanie zasobów przesuwa budżet na kanały display/wideo, co zaburza wyniki. Należy je rozdzielić na osobne kampanie.
- **PMAX bez feeda (tylko zasoby)** = powinien być uruchamiany jako OSTATNI typ kampanii, dopiero po udanych testach GDN/Demand Gen.
- **PMAX NIE jest rozwiązaniem dla usług** — dla większości usługowych MSP PMAX może nie istnieć i mieliby lepsze efekty. Klasyczny Search daje lepszą kontrolę i skuteczność.
- **Nie zaczynaj od PMAX** — rozpoczynanie kampanii od PMAXów jest absolutnie nierekomendowane.
- **Sugerowane jest usunięcie zasobów z kampanii PMAX w sklepach internetowych** — PMAX w e-commerce powinien działać wyłącznie na feedzie.
- **PMax dla usług — mocne stanowisko**: "W zdecydowanej większości przypadków PMax dla usług nie jest rekomendowany z perspektywy biznesowej." Testuj dopiero PO testach GDN + Demand Gen + YouTube na sprawdzonym targetowaniu.

### Optymalizacja i skalowanie

- **Minimalna liczba konwersji**: PMAX wymaga ok. 60-90 konwersji/miesiąc do prawidłowej optymalizacji. Przy zbyt małej liczbie danych lepiej wrócić do standardowej kampanii produktowej.
- **Skalowanie ROAS jest paraboliczne, nie liniowe** — nie można w nieskończoność skalować przy tym samym ROASie.
- **Bezpieczne skalowanie budżetów**: ~20% wzrostu na każde 50 konwersji.
- **Target ROAS początkowy**: ustaw na obecnym poziomie lub 10-20% niżej, potem zwiększ o 10-20% co 50 konwersji.
- **ROAS jako siatka bezpieczeństwa finansowego** — nie jako cel sam w sobie.
- **Gdy ROAS > target — zwiększ budżet (nie ROAS)**.
- **Optymalizacja PMAX dla usług**: sprawdź Search Terms, sprawdź placementy Display, sprawdź konwersje z Search vs Display vs YouTube.
- **Zarządzanie budżetem PMax w branży sezonowej** — osobne zasady.

### Struktura i segmentacja

- **NIGDY nie proponuj podziału grup zasobów (asset groups)** w kampaniach PMax dla e-commerce — podział produktów powinien być wyłącznie na poziomie kampanii.
- **Podział na asset groups technicznie nic nie daje** — cała kampania optymalizuje pod ROAS. Asset groups mają sens tylko przy podziale zasobów kreatywnych per kategoria, "czego i tak nie chcemy." Google'owi account managerowie rekomendują split na asset groups — to NIE jest rekomendacja Karola.
- **Segmentacja wg**: marka, kategoria, cena, marża, custom_label, bestsellery vs reszta, zombie.
- **1-4% produktów generuje 80-90% sprzedaży**. Wydziel bestsellery do osobnego PMAXa.
- **Costly/zombie produkty**: osobna kampania z 5-10% budżetu.
- **Zombie vs Pretendenci**: Zombie = niekonwertujące, Pretendenci = konwertujące ale z niskim ROAS.
- **Analiza zombie**: rozszerz zakres do 90 dni.
- **System pokazuje tylko ~100-150 z 1000+ produktów** — dlatego segmentacja jest konieczna.
- **Jedna kampania z dużym budżetem > wiele kampanii z małym budżetem** (przy podobnych marżach/cenach).

### Brand w PMAX

- **Wykluczenie brandu od dnia 1** z kampanii sprzedażowych PMAX.
- **Osobna kampania PMAX brandowa** — przejmuje ruch brandowy.
- **Strategia**: PMax performance = wyklucz brand/frazy. PMax brand = wyklucz wszystko co NIE zawiera brandu (zwykle przez skrypt).
- **Budżet kampanii brandowej**: sprawdź jaki % budżetu stanowił brand w oryginalnej kampanii, przenieś ten budżet do kampanii brandowej.
- **Kampania brandowa = max 10% całkowitego budżetu konta**.
- **W kampaniach Brand (PMax Brand, Search Brand) wykluczaj pełne długie frazy non-brand w dopasowaniu ścisłym (EXACT)** — nie używaj broad/phrase, bo mogą blokować ruch brandowy.

### Sygnały i audience

- **Sygnały w PMAX z feedem (bez zasobów) praktycznie NIE wpływają na działanie kampanii** — służą głównie do targetowania części display/wideo.
- **Listy klientów (Customer Match)** lepiej używać jako wykluczenia niż targetowanie.
- **PMAX ma wbudowany remarketing dynamiczny** — osobne kampanie remarketingowe są zbędne.
- **Nie przypisuj wartości nowym klientom** — przełącz system, żeby skupiał się na nowych i ignorował powracających. Wymaga konfiguracji parametru `new_customer` na stronie.

### Znane problemy

- **PMAX często ukrywa brand search/remarketing za dobrze wyglądającymi statystykami** — weryfikuj skryptami (PMaxScript.com, skrypt Krzysztofa Byciny).
- **PMAX "new customers only"** — Google przyznał bug w tej funkcji.
- **PMAX max 100 keyword exclusions** — problem dla B2B z tysiącami negatywów, lepiej zostać na Standard Shopping.
- **Sporadycznie PMAX z max conv value może generować CPC >100 zł** — wycinaj takie produkty natychmiast.
- **PMax lokalne** — wymaga konfiguracji zasobów wideo.

### Przenoszenie produktów między kampaniami PMAX

- Struktura: Root SUBDIVISION node → child UNIT_INCLUDED lub UNIT_EXCLUDED per product_item_id
- **TOP pattern:** UNIT_EXCLUDED catch-all + UNIT_INCLUDED dla konkretnych product IDs
- **Pozostałe pattern:** UNIT_INCLUDED catch-all + UNIT_EXCLUDED dla konkretnych product IDs
- API: `assetGroupListingGroupFilterOperation` via REST API mutate

---

## 2. KAMPANIE SEARCH / TEKSTOWE

### Konfiguracja

1. Nowa kampania > Bez podpowiedzi dotyczących celu > Wyszukiwarka
2. **WYŁĄCZ sieć reklamową** w kampanii Search — zawsze!
3. Lokalizacja: opcja nr 2 ("Użytkownicy znajdujący się we wskazanych lokalizacjach")
4. Języki: polski + angielski (minimum)
5. Stawki: zacznij od ręcznego CPC
6. Budżet: wpisz budżet dzienny

### Struktura

- **Grupy reklam = liczba landing page'ów**.
- **Podział keywords po match type w osobne grupy/kampanie = przestarzała technika** (muzeum w 2025). Jedna grupa z różnymi match type.
- **Osobna kampania Brand** (słowa brandowe) — optymalizator: Target Impression Share (zawsze)
- **Osobna kampania TXT/Search** (słowa generyczne)
- **Osobna kampania DSA** (dynamiczna)
- **Krzyżowe wykluczenia między kampaniami!** — każda fraza trafia tylko do jednej kampanii
- **Wyróżniki wymuszające osobne kampanie**: typ, sieć, język, lokalizacja, urządzenie, harmonogram.

### DSA (Dynamic Search Ads)

- **DSA uzupełnia Search** — wyklucz słowa kluczowe z kampanii Search w DSA.
- **Wyklucz słowa kluczowe konkurencji z DSA** — ryzyko wstrzyknięcia nazwy marki konkurenta.
- 3 metody targetowania: cały serwis / kategorie / konkretne URL-e
- Wyklucz podstrony nierelewantne (blog, kariera, regulamin)
- **Perpetuum Mobile**: DSA łapie frazy, których nie ma w kampanii statycznej → analizujesz → dodajesz do Search → wyklucz z DSA → cykl się powtarza.

### AI Max

- **AI Max = szersze broad match** — nie rewolucja, nie włączaj do osiągnięcia 100% pokrycia rynku.
- **Włączaj AI Max DOPIERO na samym końcu optymalizacji**, gdy kampania już działa pod CPA/ROAS i brakuje nowych słów kluczowych.
- **Jeżeli biznes nie dowozi** — włączenie AI Max "pogrąży" dodatkowo.
- Google może cicho włączać AI Max na kampaniach Search — sprawdzaj co miesiąc przez API v23.

### Optymalizacja (etapy)

**Dni 1-3: Wyrywanie chwastów**
1. Codziennie sprawdzaj hasła wyszukiwane
2. Pobierz listę do Excela (lepsze niż wbudowane wykluczanie)
3. Wykluczaj słowa, które na PEWNO nie pasują

**Tydzień 1-2: Weryfikacja podejrzanych fraz**
- Słowa "podejrzane" — nie wykluczaj od razu
- Nałóż filtr na konwersje — sprawdź, czy generują wyniki
- Jeśli brak konwersji przy wielu kliknięciach → wyklucz

**Miesiąc 1+: Optymalizacja konwersyjna**
- Analizuj CPA/ROAS per słowo kluczowe
- Podnoś stawki na konwertujące słowa
- Sprawdź udział w wyświetleniach (Impression Share)
- Reklama musi być w górnym boksie (top 4)

---

## 3. KAMPANIE PRODUKTOWE (PLA / STANDARD SHOPPING)

- **Na start ZAWSZE PLA, nie PMax** — PMax dopiero po zebraniu danych konwersji (~15 konwersji).
- **Standard Shopping = punkt startowy z ręczną kontrolą CPC**.
- **Przejście PLA → PMAX**: po 30-50 makrokonwersji. Można używać eksperymentów Google Ads do weryfikacji.

### Konfiguracja

1. Nowa kampania > Bez celu > Produktowa > Standardowa
2. Wybierz konto Merchant Center
3. Strategia: ręczne CPC (na start)
4. Grupuj produkty według marży

### Optymalizacja

- Search terms w Shopping są kluczowe — regularnie wykluczaj śmieci
- Produkty bez sprzedaży po X kliknięciach → obniż stawkę lub wyłącz
- Grupuj produkty po custom_label w feedzie (np. bestsellery, zombie, nowe)
- Monitoruj udział w wyświetleniach
- **Warianty produktów w feedzie** wpływają na skuteczność kampanii — testuj konsolidację vs rozdzielenie.
- **Wydzielanie grup reklam na podstawie ROAS** — produkty z różnym ROAS do osobnych grup.

### Benchmarki PLA/PMax

- **CTR**: 1% (Shopping/PLA), 1-1.5% w PMAX z feedem = standard.
- **Realny CPC**: 30% średniej CPC z Keyword Planner.
- **50-100 kliknięć na produkt** = minimum do statystycznie wiarygodnych danych konwersji.

---

## 4. OPTYMALIZATORY KONWERSJI (BIDDING STRATEGIES)

### Ścieżka progresji — usługi (lead gen)

1. **Ręczne CPC** (0-15 konwersji/30d)
2. **Maksymalizuj liczbę konwersji** (15+ konw.)
3. **Target CPA** (od 30 konw.)

### Ścieżka progresji — e-commerce

1. **Ręczne CPC** (0-15 konwersji/30d)
2. **Maksymalizuj wartość konwersji** (15+ konw.)
3. **Target ROAS** (od 50 konw.)

### Ścieżka progresji — deweloperzy / wiele mikroakcji

1. **Ręczne CPC** (0-15 konw.)
2. **Maksymalizuj liczbę konwersji** (cel końcowy)

### Zasady

- **Maximize Clicks = "świadome palenie budżetu"** — praktycznie bezużyteczne. Generuje ruch o gorszej jakości. System NIE nauczy się szybciej, paradoksalnie będzie się uczył dłużej przez naukę na gorszych danych. "Max kliknięć stara się generować maksymalną liczbę kliknięć bez uwzględniania ich jakości. Na kluczowych frazach (droższych) często nie wyświetla reklam lub wyświetla je niżej."
- **eCPC nie istnieje** — Google usunęło tę opcję. Jest tylko ręczne CPC.
- **Max Value** gdy produkty mają różne ceny; **Max Conversions** gdy wartości podobne.
- **Ustawienie CPA**: wpisz koszt konwersji z ostatnich 30 konwersji. Jeżeli kampania "ma czkawkę", podbij o 10-20%.
- **NIE sugeruj obniżania optymalizatora** — tylko przeskok na wyższy poziom.
- **Kampanie brandowe Search**: zawsze Target Impression Share (99%).
- **Ręczne CPC — stawka +20% do tego co pokazuje planer** na start.
- **Absolutnie nie polecam max liczby kliknięć lub udziału w wyświetleniach** do zbierania danych.
- **Demand Gen — start od Maximize Conversions BEZ tCPA** — system musi się nauczyć. Po 15 zakupach można zmienić cel.
- **Warunki uruchomienia kampanii z automatycznym biddingiem**: próg 50 konwersji/30 dni. (Uwaga: kampanie SDC / Smart Display już nie istnieją — zostały wchłonięte przez PMax.)

### Przerwa w kampanii

- **Krótka przerwa (do kilku godzin)**: poczekaj, powinno wrócić.
- **Dłuższa przerwa**: obniż optymalizator o jeden poziom (np. z tCPA na Max Conversions), by ponownie napędzić kampanię.

### Eksperymenty

- Służą do bezpiecznego testowania zmian optymalizatorów
- Warto wyłączyć synchronizację — efekt eksperymentu powinien być najpierw omówiony i przemyślany
- Nie pozwól systemowi automatycznie wdrożyć zmian

---

## 5. KAMPANIE GDN (SIEĆ REKLAMOWA)

### Konfiguracja

1. Nowa kampania > Bez celu > Sieć reklamowa > Standardowa
2. Lokalizacja: ZAWSZE opcja nr 2
3. Języki: polski + angielski (nie "wszystkie języki")
4. Stawki: ręczne CPC
5. **PO UTWORZENIU: wyklucz aplikacje mobilne!** (mobileappcategory::69500 = All Apps)

### Wykluczanie aplikacji mobilnych — KRYTYCZNE

- System domyślnie wyświetla w aplikacjach → przepalony budżet
- Ruch z aplikacji = ludzie przypadkowo klikający przy zamykaniu reklamy
- Użyj Google Ads Editora: Kategorie > Kategorie aplikacji mobilnych (wykluczenia) > All Apps
- Dla PMAX/DEMAND_GEN: wyklucz ręcznie w Google Ads UI
- **Wykluczanie z poziomu MCC**: Zasoby wspólne > Kategorie aplikacji mobilnych.

### 3 fundamentalne targetowania (użyj ZAWSZE)

1. **Niestandardowe zamiary (Custom Intent)**: osoby które szukały fraz w Google. 30-50 konkretnych słów kluczowych.
2. **Niestandardowe zainteresowania (Custom Affinity)**: osoby odwiedzające konkretne strony/aplikacje. Strony konkurencji, portale tematyczne.
3. **Targetowanie kontekstowe (Keyword Targeting)**: reklama obok treści zawierającej słowa kluczowe.

### Targetowania do UNIKANIA

- Odbiorcy o podobnych zainteresowaniach (predefiniowani) — zbyt szerokie
- Odbiorcy na rynku (predefiniowani) — system często źle przypisuje zainteresowania
- **WYŁĄCZ rozszerzenie zasięgu kierowania pozytywnego** przy KAŻDEJ grupie reklam!
- **WYŁĄCZ kierowanie zoptymalizowane** w każdej kampanii Display.

### Optymalizacja

1. Sprawdź aplikacje mobilne — najczęstsze źródło przepalonego budżetu
2. Wyklucz placementy bez konwersji — po zebraniu danych
3. Wyklucz placementy z drogą konwersją — 2-3x powyżej średniej
4. Zmień optymalizator — po 10-15 konwersjach
5. Optymalizuj kreacje — edytuj istniejące reklamy, nie twórz nowych
6. **Wyklucz kanały YouTube** z kampanii displayowych jeśli nieodpowiednie.
7. **Wykluczaj treści kontrowersyjne** i nieodpowiednie miejsca docelowe (brand safety).

### GDN dla B2B

- Sprawdza się w ~1 na 10 przypadków.
- Nie ma sposobu wyłączenia konkretnych kombinacji elastycznych reklam GDN.

---

## 6. KAMPANIE YOUTUBE

### Przed startem — 2 wymagania

1. Podepnij piksel konwersji Google Ads (NIE cele z Analytics!) — piksel daje dane o konwersjach po kliknięciu I po wyświetleniu. Różnica może być 10-krotna!
2. Połącz panel Ads z kanałem YouTube

### Typy kampanii

| Cel | Typ kampanii | Rozliczanie |
|-----|-------------|-------------|
| Konwersja | Zachęcenie do konwersji | CPA / Max Conversions |
| Zasięg kanału | Niestandardowa kampania wideo | CPV |
| Dotarcie z przekazem | In-stream niemożliwa do pominięcia | CPM |
| Sekwencja | Sekwencja reklam | CPV / CPM |

### Konfiguracja kampanii konwersyjnej

- Stawki: Maximize Conversions, potem CPA
- Sieć partnerska: WYŁĄCZ na start
- Urządzenia: WYŁĄCZ TELEWIZORY (nie konwertują)
- Capping: 5 wyświetleń/tyg, 2/dzień

### Formaty wideo

- Filmy MUSZĄ być na YouTube (mogą być jako unlisted/niepubliczne).
- **Wszystkie formaty warto dodać** — pionowe, poziome, kwadratowe.
- Można wrzucić na własny kanał; logo dodaje się osobno w panelu reklamowym.
- Można dodać do **5 filmów per reklama** (jeśli różne formaty).

### Benchmarki YouTube

- **CPV dla TrueView (YouTube)**: 6-12 groszy (prawidłowo targetowane).
- **Zwiększenie liczby obejrzeń vs skuteczny zasięg** — różne typy kampanii, różne trade-offy.

---

## 7. KAMPANIE DEMAND GEN / DISCOVERY

### Zasady

- **Rozdzielaj kampanie zasięgowe na osobne kampanie** (YouTube osobno, Demand Gen osobno, GDN osobno) — kontrola budżetu i ocena skuteczności każdego kanału.
- **Demand Gen nie pokazuje**, który placement (YouTube/Discover/Gmail) generuje konwersje.
- **Start BEZ tCPA** — system musi się nauczyć. Budżet: 50/50 z kampanią GDN (równoległy test).

### Konfiguracja

1. Nowa kampania > Bez celu > Discovery/Demand Gen
2. Stawki: START od Maximize Conversions (BEZ tCPA!)
3. tCPA dodaj dopiero po zebraniu danych (15+ zakupów)
4. **Wyklucz telewizory** z urządzeń.

### 3 metody targetowania (każda w OSOBNEJ grupie reklam)

1. **Wyszukiwane hasła** — NAJSKUTECZNIEJSZE. 30-50 haseł konwertujących z kampanii Search.
2. **Strony internetowe** — portale branżowe, strony konkurencji
3. **Aplikacje** — jeśli w branży istnieją dedykowane aplikacje

### Dodatkowe targetowania

- **Zdarzenia z życia** (life events) jako opcja targetowania — ślub, przeprowadzka, zmiana pracy.
- **Dane demograficzne** jako warstwa dodatkowa.
- **Zoptymalizowane kierowanie** — zachowaj ostrożność, testuj skuteczność.

### Benchmarki

- **CTR dla Demand Gen (Gmail/Discover)**: 0.5-1%.

---

## 8. REMARKETING I AUDIENCES

### Zasada fundamentalna

**Każda lista remarketingowa = OSOBNA KAMPANIA (nie grupa reklam)**

### Dlaczego osobne kampanie

- Brak rywalizacji między grupami
- Budżet kontrolowany na poziomie kampanii
- Każda kampania ma INNY cel konwersji (etap lejka)

### Cele per lista

- Porzucony koszyk → cel: zakup
- Oglądał produkt → cel: dodanie do koszyka
- Był na stronie kontaktu → cel: wysłanie formularza

### Remarketing dynamiczny

- E-commerce: użyj pliku Merchant Center
- ID produktów w pliku produktowym i warstwie danych POWINNY być takie same — technicznie mogą się różnić, ale lepiej jak są tożsame.
- PMAX ma wbudowany remarketing dynamiczny — osobne kampanie remarketingowe zbędne.
- **Konfiguracja tagu remarketingu dynamicznego**: tag z parametrami produktów (ecomm_prodid, ecomm_pagetype, ecomm_totalvalue).

### RLSA (Remarketing Lists for Search Ads)

- Każda lista = osobna KAMPANIA
- Minimalny rozmiar listy: 1000 użytkowników (Search)
- **Wyklucz listy remarketingowe z kampanii źródłowych** — zapobiegaj nakładaniu się.

### Consent Mode a remarketing

- **Wdrożenie Consent Mode wpływa na rozmiary list remarketingowych** — bez zgody użytkownicy nie trafiają na listy.
- **Remarketing audience matching nie jest 1:1** z odwiedzającymi stronę. Żywotność cookies i inne czynniki zmniejszają match rate.

### Monitorowanie

- Udział w wyświetleniach w sieci reklamowej — 50% = można podwójny budżet
- Średnia częstotliwość wyświetleń na użytkownika — jeśli >35, ustaw capping

---

## 9. KONWERSJE I ŚLEDZENIE

### Implementacja

- **Rekomendowany sposób**: konwersje przez witrynę (tag/piksel), NIE import z GA4. Import z GA4 = dodatek, nie główne źródło.
- **Dane z tagów mają przewagę technologiczną nad importem z GA4**.
- **Akceptowalna różnica danych**: +/- 10-20% między Analytics a panelem sklepu.
- **80% różnica** między GA4 a panelem = poważny problem — eksportuj ID transakcji, porównaj z panelem.
- **Z server-side, proxy i Measurement Protocol** można osiągnąć 90-95% pokrycia transakcji w ekstremalnych przypadkach.

### Konfiguracja konwersji Google Ads

1. W GTM: nowy tag > Google Ads Conversion Tracking
2. Conversion ID + Conversion Label z panelu Google Ads
3. Trigger: zdarzenie konwersji (np. purchase, generate_lead)
4. Przesyłaj wartość konwersji + ID transakcji (e-commerce)
5. Przetestuj w trybie Preview
6. **Domena konwersji**: przy konfiguracji wpisz `test.pl` (nie swoją domenę) lub kliknij "użyj tylko Google Ads."

### Konwersje rozszerzone (Enhanced Conversions)

- Konfiguracja przez GTM + Data Layer
- Zmienne warstwy danych: email, phone, name, address
- Tag: Google Ads Conversion Tracking z włączonymi danymi użytkownika
- Służą do lepszego matchowania konwersji (cross-device)
- **Dla lead gen**: dodaj enhanced conversions (email z formularza) zamiast wartości konwersji.

### Purchase event — timing

- **Jeśli purchase odpala PO powrocie z bramki płatności** i użytkownicy nie wracają → system nie zarejestruje konwersji. Rozwiązanie: odpal purchase event PRZED przekierowaniem do bramki, potem oddzielnie wysyłaj informacje o zwrotach (refund).
- **Szybszy powrót z bramki płatności** poprawia tracking. Jeśli PayU lub inne bramki nie przekierowują szybko — zmień plugin lub przenieś event.

### Mikrokonwersje

- **Dodawaj mikrokonwersje dopiero gdy makrokonwersji jest za mało**. Kolejność: zakupy → koszyki → inne interakcje.
- **Współczynnik mikro+makro konwersji nie powinien przekraczać 10%**.
- **NIE przypisuj wartości konwersjom usługowym (lead gen)** — zaburza uczenie.

### Zdarzenia i eventy

- **Osobne eventy > połączone**: Gdy śledzisz wiele typów formularzy, lepiej osobne eventy per formularz niż jeden event z parametrami. Parametry można dodać do każdego eventu.
- **Nie dodawaj ręcznie eventów do listy GA4** jeśli wysyłane przez GTM — spowoduje duplikację. Eventy pojawiają się automatycznie po odpaleniu. Dodawaj je do "key events" (kluczowych wydarzeń) dla atrybucji.
- **Okno konwersji = czas decyzji klienta**: Zbyt długie — dane przesunięte. Zbyt krótkie — ucięte dane.
- **10-sekundowe zaangażowanie**: Można śledzić przez event `user_engagement` lub event niestandardowy, łączyć z segmentami w eksploracji.

### Różnice między platformami

- **Google Ads**: przypisuje 100% konwersji swoim kampaniom (model atrybucji dzieli TYLKO między kampaniami Ads)
- **Facebook**: przypisuje 100% swoim kampaniom
- **GA4**: dzieli konwersje między WSZYSTKIE kanały na ścieżce
- **Żaden system nie pokazuje idealnej prawdy**. Analytics jest "najbliżej prawdy".
- **Biznesowo bliżej prawdy jest GA4** — Google Ads bliżej fantazji (jeśli wiele kanałów dostarcza ruchu).
- **Różnice GA4 vs TikTok/HubSpot/Facebook** to norma — każda platforma mierzy inaczej. Skupiaj się na konwersjach w GA4, nie na matchowaniu sesji/użytkowników.

### Cross-device

- **Konwersje cross-device NIE powinny być sumowane z regularnymi konwersjami** — nakładają się.

### Rozbieżności Ads vs Analytics

- **Nie ma raportu który 1:1 pokaże takie same dane w Ads i Analytics** — to dwa różne podejścia.
- Biznesowo najbliżej będą dane w zakładce eksploracje gdzie przecinamy parametry źródło/medium + łączne przychody.
- **W Ads POWINNO BYĆ WIĘCEJ konwersji niż w Analytics** — zweryfikuj implementację i metodę zliczania (każda konwersja vs jedna na sesję).
- Kampanie o nazwie "(organic)" w google/cpc pojawiają się m.in. przez tematy consentowe — powszechne zjawisko.
- **Rozwiązanie na rozbieżności**: dodaj ręczne UTM do kampanii Google Ads.

### Konwersje offline i CRM

- **Śledzenie konwersji offline i integracja CRM** — łączenie danych z Ads z danymi sprzedażowymi.
- **Call trackery mogą wstrzykiwać dane do Ads/GA4** dla śledzenia konwersji telefonicznych. Dla leadów email: append GCLID, sparuj z zamówieniem, wstrzyknij jako offline conversions.

### Analiza prawdziwego wpływu kanałów

1. Wrzuć do Excela realne wartości sprzedaży brutto i porównaj z danymi w GA4
2. Pogrupuj kanały i w eksploracji GA4 przypisz im odpowiednie przychody
3. Przemnóż przychody przez różnicę w przychodach brutto sklepu a wynikami w GA4
4. Na podstawie analizy wolumenu ruchu doszacuj wpływ kanałów płatnych na direct/organic

---

## 10. GOOGLE ANALYTICS 4 (GA4)

### Wstępna konfiguracja

1. Strefa czasowa: Polska (Europe/Warsaw)
2. Waluta: PLN
3. Stwórz strumień danych: typ "Sieć" > wpisz URL witryny
4. Włącz wyszukiwanie wewnętrzne (sprawdź parametry query stringa)
5. Połącz z Google Ads, Search Console, Merchant Center
6. Wyklucz ruch wewnętrzny (filtr IP lub metoda GA4)
7. Ustaw grupowanie kanałów niestandardowe
8. **Wyklucz parametr `fbclid`** i inne niechciane parametry z URL.

### GA4 — kluczowe zasady

- **GA4 bez pełnej konfiguracji konwersji** dostarcza tylko dane o ruchu, nie pozwala ocenić skuteczności marketingu.
- **Refundy w GA4**: brak natywnej metryki "przychód minus zwroty". Rozwiązanie: obliczone dane (calculated metrics) w GA4, lub pole niestandardowe w Looker Studio.
- **Konwersje wspomagane** = martwy temat w GA4 (były w GA3). W GA4 konwersje są dzielone na liczby niecałkowite. Użyj Attribution paths (Reklama > Ścieżki atrybucji).
- **Jedno GMC per domena** (potwierdzone). Drugie będzie usuwać.
- **Tożsamość raportowania** — przełączanie Mieszana/Zależne od urządzenia zmienia dane historyczne. Można zmienić w dowolnym momencie.
- **GA4 dane NIE zmieniają się retroaktywnie** — raz zapisane, są finalne.
- **Debug View w GA4 nie zawsze działa** — znany problem. Jeśli dane lądują poprawnie w raportach, błędy Debug View można ignorować.
- **GA4 key events** (dawniej "konwersje") = aktualna terminologia od końca 2025.
- **GA4 darmowy eksport do BigQuery** — dostępny dla wszystkich kont (w przeciwieństwie do GA3).

### Atrybucja i źródło/medium

- **ZAWSZE używaj source/medium, NIE default channel grouping** — defaultowe grupowanie w GA4 może błędnie klasyfikować ruch.
- **GA4 NIE rozpoznaje fbclid jako Facebook** — bez UTM-ów ruch z FB może być błędnie przypisany. Zawsze używaj UTM-ów dla kampanii nie-Google.
- **"Organic" lub "not set" w kampaniach Google Ads = znany powszechny bug** — rozwiązanie: dodaj ręczne UTM-y do kampanii Ads oprócz autotaggingu. Problem powtarza się od lat.
- **Szablon UTM dla Google Ads**: `{lpurl}?utm_source=google&utm_medium=cpc&utm_campaign=kampania`
- **GA4 używa UTM gdy brak GCLID** — nie powinny się duplikować. Jeśli widzisz duplikację, sprawdź czy kody GA4 nie odpalają się 2x na stronie.
- **"Unassigned" source** często oznacza, że dane jeszcze się przetwarzają. Przy analizie świeżych danych to normalne.
- **Jedna konwersja przypisana do wielu źródeł = data-driven attribution** — to normalne zachowanie w GA4.
- **Dodanie domeny do "niechcianych odesłań"** = ruch z niej staje się direct.
- **Wyklucz `accounts.google.com`** z odesłań — zapobiega przypisaniu logowań Google jako referral.

### Eksploracje GA4

- **Używaj eksploracji, NIE raportów standardowych** do rzetelnej analizy.
- **Free-form exploration** = główne narzędzie analityczne. Krzyżuj wymiary jak source/medium z eventami, przychodami i innymi metrykami.
- **Path exploration i sequence path exploration** — do zrozumienia ścieżek użytkowników.
- **Segment overlap** — identyfikacja nakładających się grup odbiorców.
- **Regex w eksploracji**: filtr "matches regular expression" z wzorcem `.**(page1|page2|page3).**` do filtrowania wielu stron.
- Raporty eksploracji pozwalają budować lejki konwersji (np. sesja → produkt → koszyk → zakup)
- Wymiary niestandardowe — analizuj przez eksploracje, nie standardowe raporty
- **Progowanie danych** — pojawia się w eksploracji gdy używane są parametry użytkownika (anonimizacja)

### Grupowanie kanałów

- Defaultowe grupowanie kanałów w Analytics jest nieprzydatne — stwórz własne
- Ruch organiczny podziel na brandowy i niebrandowy (za pomocą URL stron docelowych z Search Console)
- Docelowo kategoria "other" = zero.
- Ruch direct często ukrywa wejścia z aplikacji (LinkedIn, Slack, Facebook) — wyciągnij i przypisz do właściwych kanałów

### Analiza ruchu

- Wymiary źródło/medium w GA4: sesja vs użytkownik vs pierwsza interakcja — to TRZY różne wymiary.
- Ruch bezpośredni (direct) wymaga weryfikacji — za pomocą GTM i zmiennych JavaScript
- Bramki płatności na thank you page = fałszują dane o konwersjach — wyklucz odesłania
- **Wyszukiwanie wewnętrzne**: filtruj po evencie `view_search_results` i krzyżuj z wymiarem "search term". Parametr search term wysyłany jest TYLKO z `view_search_results`, przy innych eventach jest pusty.
- **Słowa kluczowe organiczne zablokowane w GA4** — łącz dane konwersji GA4 z frazami Search Console w Looker Studio lub BigQuery.
- **Połączenia telefoniczne z reklam NIE są rejestrowane w GA4** — brak wizyty na stronie. Używaj call trackerów osobno.

### Wykluczanie bramek płatności

- W GA4: Administracja > Strumienie danych > Więcej ustawień tagowania > Lista niechcianych odesłań

---

## 11. GOOGLE TAG MANAGER (GTM)

### Instalacja

1. Stwórz konto na tagmanager.google.com
2. Skopiuj 2 fragmenty kodu: `<head>` i `<body>` — **OBYDWA są wymagane**
3. Wklej na każdą stronę serwisu
4. **Kontener GTM MUSI być opublikowany** po każdej zmianie. Zmiany w workspace NIE są live do publikacji. To NAJCZĘSTSZA przyczyna "nic nie działa."

### Struktura GTM

- **Tag** = co wysyłamy (np. Google Analytics, FB Pixel)
- **Reguła (trigger)** = kiedy wysyłamy (np. Page View, Click)
- Tag + Reguła = para — każdy tag musi mieć regułę
- **Tag GA4 (G-XXXXX) = zbieranie danych analitycznych. Tag Ads (AW-XXXX) = zbieranie danych remarketingowych.** To dwie niezależne rzeczy.
- **Trigger GA4 powinien być "All Pages"** — użycie restrykcyjnych triggerów może powodować utratę danych.

### Mierzenie interakcji

**Kliknięcia:**
- Włącz nasłuch kliknięć w zmiennych wbudowanych (Click Classes, Click ID, Click URL, Click Text)
- Trigger: Click - All Elements lub Click - Just Links
- Filtruj po CSS selector, Click URL, Click Text

**Formularze (priorytet od najlepszego):**
1. **Data layer push events** — najdokładniejsze
2. **Integracja GTM4WP** — dla CF7, WooCommerce
3. **CSS element visibility detection** — akceptowalne
4. **Śledzenie kliknięcia buttona** — ostateczność, najmniej dokładne


**Wideo (YouTube):**
- Trigger: YouTube Video
- Parametry: Start, Complete, Pause, Progress (25%, 50%, 75%)
- Zmienne: Video Title, Video URL, Video Status

**Mierzenie czytania treści:**
- Timer + Element Visibility = śledzenie czy użytkownik faktycznie czytał
- Łącz czas na stronie z przewijaniem
- Wykorzystanie mikrokonwersji "przeczytał treść" w systemach reklamowych.

### Wtyczki i integracje

- **GTM4WP** — rekomendowany dla WordPress/WooCommerce i Contact Form 7.
- **PixelYourSite** można zastąpić implementacjami GTM + tańszym CookieScript.
- **Analyzify** — rekomendowany dla Shopify GA4/GTM.
- **Tag Pilot** — rekomendowany dla PrestaShop.
- **Jeśli banner cookie jest hardcoded w stronie ORAZ inne kody w GTM = konflikt.** Albo wszystko przez GTM, albo wszystko w kodzie. Mieszanie = chaos.

### Server-Side GTM

- **Głównie dla lepszych danych analitycznych**, nie dla szybkości.
- **Koszty**:
 - GCP (Google Cloud Platform): ~100-150 EUR/mies.
 - **Stape**: 20-100 USD/mies. — rekomendowany (szybsza konfiguracja).
 - **Taggrs**: 22+ USD/mies.
- **Google Tag Gateway**: uproszczone/tańsze server-side tracking (tylko kody Google).
- **Stape to dodatek, nie zamiennik** — UTM-y + server-side tagging razem.
- **SGTM preview mode wymaga osobnej konfiguracji** — bez niego Preview rzuca błędy (oczekiwane zachowanie).
- **Endpoint `/healthy`** na subdomenie serwera musi zwracać poprawną odpowiedź. Jeśli błąd — sprawdź konfigurację DNS.
- Proxy GTM: skrypty GTM ładują się z Twojej domeny (first-party)

### Debugowanie

- **Rozszerzenia przeglądarki (ad blockery, antywirusy) mogą blokować debugowanie GTM** — testuj w czystej przeglądarce.
- **Opera** może blokować debug agresywniej niż inne przeglądarki.
- **Testuj w oknie z `gtm_debug` w URL** — nie w domyślnym oknie.
- **Tag Assistant nie jest 100% dokładny** — jeśli tag odpala poprawnie w GTM debug, implementacja jest prawidłowa nawet jeśli Tag Assistant pokazuje problemy.
- **GTM czasem raportuje fałszywe informacje o błędach** — po weryfikacji można zignorować.
- **Poczekaj 48-72 godziny** zanim stwierdzisz, że coś nie działa.

### Consent Mode w GTM

- Kody Google muszą się uruchamiać PRZED zgodą w trybie zanonimizowanym (G100)
- Po zgodzie przeskakują na tryb normalny (G111)
- Kody nie-Google (np. Facebook) wymagają dodatkowej konfiguracji — blokuj triggerem consent
- **Wymagania consent per typ tagu**:
 - Google (GA4, Ads): nie potrzebują dodatkowych ustawień consent — mają wbudowane.
 - Hotjar: wymaga `analytics_storage`.
 - Facebook Pixel: wymaga `ad_storage` + `analytics_storage`.
 - Messenger widget: nie wymaga consent (element funkcjonalny).

---

## 12. FEED PRODUKTOWY I MERCHANT CENTER

### Optymalizacja tytułów

- **Optymalizacja feedu = głównie optymalizacja tytułów** — dopasowanie do fraz wyszukiwanych przez użytkowników.
- **Główna fraza jak najbliżej lewej strony** tytułu.
- **Rzeczowniki > przymiotniki** (np. "policja" > "policyjna", wolumen 2400 vs 0).
- **Nazwa marki w tytule**: tylko jeżeli ludzie faktycznie szukają po marce. Jeżeli marka własna i nikt jej nie wpisuje = bez sensu (ewentualnie na końcu dla brandingu).
- **Opis produktu**: miejsce na dodatkowe parametry/frazy, które nie zmieściły się w tytule.

### Kategorie problemów (od krytycznych)

1. **Kody SKU zamiast nazw** (np. "c7d53", "sitac-gm") — KRYTYCZNE
2. **Jednowyrazowe artystyczne nazwy** bez opisu (np. "Passion", "Marrakesh") — KRYTYCZNE
3. **Brak kategorii produktowej** w tytule (np. "słuchawki", "tapeta") — WYSOKIE
4. **Literówki** w tytułach — WYSOKIE
5. **Brak brandu** w tytule — ŚREDNIE
6. **Brak product_type** w feedzie — ŚREDNIE
7. **Niskie pokrycie keywords** z wyszukiwań — NISKIE (zależy od branży)

### Narzędzia do feedu

- **Feedink** — rekomendowany do tworzenia feedów pośrednich między dostawcą a sklepem, zapobieganie zmianom parametrów. Również do transformacji istniejących feedów GMC XML na inne platformy.
- **DataFeedWatch, Mergado, Channable** — zewnętrzne narzędzia optymalizacji feedu. "Samo narzędzie nie poprawi wyników, to kwestia jak się go używa. Jeśli chcesz mocno modyfikować feed, dzielić produkty, etykietować — na pewno pomoże."
- **Wtyczki WooCommerce**: XML Feeds Pro (addons.prestashop.com) — "bez problemów."

### Merchant Center

- Jedno GMC per domena (drugie będzie usuwać)
- Feed musi być aktualny — codzienne odświeżanie
- Reguły GMC: zmiana tytułów → można modyfikować, ale np. "10% taniej z kodem" w tytule — szansa na żółtą kartkę od Google.
- Testowanie zdjęć produktowych: brak natywnej funkcji A/B — wymaga manipulacji feedem.
- **GMC free listings**: strony `/shopping/product/...` = darmowe wylistowania z GMC.
- **Auto-tagging między produktami Google** powinien być zawsze włączony.
- **GMC image quality scores**: "W większości przypadków po prostu poczekaj" na odświeżenie po aktualizacji feedu.
- **Recenzje produktowe**: Zaufane.pl — zweryfikuj jako zatwierdzony partner Google do recenzji.

### CSS (Comparison Shopping Services)

- **CSS rzadko daje reklamowane 20% zniżki na kliki** — efekt jest najczęściej dużo mniejszy.
- **Nie dziel produktów między platformy CSS** — trzymaj wszystko w jednym.
- **Lepiej przenieść się do CSS, do którego masz dostęp.** Jeśli to ten sam MC — bez zmian. Jeśli nowy MC — upload feedu i nowe kampanie.

---

## 13. SŁOWA KLUCZOWE I NEGATYWY

### Dopasowanie w zależności od CPC

- **CPC > 10 zł** → sugeruj **dopasowanie ścisłe (exact match)** na start. Każde kliknięcie kosztuje dużo, nie ma miejsca na marnowanie budżetu.
- **CPC < 10 zł** → sugeruj **dopasowanie do wyrażenia (phrase match)** na start + więcej sugestii słów wykluczających.

### Zasady wykluczania negatywów

- **Jedno słowo → broad match** (dopasowanie przybliżone, match_type=4)
- **Wielowyrazowe (2+ słowa) → phrase match** (dopasowanie do wyrażenia, match_type=3)
- **WYJĄTEK — kampanie Brand**: exact match (match_type=5) dla długich fraz non-brand

### Geo targeting w kampaniach Search

- Jeśli keywords zawierają nazwę miasta (np. "pranie tapicerki kraków"), kampania Search może targetować **całą Polskę** — intencja lokalizacji jest w samym słowie kluczowym
- Radius/lokalizacja ma sens tylko dla fraz generycznych BEZ nazwy miasta

### Research słów kluczowych

- Użyj Keyword Planner + sprawdź propozycje Google (autosuggest)
- Podziel frazy na grupy tematyczne = grupy reklam
- Sprawdź wolumen i CPC dla każdej frazy
- Weryfikuj polskie vs angielskie warianty

### Kontekst do analizy negatywów

- Lokalizacja biznesu (pobliskie dzielnice OK, odległe NIE)
- Nazwa marki i nazwy inwestycji/produktów (nie wykluczaj fraz brandowych)
- Zakres produktów (np. tylko nowe mieszkania na sprzedaż, nie wynajem)

---

## 14. REKLAMY (RSA) I ZASOBY

### RSA — Tworzenie

- **Nagłówek 1**: ZAWSZE Keyword Insertion → `{KeyWord:Domyślny tekst}`. Przypnij na pozycji 1.
- **Nagłówki 2-15**: NIE przypinaj — zostaw bez pinów, niech Google testuje kombinacje.
- Uzupełnij WSZYSTKIE pola — każde puste pole = stracona szansa
- Minimum 3 reklamy RSA na grupę reklam (do testowania)

### Quality Score

- **QS w reklamach zależy głównie od prawidłowo przypiętego H1 + KIT (Keyword Insertion Tool)**.
- Inne teksty można zmieniać jeśli system oznacza je jako niskiej jakości, ale to bardziej kwestia CTR niż QS.
- **QS historyczny** można sprawdzić, ale NIE historyczny Optimization Score.
- **Wskaźnik skuteczności reklamy vs wynik jakości** — to RÓŻNE metryki. [Kurs, Webinar 72]

### Strategie nagłówków

- Pytanie do użytkownika ("Szukasz kampanii Google Ads?")
- Nakaz do działania ("Zrób z nami kampanię w Google")
- Obwieszczenie/stwierdzenie ("Tworzymy efektywne kampanie")
- Różnicuj — im więcej wariantów, tym lepiej system optymalizuje

### Ścieżki wyświetlania

- Użyj słów kluczowych grupy reklam
- Call to action w języku polskim ("Sprawdź ofertę", nie "Check our offer")
- **Wyświetlany URL ma znaczenie wizerunkowe** — traktuj jako narzędzie brandingowe.

### Rozszerzenia/zasoby

**3 obowiązkowe:**
1. **Linki do podstron (sitelinks)**: min. 4 linki do różnych podstron
2. **Objaśnienia (callouts)**: min. 4, krótkie USP (np. "Bezpłatna wycena")
3. **Informacje w witrynie (structured snippets)**: min. 1 kategoria

**Opcjonalne:**
- Połączenie telefoniczne, Lokalizacja, Cena, Formularz kontaktowy, Grafika

### Znaki towarowe w reklamach

- Używanie zastrzeżonych nazw producentów w reklamach Google Ads — sprawdź zasady Google dot. znaków towarowych.

---

## 15. BUDŻET I SKALOWANIE

### Szacowanie budżetu

- **PLA/PMax**: Volume x 1% CTR x (Średni CPC x 30%) = Koszt miesięczny
- **Search**: Volume x 10-15% CTR x Max CPC = Koszt miesięczny
- **Budżet minimalny**: 10% budżetu optymalnego
- **Współczynnik konwersji** do estymacji klientów: usługi 2-5%, e-commerce 1-2%.

### Formuła skalowania budżetu

`Target budget = Current spend / (1 - IS_lost_budget)`
- Używaj TYLKO IS lost (budget), NIGDY raw Impression Share

### Zasady

- **Nie manipuluj budżetami wg dnia tygodnia** — to problem biznesowy, nie kampanijny.
- **Kampania brandowa max 10% budżetu całkowitego**.
- **Active budget calculation**: wyłącz kampanie z `end_date` w przeszłości — API raportuje je jako ENABLED ale Google nie serwuje reklam.
- Budżety weekendowe: reguły/skrypty mogą, ale przy odpowiednich optymalizatorach konwersji — sens takiego działania jest wątpliwy.
- **Przy ograniczonym budżecie — zawężaj zasięg**, nie obcinaj CPC.

---

## 16. STRUKTURA KONTA I HIGIENA

### Kolejność wdrażania kampanii

1. Kampanie produktowe/PMAX (z feedem) + Search
2. Remarketing (GDN, Demand Gen, YouTube)
3. Kampanie świadomościowe/zasięgowe
4. PMAX bez feeda (tylko zasoby) — jeżeli display/wideo się sprawdziły

### Higiena konta — co miesiąc

1. **Check auto-apply recommendations** i wyłącz jeśli włączone
2. **Dismiss aktywne rekomendacje** (bulk via API)
3. **Sprawdź AI Max status** na kampaniach Search (API v23)
4. **Change History Audit** — kto wprowadzał zmiany (GOOGLE_INTERNAL = RED FLAG!)
5. **Bidding Strategy Audit** — czy kampanie mają optymalny optymalizator
6. **Negatywy** — przegląd search terms z ostatnich 30 dni
7. **Placementy Display** — wyklucz non-.pl domeny, MFA/spam, aplikacje

### Wiele sklepów / Wiele kont

- **2 sklepy**: 2 osobne konta Google Ads, połączone jednym MCC. GMC, GA4 etc. osobno per sklep.
- **Limit 20 kont**: Usuń dostęp do nieużywanych kont lub użyj konta MCC.
- **Zarządzanie nieaktywnymi kontami klientów** w MCC — temat poruszany na Webinarze 53v2.
- **Konta utworzone przez MCC MOGĄ otrzymywać kody promocyjne.**

### Etykieta "ograniczona" na reklamie

- W większości przypadków etykieta na nic nie wpływa, chyba że jest to ograniczenie związane z regulaminem dla specyficznych produktów.
- Google traktuje niektóre branże jako "specjalne" (zdrowie, finanse) — reklamy mogą się rzadziej wyświetlać.

### Weryfikacja reklamodawcy

- Wpisz dane podmiotu z faktury.
- Jeśli klient nie udostępni dokumentu: "Weryfikuj na własne nazwisko i rób refaktury."
- Nazwy powiązane z domeną lub częściowe z KRS przechodzą. Warto testować.
- Formularz Dun & Bradstreet vs zwykły — może być losowe.

### Optimization Score

- **Optimization Score nie ma nic wspólnego z jakością konta**. Można go łatwo wywindować do 100% przez odrzucanie rekomendacji. "Dlatego nie powinniśmy zwracać na niego uwagi."

---

## 17. CONSENT MODE I PRYWATNOŚĆ

### Consent Mode v2

- **4 parametry**: Analytics Storage, Ad Storage + Ad User Data, Ad Personalization
- **Kody Google Analytics muszą uruchamiać się PRZED zgodą** w trybie zanonimizowanym (G100), po zgodzie → G111
- **Cookie-less pings potrzebują 1000+ dziennych konwersji** aby modelować dane — bezużyteczne dla MSP.
- **Jeśli nie ma popupu zgody — dane konwersji mogą spaść do ZERA.**

### Przejście G100 → G111 — KRYTYCZNE

- **Jeśli banner cookie nie aktualizuje poprawnie stanu consent z G100 na G111 po akceptacji** → GA4 nadal traci dane nawet gdy GTM pokazuje zgodę jako udzieloną. Częsty bug nieprawidłowo skonfigurowanych banerów.
- **Cookie banner MUSI blokować pierwszą interakcję** ze stroną. Banery z opóźnionym ładowaniem lub nieblokujące interakcji powodują utratę danych.
- **Kliknięcie X na popupie może zostawić consent na G100** (denied) = utrata danych. Popup NIE powinien mieć przycisku X domyślnie odmawiającego.

### Banner cookie — design

- **Usunięcie przycisku "Odrzuć"** to rekomendowana optymalizacja zwiększająca consent rate (zostaw tylko "Akceptuj" i "Konfiguruj").
- **Rozmiar i wygląd bannera wpływają na consent rate**. Zbyt duży banner = problemy.
- Dużo polskich firm (x-kom, Euro RTV AGD) operuje bez przycisku odrzucenia. Brak jednoznacznej interpretacji prawnej.
- **Zawsze sprawdzaj % akceptacji zgód cookie** — krytyczna metryka diagnostyczna. Większość CMP ma to w dashboardzie.
- **97% akceptacja = ~97% transakcji powinno pojawić się w GA4** (jeśli nic innego nie czyści cookies).

### Rekomendowane CMP

- **CookieBot** — prosta konfiguracja, niedawno połączony z Usercentrics.
- **CookieScript** — najtańsza opcja.
- **CookieYes** — alternatywa.
- **CMP MUSI być implementowany przez GTM.** Banner hardcoded w kodzie strony + reszta w GTM = zawsze bugi. Przenieś wszystko do GTM.

### Weryfikacja

- Wtyczka **Analytics Debugger** (żółta kaczka z irokezem) — G100 = zanonimizowane, G111 = pełne dane
- **Custom loader (Stape/Zaraz) może ukrywać dane** przed rozszerzeniami przeglądarki.

---

## 18. NARZĘDZIA I AUTOMATYZACJA

### Skrypty i narzędzia Google Ads

- **PMaxScript.com, skrypt Krzysztofa Byciny**: weryfikacja kanałów PMAXa.
- **Mike Rhodes PMax Product script** — lepszy niż Looker do analizy produktów w Shopping/PMax. Płatna wersja rekomendowana dla dużych kont.
- **LivePrice / Dealavo / BerryBoo**: monitorowanie konkurencji cenowej w Shopping.
- **Google Ads Editor**: zarządzanie wykluczonymi aplikacjami, bulk edycja
- **Optimization Score** w Google Ads = bezwartościowy (0% czy 100% — bez wpływu).

### Narzędzia analityczne / Chrome

- **Analytics Debugger**: wtyczka Chrome do weryfikacji consent mode.
- **Tag Assistant**: nagrywanie sesji testowych (nie zawsze 100% dokładny).
- **DaVinci Tools**: wtyczka do heatmap w Google Ads — chwilowo niedostępna.
- **Edit This Cookie**: rozszerzenie Chrome do zarządzania cookies.

### Narzędzia do raportowania / Looker Studio

- **Supermetrics** — najlepszy connector, ale drogi.
- **NinjaReports** — rekomendowana tańsza alternatywa (wspomniane 4x).
- **Dataslayer** (dataslayer.ai) — alternatywa.
- **Windsor AI** — kolejna opcja.

### Automatyzacja

- Reguły automatyczne mogą nie pomóc przy schedulowaniu kreacji — raczej customowy skrypt.
- Kopia kampanii z opóźnioną datą startu = alternatywa dla skryptów schedulujących kreacje.
- **Cloudflare** — implementacja głównie w celu eliminacji spam traffic i zniekształcania danych konwersji.

### Narzędzia do feedu

- **Feedink** — feedy pośrednie, transformacja XML.
- **DataFeedWatch / Mergado / Channable** — zaawansowana optymalizacja feedu.
- **PrestaShop**: XML Feeds Pro plugin; Tag Pilot do GTM.

### Narzędzia do server-side

- **Stape.io** — rekomendowany (prostsza konfiguracja niż GCP).
- **Taggrs** — alternatywa do server-side.
- **Cloudflare Zaraz** — alternatywa dla Gateway.

### Kursy i edukacja

- **PapaSEO** — rekomendowany kurs SEO.
- **Looker Studio Masterclass** (lookerstudiomasterclass.com) — płatny kurs.
- **tastewp.com** — rekomendowane do nauki/testów GTM i GA4 przed produkcją.

---

## 19. BRANŻE I PRZYPADKI SPECJALNE

### E-commerce

- PMAX z feedem BEZ zasobów = rekomendacja nr 1
- Segmentacja produktów: bestsellery / standardowe / zombie
- ROAS uwzględnij marżę: marża 20% → ROAS 500% = zero zysku
- Konwersja e-commerce PL: 1-2%

### Usługi / Lead gen

- Klasyczny Search + GDN remarketing
- PMAX odradzany — może działać pod przykrywką brandu.
- NIE przypisuj wartości konwersjom usługowym
- Konwersja usługi PL: 2-5%
- Przy ~50 kliknięciach: "nawet z super ofertą, statystycznie może nie być konwersji."

### Fizjoterapia / Zdrowie

- PMAX gorąco odradzany — branża traktowana jako "specjalna" przez Google
- Search powinien działać, remarketing może być wycinany
- W biznesach lokalnych z małymi budżetami PMAX prawie nigdy nie działa prawidłowo.

### Deweloperzy

- Wiele mikroakcji (formularz, telefon, email) → Maximize Conversions (cel końcowy)
- Osobne kampanie per inwestycja/miasto

### B2B

- GDN sprawdza się w ~1 na 10 przypadków
- PMAX max 100 keyword exclusions = problem z tysiącami negatywów

### Hotele

- **Hotel Ads** jako osobny typ kampanii w Google Ads.

### Aplikacje mobilne

- **App Campaigns** — osobny typ kampanii.

### NGO / Non-Profit

- **Google Ads Grant** — program darmowych reklam dla organizacji non-profit. Optymalizacja wpłat 1.5%/1%.

### Sezonowość

- **Produkty sezonowe = osobne kampanie PMAX** — nie ufaj, że algorytm sam zacznie je wyświetlać.
- **Black Friday**: NIE ruszaj kampanii PMAX. Użyj osobnych kampanii GDN + Demand Gen + YouTube. Przygotuj 2-3 dni wcześniej.
- **Dane z Black Friday = anomalia** — nie włączaj ROAS na podstawie danych z BF.
- **Budżet PMax w branży sezonowej** — wymaga osobnego zarządzania.

---

## 20. BENCHMARKI I LICZBY

| Metryka | Wartość | Źródło |
|---------|---------|--------|
| CTR PMAX z feedem | 1-1.5% (standard) | Webinar 117 |
| CTR Demand Gen (Gmail/Discover) | 0.5-1% | Webinar 120 |
| CTR Search | 10-15% | CLAUDE.md |
| CTR PLA | 1% | CLAUDE.md |
| CPV TrueView YouTube | 6-12 gr | Webinar 123 |
| CPC GDN | 0.60-1.50 PLN | Kurs M4L1 |
| Konwersja e-commerce PL | 1-2% | Webinar 104, 114 |
| Konwersja usługi PL | 2-5% | Webinar 104 |
| Consent rate (przykład) | ~87% zgód | Webinar 76 |
| GA4 vs panel sklepu | +/- 10-20% = norma | Webinar 76 |
| Min. konwersje PMAX | 60-90/mies. | Webinar 76, 113 |
| Min. konwersje Maximize Conversions | 15+ | Webinar 105, 115 |
| Min. konwersje tCPA | 30+ | Webinar 115, 116 |
| Min. konwersje tROAS | 50+ | Webinar 115, 124 |
| Bezpieczne skalowanie budżetu | +20% / 50 konw. | Webinar 111 |
| Produkty generujące sprzedaż | 1-4% katalogu = 80-90% sprzedaży | Webinar 111 |
| Server-side tracking koszty | 20-150 USD/mies. | Webinar 105, Slack |
| Min. kliknięć na produkt | 50-100 | Webinar 104 |
| Min. kliknięć na ocenę kampanii | 200-500 | Webinar 109 |
| Min. lista remarketingowa Search | 1000 użytkowników | Kurs M2L10 |
| Min. lista remarketingowa Display | 100 użytkowników | Kurs M4L9 |
| Smart Shopping min. konwersji (hist.) | 50/30d | — |
| BigQuery koszty dla MSP | kilkanaście-kilkadziesiąt PLN/mies. | Slack, 2024-05 |

---

## 21. BŁĘDNE PRAKTYKI (CZEGO NIE ROBIĆ)

1. **Maximize Clicks = palenie budżetu** — nigdy nie używaj.
2. **PMAX z feedem + zasoby** = przesuwanie budżetu na niechciane kanały.
3. **Włączanie PMAX/AI Max w panice** = pogarsza sytuację.
4. **Black Friday dane jako baza do ROAS** = anomalia, nie używaj.
5. **Podział keywords po match type w osobne kampanie** = przestarzałe.
6. **Cross-device konwersje + regularne** = podwójne liczenie.
7. **Różnice między platformami** to NIE błąd implementacji — to różne modele atrybucji.
8. **Pop-up cookie który NIE blokuje strony** = nie działa, nie zbiera zgód.
9. **Form spam = problem bezpieczeństwa strony** (reCAPTCHA/Cloudflare), nie ustawień Google Ads.
10. **Rozpoczynanie od PMAX dla usług** = prawie zawsze złe.
11. **Włączanie sieci reklamowej w kampaniach Search** — nigdy.
12. **Max liczby kliknięć lub udziału w wyświetleniach** do zbierania danych — nie.
13. **Zostawianie kampanii bez celu konwersji** — nigdy. [Kurs]
14. **Mieszanie list remarketingowych w jednej grupie reklam** — nigdy.
15. **Sugerowanie harmonogramu reklam (ad scheduling)** — nigdy.
16. **Wspominanie o ulepszonym CPC (eCPC)** — usunięte w 2026.
17. **Wewnętrzne UTM-y między blogiem a sklepem** — poważnie zniekształcają dane GA4. Zamień na eventy.
18. **Import standardowego kontenera GTM z kursów na niestandardowe platformy** (np. IdoSell) — spowoduje duplikację/błędy.
19. **Dodawanie tagu GA4 z triggerem Page View na Shoper** gdy platforma już wysyła page_view — duplikacja danych.

---

## 22. ZMIANY W GOOGLE ADS (2024-2026)

### 2024-2025

- **eCPC usunięte** — Google usunęło tę opcję. Jest tylko ręczne CPC.
- **Modyfikator dopasowania przybliżonego (BMM)** — wycofany, zastąpiony rozszerzonym phrase match
- **GA4 zastąpiło Universal Analytics** (GA3) — UA wyłączony
- **Consent Mode v2** — wymuszony w UE
- **Performance Max** przejmuje kampanie Smart Shopping i Local
- **iOS 17 Link Tracking Protection** — wpływ na śledzenie konwersji.
- **Google wycofał się z usuwania third-party cookies** — ale Consent Mode V2 i tak obowiązuje.

### 2025-2026

- **AI Max** — Google może cicho włączać na kampaniach Search. Sprawdzaj co miesiąc.
- **AI Overviews** — reklamy będą się wyświetlać w wynikach generowanych przez AI.
- **UCP (Unified Commerce Protocol)** — nowy protokół zakupowy.
- **Gemini w Google Ads** — przyszłe integracje z AI.
- **Interfejs Google Ads** — często się zmienia, nowy interfejs konwersji pojawia się losowo.
- **Google Tag Gateway** — uproszczone server-side tracking.
- **Limity Merchant Center** — 150 mln produktów w Google Shopping, pojedynczy feed max ~18 mln.
- **GTM interfejs** zmienia się periodycznie — opcje mogą tymczasowo się przenosić lub znikać.
- **CookieBot + Usercentrics** — połączyły się, implementacja CM2 pozostaje podobna.
- **CookieBot server-side** — nowe rozwiązanie jako alternatywa.

---

## 23. RELACJE Z KLIENTAMI I BIZNES

### Stawki rynkowe

- Temat omawiany szczegółowo na Webinarze 12 i 98 — stawki za usługi reklamowe i konsultingowe
- Kurs Google Ads jest wystarczający do samodzielnego prowadzenia kampanii dla własnego e-commerce.

### Edukacja klienta

- **Rozbieżności danych**: przeprowadź klienta przez to jak działają systemy reklamowe i że różnice wynikają z atrybucji, na końcu zasugeruj z jakich danych korzystać.
- **Realne wartości**: porównuj z CRM lub odpowiednio skonfigurowanym GA4.
- **Kolumna "Nowi klienci"** w Google Ads — pokaże ilu klientów system w ten sposób zakwalifikował.
- **Wpływ strony biznesowej (oferta) na wyniki kampanii** — jakość oferty klienta bezpośrednio wpływa na wyniki.
- **Raporty powinny być dostosowane per klient** — "szablon to szablon danych w Looker Studio, ale raport to zbiór wniosków indywidualnych per przypadek."

### Metodologia diagnostyczna Karola

1. Zawsze prosi o URL/link do samodzielnej weryfikacji
2. Prosi o screenshoty konkretnych widoków diagnostycznych (nie ogólnych)
3. Pyta o szerszy kontekst (typ kampanii, konwersje, model biznesowy)
4. Prosi o nagrania wideo (Loom) przy złożonych problemach
5. Przekierowuje pytania do odpowiednich kanałów Slack
6. SLA odpowiedzi: 48 godzin

### Usunięcie wizytówki Google

- Usunięcie wizytówki/profilu firmy NIE wpływa na reklamy Google Ads, jeśli nie promujemy nigdzie wizytówki.
- **Wizytówki Google Moja Firma** — problemy z duplikatami, GBP na rynkach zagranicznych.
- Nie da się dodać produktów GMC bezpośrednio do Google My Business.

---

## 24. LOOKER STUDIO I RAPORTOWANIE

### Connectory (źródła danych)

- **Supermetrics** — najlepszy, sprawdzony, ale drogi.
- **NinjaReports** — rekomendowana tańsza alternatywa (4x wspomniana).
- **Dataslayer** (dataslayer.ai), **Windsor AI** — inne opcje.
- **Do Meta Ads w Looker**: Supermetrics / NinjaReports. Alternatywa: importuj koszty Meta do GA4, potem do Lookera.

### Raporty

- **Raporty custom per klient** — nie ma uniwersalnego szablonu. Alternatywnie: Looker Solutions Gallery.
- **PMax ma asset groups, nie ad groups** — używaj odpowiedniego wymiaru w raportach PMax.
- **Product Title** = poprawna nazwa pola dla nazw produktów z Google Ads jako źródła.
- **Niezależne filtry per wykres** — użyj "apply controls to specific charts."
- **Automatyczne emaile z Lookera** — opcja dodawania tekstu i tytułu została usunięta.

### Data Blending

- **Blending DODAJE KOLUMNY, nie wiersze** — by design. Jeśli potrzebujesz wielu kont jako wierszy w jednej tabeli, najpierw zagreguj dane (np. BigQuery).
- **Blend data NIE jest rozwiązaniem na agregację wielu kont** — potrzebujesz warstwy agregacji (BQ).
- **Blending uzupełnia dane po wspólnej kolumnie**, nie sumuje. Użyj custom fields lub BQ dla sum.
- **Przy blendingu, transaction_id nie może być join key** — użyj innego parametru jak data.
- **Cross-account ROAS**: Sumuj koszty i przychody w nowe metryki, potem oblicz "total ROAS". Nie uśredniaj ROAS per konto.

### Problemy z danymi

- **Conversion data discrepancy Looker vs Ads panel**: Looker pobiera konwersje z kampanii z przypisanymi conversion actions, NIE z widoku "Goals > Conversions > Summary." Rozwiązanie: użyj parametru "all conversions" lub zmień konwersję na primary action.
- **Conversion rate sumuje się zamiast uśredniać** przy zmianie z widoku dziennego na miesięczny: Stwórz calculated fields, które prawidłowo dzielą parametry.
- **Język wymiarów w Looker** zależy od ustawień języka interfejsu GA4. Jeśli w złym języku — usuń i ponownie dodaj źródło danych.
- **"New/Existing" vs "New/Returning"** to różne metryki między GA4 a Looker.

### BigQuery Integration

- **BQ = rekomendowana ścieżka** gdy limity blendingu zostają osiągnięte. Eksportuj dane do BQ, pivot tables tam, importuj do Lookera.
- **GA4 → BQ export darmowy** dla wszystkich kont. Z BQ importujesz do Lookera dla wizualizacji.
- **Alternatywy dla złożonej analityki**: Tableau, Power BI, Triple Whale / Sublime.

### Raporty niestandardowe w GA4

- Eksploracje > Dowolna forma (Freeform) — zestawiaj wymiary i metryki
- Eksploracje ścieżek — analiza lejka konwersji
- Eksploracje sekwencji ścieżki — jak użytkownicy poruszają się po stronie
- Pokrywanie się segmentów — relacje między grupami użytkowników

---

## 25. PLATFORMY E-COMMERCE

### Shoper

- **Bazowa integracja Shoper wysyła dane bezpośrednio do GA4** — nie potrzebujesz modułu e-commerce w GTM. Z checkboxem "wyślij do GTM" możesz użyć modułu e-commerce z kursu.
- **Shoper + GTM: NIE dodawaj głównego tagu GA4 z triggerem Page View** — platforma już wysyła page_view. Dodanie go ponownie w GTM = duplikacja danych. Niestandardowa konfiguracja!
- **Shoper ma więcej elastyczności GTM/data layer** niż niektóre konkurencyjne platformy.
- **Natywna integracja Consent Mode Shoper** może pokazywać G100 na ekranie startowym — zweryfikuj per projekt.

### WooCommerce (WordPress)

- **GTM4WP** — rekomendowane rozwiązanie (lepsze niż Site Kit).
- Włącz integracje GTM4WP dla WooCommerce i Contact Form 7.
- **Rekomendowany stack WooCommerce**: CookieBot → GTM4WP → Feed → opcjonalnie Stape.io.
- **Jeśli plugin (GTM4WP) nie odpala eventów — problem prawdopodobnie w motywie WordPress**, nie pluginie. Rozwiązania: napraw motyw, zmień plugin, implementuj eventy ręcznie.

### Shopify

- **Analyzify** — rekomendowana aplikacja do GA4/GTM na Shopify.
- **Implementacja GTM na Shopify ma ciągłe problemy** — pisz do supportu lub forum Shopify. Dużo zamieszania wokół tego tematu.
- Kody na Shopify mogą znikać z koszyka — sprawdzaj!

### IdoSell

- **IdoSell to niestandardowa platforma** — NIE importuj standardowego kontenera GTM z kursów!
- **Na IdoSell nie dodawaj tagu GA4** (duplikacja). Użyj podejścia hybrydowego: e-commerce przez wbudowane ustawienia IdoSell, dodatkowe eventy i kody reklamowe przez GTM.
- **IdoSell często ma komplikacje z consent.** Sprawdź zakładkę consent w GTM.

### PrestaShop

- **Tag Pilot** — rekomendowany plugin do GTM na PrestaShop.
- **XML Feeds Pro** (addons.prestashop.com) — do feedu.
- **PShow Conversion + Seigi** — raportowane jako problematyczne.

### Ogólne zasady platform

- **Wiele pluginów e-commerce może kolidować** — jeśli po wyłączeniu jednego nadal widzisz dane purchase, inny plugin robi to samo. Znajdź i wyłącz duplikat.
- **Hardcoded remnant tracking code**: Po wyłączeniu pluginów, stary kod trackingowy może zostać w szablonie strony. Zrób backup i ręcznie usuń.

---

## 26. CROSS-DOMAIN I MULTI-DOMAIN

### Subdomeny

- **Nie trzeba dodawać subdomen do cross-domain tracking** — subdomeny pod tą samą domeną główną są automatycznie śledzone. Użyj wymiaru "hostname" w raportach do weryfikacji.
- **Ten sam GA4 na domenie i subdomenie** — ruch między nimi nie pojawi się jako referral. Analizuj wolumen przez hostname.
- **1 GTM + 1 GA4 dla subdomen jest OK** — filtruj po hostname w raportach.

### Multi-domain

- **Opcje struktury multi-domain:**
 - 1 GTM + 1 GA4, filtruj w raportach
 - 1 GTM + 5 GA4 + 1 agregujący GA4
 - 5 GTM + 5 GA4
 - Wybór zależy od tego jak użytkownicy poruszają się po strukturze i jak bardzo chcesz łączyć/separować dane.
- **Dla 4 osobnych domen, osobne kontenery GTM mogą być łatwiejsze** w zarządzaniu.
- **Wiele domen na jednym koncie Google Ads** — możliwe.
- **Wielojęzykowe sklepy** z wieloma domenami — zarządzanie w GA i Google Ads.

### Blog a sklep

- **Blog jako część domeny/strony nie pojawi się jako źródło ruchu.** Analizuj wkład bloga przez landing pages i segmenty (użytkownicy którzy odwiedzili blog i potem kupili).
- **Wewnętrzne UTM-y między blogiem a sklepem MUSZĄ być usunięte** — poważnie zniekształcają dane GA4. Zamień na eventy.

---

## 27. CALL TRACKING, IFRAME I ZAAWANSOWANE ŚLEDZENIE

### Call Tracking

- **Połączenia telefoniczne z reklam nie są rejestrowane w GA4** — brak wizyty na stronie.
- **Call trackery** mogą wstrzykiwać dane do Ads/GA4 dla konwersji telefonicznych.
- Śledzenie konwersji telefonicznych — temat na Webinarach 16, 40, 67.

### Iframe Tracking

- **Śledzenie zdarzeń w iframe** (Tidycal, widgety rezerwacji) — wymaga specjalnej konfiguracji.

### Śledzenie kopiowania tekstu

- **Kopiowanie adresów email i telefonów** — krok po kroku konfiguracja w GTM. Trigger nie na kliknięcie, lecz na event niestandardowy mierzący kopiowanie. [Kurs, Slack 2024-07]

### Wirtualne odsłony (Virtual Pageviews)

- Konfiguracja wirtualnych odsłon w GTM do śledzenia kliknięć zakładek, modali, interakcji bez zmiany URL.
- **Wtyczka GTM Sonar** do blokowania przeładowania strony podczas trackingu.

### Measurement Protocol

- **Measurement Protocol jest częstą ukrytą przyczyną** zduplikowanych lub anomalnych danych purchase. Zawsze sprawdź czy jest skonfigurowany w projekcie.

---

## 28. ZAWIESZENIE KONTA, WYKLIKIWANIE, WERYFIKACJA

### Zawieszenie konta Google Ads

- **Procedura odwoławcza** — temat na Webinarach 50, 55.
- **Współpraca z supportem Google** i ocena ich rekomendacji.

### GMC Suspension ("Misleading representation")

- **Gdy apelacje wyczerpane**: "Jedyną pozostałą metodą jest próba utworzenia nowego konta."
- **Google Partner** może teoretycznie napisać do wyższego poziomu supportu, ale "to też nie zawsze metoda."
- **Wiele kont dla jednego biznesu**: "W zasadzie można mieć wiele kont. Jeśli nie podejmiemy działania, reklamy i tak się nie wyświetlą."

### Wyklikiwanie reklam

- **Click fraud** przez konkurencję — narzędzia i metody obrony.

### Weryfikacja reklamodawcy

- Dane z faktury, KRS, opcja refaktury.
- Zmiana profilu płatności i właściciela konta.
- Certyfikacja Google Ads i status Partnera Google.

---

## 29. DIAGNOSTYKA I TROUBLESHOOTING

### Spadek konwersji — checklist

1. "Czy spadek widoczny tylko w kampaniach czy też w biznesie?"
2. Sprawdź czy zmieniono stronę (np. dodano ceny, zmieniono ofertę)
3. Sprawdź popup zgody cookie — istnienie i konfigurację
4. Sprawdź % odrzucenia cookie consent
5. Sprawdź czy kody nie zniknęły ze stron koszyka/checkout (częste na Shopify)
6. Sprawdź Measurement Protocol

### Skok ruchu direct

- Sprawdź: banner cookie, brakujące kody na checkout, bramki płatności, wewnętrzne UTM-y, brakujące ręczne UTM-y na kampaniach.
- **50% direct/none** — pierwsze pytanie: "Na jakiej platformie sklep? Jak wygląda podział ruchu?"

### Niewyjaśniony skok ruchu

- Sprawdź: przeglądarkę, lokalizację, rozmiar okna, język, parametry urządzenia — szukaj cech wyróżniających. Może to być spam internetowy.
- **WordPress bot traffic**: Jeśli WordPress i serwer nie są zabezpieczone, ruch botów pojawi się w danych.

### GTM nie działa

1. Sprawdź czy kontener jest opublikowany
2. Sprawdź poprawny Measurement ID (G-XXXXX)
3. Testuj w czystej przeglądarce bez rozszerzeń
4. Testuj w oknie z `gtm_debug` w URL
5. Poczekaj 48-72h
6. Sprawdź czy banner cookie nie blokuje tagów

### Konwersje = 0 mimo kliknięć

- "W przypadku 10 konwersji w Google Ads i 0 rzeczywistych zgłoszeń — wymagana weryfikacja implementacji kodu konwersji."
- Przy ~50 kliknięciach: "nawet z super ofertą, statystycznie może nie być konwersji."

---

## 30. ZASADY "ZAWSZE" I "NIGDY"

### ZAWSZE:

1. Tryb eksperta od początku
2. Połącz Ads z Analytics przed pierwszą kampanią
3. Włącz remarketing od dnia zero
4. Piksel Google Ads > import z Analytics (dla konwersji)
5. Wyklucz aplikacje mobilne w GDN (natychmiast po utworzeniu)
6. Wyłącz sieć reklamową w kampaniach Search
7. Wyłącz rozszerzenie zasięgu kierowania / automatyczne kierowanie w GDN/Gmail
8. Każda lista remarketingowa = osobna kampania
9. Keyword Insertion w H1 przypięty na pozycji 1
10. Krzyżowe wykluczenia między kampaniami Brand/TXT/DSA
11. Lokalizacja: opcja nr 2 ("Użytkownicy znajdujący się we wskazanych lokalizacjach")
12. Języki: polski + angielski (minimum)
13. Na start PLA, nie PMax
14. Ręczne CPC na start (+20% powyżej planera)
15. Publikuj kontener GTM po każdej zmianie
16. Używaj source/medium zamiast default channel grouping w GA4
17. Sprawdzaj % akceptacji cookie consent
18. Dodawaj ręczne UTM-y do kampanii Google Ads
19. Implementuj CMP przez GTM (nie hardcode)

### NIGDY:

1. Nigdy nie używaj trybu inteligentnego na start
2. Nigdy nie sugeruj harmonogramu reklam
3. Nigdy nie sugeruj obniżania optymalizatora
4. Nigdy nie wspominaj o ulepszonym CPC (eCPC) — usunięte
5. Nigdy nie włączaj sieci reklamowej w Search
6. Nigdy nie zostawiaj kampanii bez celu konwersji
7. Nigdy nie mieszaj list remarketingowych w jednej grupie reklam
8. Nigdy nie używaj maksymalizacji kliknięć ani CPM w kampaniach konwersyjnych
9. Nigdy nie proponuj podziału asset groups w PMAX e-commerce
10. Nigdy nie przypisuj wartości konwersjom usługowym (lead gen)
11. Nigdy nie używaj wewnętrznych UTM-ów między blogiem a sklepem
12. Nigdy nie importuj standardowego kontenera GTM z kursów na niestandardowe platformy (IdoSell, Shopify)
13. Nigdy nie dodawaj tagu GA4 z Page View triggerem na Shoper (platforma już wysyła)

### PROGI DECYZYJNE:

- 10-15 konwersji/30d → przeskocz na Maximize Conversions/Value
- 30-50 konwersji/30d → przeskocz na tCPA/tROAS
- 50 konwersji/30d → możliwość PMAX (Smart Shopping i SDC już nie istnieją — wchłonięte przez PMax)
- 1000 użytkowników → RLSA gotowe
- 100 użytkowników → remarketing Display gotowy

---

