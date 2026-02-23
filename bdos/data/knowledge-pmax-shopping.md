# Kompendium PLA & Performance Max

Baza wiedzy do tworzenia i optymalizacji kampanii produktowych (PLA / Standard Shopping) oraz Performance Max w Google Ads.

## 1. Kolejność startowa

- Zawsze zaczynaj od PLA (Standard Shopping), nigdy od PMax
- PMax wymaga danych konwersji — bez nich algorytm nie wie jak optymalizować
- Ścieżka: PLA (ręczne CPC) → po 15-30 konwersjach → PMax równolegle → jeśli PMax skanibalizuje PLA z pozytywnymi efektami → wyłączenie PLA
- PLA i PMax to osobne typy kampanii — nie "przekształcamy" PLA na PMax
- Jeśli PLA nie dowozi wyników, PMax nie dowiezie jeszcze bardziej
- Nie startuj od PMax przy zerowej liczbie konwersji

## 2. PMax bez zasobów (feed-only)

- Kampanie PMax e-commerce powinny działać wyłącznie na feedzie produktowym
- Nie dodawaj zasobów graficznych (obrazów, nagłówków, opisów, wideo) do PMax sprzedażowego
- PMax z zasobami kanibalizuje kampanie Search i Display — budżet idzie na inne placementy zamiast na reklamy produktowe
- PMax bez zasobów wyświetla się w Shopping i nie koliduje z kampaniami Search
- Dodanie zasobów zamienia PMax w "czarną skrzynkę" display/video/search — tracisz kontrolę
- Sygnały odbiorców nie mają znaczenia przy PMax z feedem
- Wyjątek: PMax dla usług (bez feedu) wymaga zasobów, ale lepiej rozważyć osobne kampanie Search + GDN/DG
- PMax z komponentami najczęściej ładnie wygląda, ale jeśli wejdziemy w szczegóły to kryje się w nim wiele brandu, searcha i innych rzeczy które wprowadzają w błąd

## 3. Struktura kampanii

### Segmentacja na poziomie kampanii (nie asset groups)

- Podział produktów w PMax odbywa się wyłącznie na poziomie kampanii
- Nigdy nie proponuj podziału grup zasobów (asset groups) w PMax e-commerce
- Ważniejszy jest podział kampanii niż grup w PMax
- Produkty w kampaniach PMax nie mogą się krzyżować

### Kryteria segmentacji

- Marża produktów (wysoka vs niska) — podział marżowy zawsze lepszy od podziału "dowozi / nie dowozi"
- Kategoria asortymentu
- Cena i wartość koszyka
- Custom labels (bestsellery, sezonowe, wyprzedaż)
- Efektywność historyczna (TOP konwertujące vs zombie)

### Typowa struktura e-commerce

- PMax "TOP bestsellery" — najlepiej sprzedające się produkty
- PMax "Pozostałe" — reszta asortymentu
- PMax "Zombie" — produkty bez sprzedaży (niski budżet testowy)
- Opcjonalnie: PMax per kategoria, per marża, per brand
- Bestsellery wyciągamy z danych z panelu Ads lub za pomocą skryptów i automatyzujemy etykietami
- Każda kampania uczy się osobno na podstawie konwersji — zbyt wiele kampanii z małą liczbą konwersji = żadna się nie nauczy
- PMax może działać nawet z 1 produktem

### Produkty do wykluczenia z kampanii

- Produkty bez szans na sprzedaż
- Produkty generujące małe koszyki
- Produkty historycznie o wysokich kosztach konwersji

## 4. Feed produktowy

### Tytuły produktów (najważniejszy element)

- PMax generuje słowa kluczowe z nazw produktów — tytuł decyduje o zasięgu
- Priorytet elementów feedu: tytuł > opis > inne parametry
- Nazwa produktu powinna zaczynać się od kluczowej frazy (nie kod SKU)
- Rzeczowniki > przymiotniki (np. "policja" wolumen 2400, "policyjna" wolumen 0)
- Sprawdź polskie vs angielskie warianty fraz
- Dopasuj tytuły do wyszukiwanych haseł aby zwiększyć zasięg kampanii

### Kategorie problemów w tytułach

