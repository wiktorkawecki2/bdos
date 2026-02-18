Zdiagnozuj konto Google Ads.

Przed analizą przeczytaj `gads/data/knowledge-diagnostics.md` — zawiera instrukcje analizy (enumy, gdzie szukać lokalizacji per typ kampanii, zasady filtrowania).

Zapytaj mnie o nazwę konta (alias z ~/.gads/accounts.yaml) i okres (domyślnie 14 dni).

Kroki:
1. Wczytaj profil konta z ~/.gads/accounts.yaml (klucz = alias)
2. Wczytaj reguły diagnostyczne z tego profilu
3. Pogrupuj reguły po entity (campaigns, keywords, search_terms...)
4. Per entity — wykonaj jedno zapytanie do Google Ads API przez QueryEngine
5. Sprawdź każdą regułę na danych
6. Dla reguł z compare: previous_period — porównaj z poprzednim okresem (snapshoty w Store)
7. Pokaż wyniki posortowane: high → medium → low
8. Pokaż podsumowanie: ile problemów, szacowany wpływ w PLN/USD

Jeśli powiem "wszystkie konta" lub "all" — uruchom diagnostykę na każdym koncie z ~/.gads/accounts.yaml.