1. **KRYTYCZNE:** Kody SKU zamiast nazw (np. "c7d53", "sitac-gm")
2. **KRYTYCZNE:** Jednowyrazowe artystyczne nazwy bez opisu (np. "Passion", "Marrakesh")
3. **WYSOKIE:** Brak kategorii produktowej w tytule
4. **WYSOKIE:** Literówki w tytułach
5. **ŚREDNIE:** Brak brandu w tytule
6. **ŚREDNIE:** Brak product_type w feedzie

### Etykiety (custom labels)

- Dodaj etykiety z poziomami marży do feedu
- Etykiety trzeba dodać przy generowaniu pliku, skorzystać z nich można na poziomie kampanii
- Narzędzia: Feedink, Sembot, DataFeedWatch, reguły w GMC, Google Sheets + Content API
- Najszybszy sposób: dodanie etykiet za pomocą narzędzia/skryptu/AI + Sheets

### Ceny i dane

- Ceny w feedzie muszą być zgodne ze stroną (brutto = brutto)
- Feed musi się aktualizować regularnie
- Przy wyprzedażach dodaj parametr sale_price
- Przy zamkniętych platformach — gotowe integracje lub rozwiązania programistyczne
- Zmiana w feedzie: edycja źródłowa, bufor typu Feedink, Content API, lub ręczny feed w Sheets

## 5. Bidding — ścieżka optymalizatorów

### E-commerce

1. Start: Ręczne CPC
2. Po 15 konwersjach/kampanię: Maksymalizacja wartości konwersji
3. Po 50 konwersjach/kampanię: Docelowy ROAS (tROAS)
4. PMax stabilnie działa przy ~60-90 konwersjach

### Usługi (lead generation)

1. Start: Ręczne CPC
2. Po 15 konwersjach/kampanię: Maksymalizacja liczby konwersji
3. Po 30-50 konwersjach/kampanię: Docelowy CPA (tCPA)

### Kampanie brandowe

- Zawsze: Docelowy udział w wyświetleniach (Target Impression Share)
- Brand nie powinien przekraczać 10% całościowej inwestycji

### Zasady

- Sugeruj TYLKO przeskok na wyższy optymalizator — nigdy nie rekomenduj obniżania
- Enhanced CPC (eCPC) nie istnieje — Google usunął tę opcję
- Zmiana ROAS: 10-20% co 60-90 konwersji zapewni brak wahań
- Ustawienie ROAS mocno poniżej osiąganego wyniku = działa jak maksymalizacja wartości konwersji — marnuje potencjał
- Maksymalizacja liczby kliknięć = najwięcej kliknięć o najniższej jakości — unikaj
- Po przerwie w kampanii obniż optymalizator na niższy poziom — kampania ma "czkawkę" przy ponownym rozruchu
- Jeśli kampania nie chce ruszyć → zmień na ręczne CPC i lekko podbij stawki
- Przy wyhamowaniu kampanii → wraz ze spadkiem konwersji redukuj optymalizatory
- Jeśli są na maksymalizacji i konwersje lecą w dół → zmniejsz budżet lub wyłącz kampanię

## 6. Budżet

### Skalowanie

- Bezpieczne tempo: 10-20% miesięcznie (m/m)
- Przy akcjach promocyjnych można skalować mocniej
- Formuła: Target budget = Current spend / (1 - IS_lost_budget) — używaj TYLKO utraty z powodu budżetu
- Zwiększenie budżetu spowoduje wzrost wartości konwersji przy jednoczesnym spadku ROAS
- Skalowanie bestsellerów: stopniowe zwiększanie budżetu 10-20% co ~50 konwersji przy ustawionym ROAS
- Budżet tylko zwiększy zasięg, nie wpłynie na CTR

### Mały budżet

- Przy małych budżetach PMax to zły plan — lepiej PLA + Search
- PMax lokalny przy małym budżecie może pochłaniać środki na wideo
- Przy mikro skali jedynie PLA
- W biznesach lokalnych przy małych budżetach PMax nie działa poprawnie

### Podział budżetów

- Na start: 80-90% na PLA/PMax, 10-20% na Search/DSA
- 5-10% budżetu na remarketing GDN/DG, reszta na search + produkty
- Kampania brandowa: max 10% całości
- Przy ekspansji na nowe miasta — lepiej zwiększyć budżet niż zmniejszać zasięg na głównym rejonie

### Estymacja budżetu

- Budżet na podstawie wszystkich haseł, CPC można różnicować per grupy
- Jeśli CPA > średni koszt → jest przestrzeń do podciągnięcia budżetu
- Szacowanie budżetu konkurencji: proporcja udziału w wyświetleniach vs nasz budżet

## 7. Konwersje i tracking

- Natywne kody konwersji Google Ads > import z GA4 (dokładniejsze, analizują konwersje po wyświetleniu)
- Idealnie mieć tylko zakup jako cel główny (podstawowy)
- Jeśli zakupów mało → dodaj koszyk jako dodatkowy cel podstawowy (przyspieszenie nauki)
- Nauczenie PMax na koszykach to nie jest sugerowane rozwiązanie długoterminowe
- Cel dodatkowy NIE jest brany pod uwagę w optymalizacji
- Nie dodawaj wartości konwersji dla firm usługowych (lead gen)
- Importowanie wszystkich konwersji może zaburzać pracę optymalizatorów
- Konwersje rozszerzone (enhanced conversions) wymagają przesyłania danych o klientach po konwersji
- Przy długim cyklu decyzyjnym (>7 dni) — za wcześnie na ocenę kampanii po 400 klikach i 7 dniach
- Sprawdzaj konwersje po kliknięciu vs po wyświetleniu — konwersje po wyświetleniu mogą zawyżać wyniki
- Segmentacja po działaniu powodującym konwersje — kluczowa do analizy co faktycznie konwertuje

### Mikrokonwersje

- Przy braku zakupów dodaj mikrokonwersje: dodanie do koszyka, interakcje na karcie produktu
- Przy długim terminie decyzyjnym: mikrokonwersje np. zapoznanie się z treścią oferty
- Zbyt proste do wykonania mikrokonwersje → zły ruch (np. Display w grach)

## 8. Wykluczenia

### Słowa kluczowe

- Regularnie analizuj wyszukiwane hasła i wykluczaj nieistotne
- Pojedyncze słowo → dopasowanie przybliżone (broad, match_type=4)
- Wielowyrazowa fraza → dopasowanie do wyrażenia (phrase, match_type=3)
- W kampaniach brandowych → pełne frazy non-brand w dopasowaniu ścisłym (exact, match_type=5)
- Dodawaj do listy współdzielonej na poziomie konta
- Analizy od daty dzień po ostatnim wykluczeniu
- Hasło do wykluczenia: jeśli ma 2x więcej klików niż potrzebne do skonwertowania przy aktualnym CVR
- Wykluczaj hasła niepowiązane z tematem lub generujące drogie konwersje
- Konsoliduj wykluczenia — szukaj elementów wspólnych
- Po wykluczeniu hasło nie powinno się już pojawiać

### Wykluczenia marek w PMax

- Wykluczenie marek = usunięcie słów brandowych z kampanii sprzedażowych
- Brand nie jest sprzedażą — PMax skupi się na elementach konwertujących
- Zastosowanie wykluczeń marek → realny wzrost zysku i pozysk nowych klientów
- Osobna kampania PLA na słowa brandowe w ramach ochrony marki
- Funkcja "wykluczanie marek" w ustawieniach PMax

### Wykluczenia placementów

- W PMax nie da się bezpośrednio wykluczyć apek mobilnych — można na poziomie konta, nie zadziała w 100%
- W GDN: zawsze wykluczaj mobileappcategory::69500 (All Apps)
- Przeglądaj placements — wykluczaj spam, MFA, zagraniczne domeny
- Jeśli PMax z zasobami → lepiej wrócić do GDN + DemandGen niż walczyć z placementami

## 9. PLA (Standard Shopping) — szczegóły

### Struktura

- Podział produktów per grupy reklam w celu lepszego dopasowania stawek
- Wydzielenie konwertujących produktów do osobnej kampanii
- Gorzej działające do osobnej z niższymi stawkami
- Przy różnych marżach: osobne kampanie per poziom marży

### Prognozowanie kosztów PLA

- CTR = 1%
- Realny CPC = 30% średniego CPC z Keyword Planner
- Kalkulacja: wyszukiwania × 1% CTR × (średni CPC z KP / 3) = szacowany koszt miesięczny

### PLA vs PMax — kiedy co

- Mało konwersji → PLA
- Mały budżet → PLA
- Potrzeba kontroli nad stawkami i słowami kluczowymi → PLA
- Dużo konwersji + duży budżet + chęć skalowania → PMax
- Remarketing dynamiczny wbudowany → PMax
- Jeśli PMax miał średnie wyniki → wróć do PLA

## 10. Analiza i optymalizacja PMax

### Co analizować regularnie

- Wyszukiwane hasła (campaign_search_term_insight) — frazy brandowe vs generyczne
- Placementy — breakdown na 8 kanałów (Shopping, Search, Display, YouTube, Gmail, Discover, Maps, Partners)
- Produkty — które przejmują ruch, które są zombie
- Segmentacja po działaniu powodującym konwersje
- Porównanie konwersji na poziomie kampanii vs przy produktach (suma przy produktach może być mniejsza)

### Red flagi

- Duży koszt na Display/Video przy zerowych konwersjach z tych sieci
- Konwersje głównie z fraz brandowych — PMax "kradnie" konwersje Search Brand
- Konwersje po wyświetleniu zawyżające wyniki
- PMax z zasobami kanibalizujący kampanie Search
- Większość kosztów idzie w Search (nie Shopping) → wydziel Search osobno
- System się "resetuje" po dokonaniu zmian — może wydać kwoty 2x większe od ustawionych

### Dostępne dźwignie optymalizacji

- Wykluczanie nierentownych produktów (listing group filters)
- Podział produktów między kampanie (TOP / Pozostałe / Zombie)
- Optymalizacja tytułów produktów w feedzie
- Wykluczanie marek (brand exclusions)
- Wykluczanie słów kluczowych (negatywy na poziomie kampanii)
- Dostosowywanie budżetu i optymalizatora konwersji
- Analiza kosztów per sieć — ewentualny powrót do PLA + osobne kampanie
- Dodawanie/usuwanie mikrokonwersji

### Tendencje PMax

- PMax ma tendencję do skupienia się na kilkunastu/kilkudziesięciu produktach — reszta asortymentu jest ignorowana
- Warto robić osobne PMax aby większa część asortymentu mogła być eksponowana
- Jeśli jest duży odsetek produktów zombie → lepiej zadziała podział kampanii

## 11. Remarketing dynamiczny

- Remarketing dynamiczny jest wbudowany w PMax — nie trzeba go konfigurować osobno
- System bierze zdjęcia z feedu produktowego
- Wyświetlane są produkty widziane przez użytkowników z ich tytułami i cenami
- PMax nie działa w formie "tylko remarketingu" — zawsze ma element prospectingu
- Jeśli chcesz osobny remarketing → GDN z zaznaczeniem korzystania z feedu produktowego
- Natywny kod remarketingowy Google Ads zbiera więcej danych niż GA4
- Przy krótkotrwałych ciasteczkach → dodaj natywne kody remarketingowe przez GTM
- Aktywuj remarketing dynamiczny w GMC
- RM działa w PMax bez konfiguracji tagu remarketingowego jeśli ma dane z GA4 (ale wyświetla produkty losowo)

## 12. Kiedy NIE używać PMax

- Zero konwersji — zacznij od PLA
- Mały budżet — PMax potrzebuje większego budżetu niż PLA
- Usługi lokalne — lepiej Search + GDN/DG osobno
- Potrzeba kontroli nad urządzeniami — PMax nie pozwala na dostosowanie stawek per device
- Potrzeba kontroli nad sieciami — Display i Video mogą pochłaniać budżet
- PMax z zasobami dla e-commerce — zawsze feed-only
- Branże gdzie display/video nie przynosi klientów
- Biznes lokalny z małym budżetem
- Jednocześnie uruchomiona kampania PMax z różnych marketplace na ten sam asortyment

### Kiedy wrócić z PMax do PLA/Search

- PMax nie generuje konwersji po fazie nauki (2-4 tygodnie)
- Większość kosztów idzie w Search → wydziel Search osobno
- Konwersje głównie brandowe → wykluczaj brand lub wróć do PLA
- Potrzeba kontroli nad stawkami per urządzenie/lokalizację
- PMax z zasobami, gdzie Search pochłania budżet → zrezygnuj z PMax, rób osobno Search + Display + Video

## 13. AI Max w kampaniach Search

- Google może cicho włączyć AI Max na kampaniach Search — sprawdzaj co miesiąc
- AI Max kontroluje: dopasowanie haseł (broad + keywordless expansion), auto-tworzenie zasobów, ekspansję URL
- Sprawdzenie: campaign.ai_max_setting.enable_ai_max (API v23)
- Wyłączenie: campaign.ai_max_setting.enable_ai_max = false
- Przy AI Max jedyną obroną jest wykluczanie haseł i miejsc docelowych
- AI Max dotyczy TYLKO kampanii Search, nie PMax

## 14. PMax lokalny

- Dedykowany dla biznesów z wizytówką Google
- Po dodaniu wizytówki — "uzyskanie wskazówek" pojawia się automatycznie
- Przy małym budżecie pochłania środki na wideo — nieefektywne
- Alternatywa: kampania Search z rozszerzeniem lokalizacji
- Max do 5% budżetów jako wsparcie innych działań
- Przy usługach bez feedu produktowego PMax nie ma sensu → Search + GDN

## 15. Auto-apply recommendations

- Zawsze wyłączaj auto-apply recommendations
- Pogorszy i spowoduje brak kontroli nad kampaniami
- Sprawdzaj co miesiąc czy Google nie włączył ponownie
- Szczególnie niebezpieczne: MAXIMIZE_CONVERSIONS_OPT_IN, RAISE_TARGET_CPA, OPTIMIZE_AD_ROTATION

## 16. Kanibalizacja kampanii

- PMax bez zasobów i Search wyświetlają się w 2 różnych nie kolidujących placementach
- PMax z zasobami może kanibalizować Search — sprawdź za pomocą skryptu do placementów
- PLA i PMax na ten sam asortyment → uważaj, bardziej niebezpieczne niż PMax i Search
- Kanibalizację weryfikuj w statystykach PMax (jeśli ma zasoby → prawdopodobnie kanibalizuje)
- PMax bez zasobów i DemandGen działają na dwóch różnych płaszczyznach placementów

## 17. Checklist przed startem

### Feed produktowy
- Tytuły zawierają kluczowe frazy (nie kody SKU)
- Opisy uzupełnione
- Ceny zgodne ze stroną
- Zdjęcia wysokiej jakości
- Product_type uzupełniony
- Custom labels z marżami
- Feed aktualizuje się regularnie
- Sale_price przy wyprzedażach

### Google Merchant Center
- Konto GMC założone i zweryfikowane
- Feed zaakceptowany bez krytycznych błędów
- Remarketing dynamiczny aktywowany

### Google Ads
- Konto połączone z GMC
- Konwersje natywne Google Ads (nie import GA4)
- Zakup jako cel główny
- Auto-apply recommendations wyłączone

### PLA (start)
- Ręczne CPC
- Podział produktów w grupach reklam
- Budżet dopasowany (IS lost budget < 20%)
- Lista wykluczających słów kluczowych
- Wykluczenie apek mobilnych w GDN

### PMax (po zebraniu konwersji)
- Min. 15-30 konwersji z PLA
- Feed-only (bez zasobów)
- Produkty nie krzyżują się między kampaniami
- Wykluczenia marek zastosowane
- Optymalizator: Max wartości konwersji → tROAS po 50 konwersjach

## 18. Comiesięczna rutyna

| Tydzień | Zadanie |
|---------|---------|
| 1 | Analiza wyszukiwanych haseł + wykluczenia (od daty ostatniego wykluczenia) |
| 1 | Analiza produktów — bucket classification (profitable/costly/zombie) |
| 2 | Przegląd placementów PMax (breakdown na 8 kanałów) |
| 2 | Weryfikacja AI Max |
| 3 | Analiza tytułów produktów vs search terms — optymalizacja feedu |
| 3 | Analiza change history — kto co zmienił na koncie |
| 4 | Przegląd optymalizatorów — czy jest miejsce na przeskok wyżej |
| 4 | Przegląd budżetów — IS lost budget, skalowanie |
