"""Pricing — analiza wpływu cen na wyniki kampanii (Price Panda Pro).

Czyta dane cenowe z arkuszy Google Sheets (Price Panda Pro),
koreluje zmiany cen z metrykami Google Ads, generuje raporty.

Arkusz Price Panda ma 3 zakładki:
- "Aktualne ceny" — stan bieżący produktów z metrykami
- "Historia dzienna" — dzienne snapshoty cen
- "Historia zmian cen" — log zmian cen (stara → nowa)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from gads.core.registry import Account, Registry
from gads.integrations.sheets import read_sheet_as_dicts


# ------------------------------------------------------------------ #
#  Helpery parsowania (dane z Sheets bywają "123,45 PLN", "-", "")
# ------------------------------------------------------------------ #

_NUMBER_RE = re.compile(r"-?\d[\d\s]*[.,]?\d*")


def _parse_float(val) -> float:
    """Parsuj wartość liczbową z Sheets (obsługuje PLN, przecinki, myślniki)."""
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if not s or s in ("-", "—", "–", "n/a", "N/A", "brak"):
        return 0.0
    m = _NUMBER_RE.search(s)
    if not m:
        return 0.0
    num_str = m.group().replace(" ", "").replace(",", ".")
    try:
        return float(num_str)
    except ValueError:
        return 0.0


def _parse_int(val) -> int:
    """Parsuj wartość całkowitą z Sheets."""
    return int(_parse_float(val))


def _pct_change(before: float, after: float) -> float:
    """Zmiana procentowa. Zwraca 0 gdy before == 0."""
    if before == 0:
        return 0.0
    return ((after - before) / before) * 100


# ------------------------------------------------------------------ #
#  Dataclasses
# ------------------------------------------------------------------ #

@dataclass
class PriceRow:
    """Jeden produkt z zakładki 'Aktualne ceny'."""
    item_id: str
    title: str
    regular_price: float
    promo_price: float
    effective_price: float
    conversions: float
    conv_value: float
    clicks: int
    impressions: int
    cost: float
    roas: float
    cr: float
    last_check: str

    @property
    def is_on_promo(self) -> bool:
        return self.promo_price > 0 and self.promo_price < self.regular_price

    @property
    def discount_pct(self) -> float:
        """Procent rabatu (0 jeśli nie ma promo)."""
        if not self.is_on_promo or self.regular_price == 0:
            return 0.0
        return ((self.regular_price - self.promo_price) / self.regular_price) * 100

    @property
    def has_performance(self) -> bool:
        return self.clicks > 0 and self.cost > 0


@dataclass
class PriceChange:
    """Zmiana ceny z zakładki 'Historia zmian cen'."""
    item_id: str
    title: str
    old_price: float
    new_price: float
    change_date: str
    change_type: str  # promo_start, promo_end, price_increase, price_decrease

    @property
    def change_pct(self) -> float:
        return _pct_change(self.old_price, self.new_price)


@dataclass
class PriceImpact:
    """Korelacja zmiana ceny → zmiana wyników (przed/po)."""
    item_id: str
    title: str
    change_date: str
    price_change_pct: float
    change_type: str

    # Metryki 7 dni PRZED zmianą ceny
    before_clicks: int = 0
    before_cost: float = 0.0
    before_conversions: float = 0.0
    before_conv_value: float = 0.0
    before_roas: float = 0.0

    # Metryki 7 dni PO zmianie ceny
    after_clicks: int = 0
    after_cost: float = 0.0
    after_conversions: float = 0.0
    after_conv_value: float = 0.0
    after_roas: float = 0.0

    @property
    def roas_change_pct(self) -> float:
        return _pct_change(self.before_roas, self.after_roas)

    @property
    def conversions_change_pct(self) -> float:
        return _pct_change(self.before_conversions, self.after_conversions)

    @property
    def cr_before(self) -> float:
        if self.before_clicks == 0:
            return 0.0
        return (self.before_conversions / self.before_clicks) * 100

    @property
    def cr_after(self) -> float:
        if self.after_clicks == 0:
            return 0.0
        return (self.after_conversions / self.after_clicks) * 100


@dataclass
class ChaoticProduct:
    """Produkt z chaotyczną historią zmian cen."""
    item_id: str
    title: str
    changes_count: int
    days_span: int  # ile dni od pierwszej do ostatniej zmiany
    changes: list[PriceChange] = field(default_factory=list)
    pattern: str = ""  # opis wzorca, np. "promo→podwyżka→promo w 10 dni"


@dataclass
class PriceValidation:
    """Wynik walidacji historii zmian cen (KROK 0 — przed analizą)."""
    date_range_start: str
    date_range_end: str
    date_range_days: int
    total_changes: int
    significant_changes: int  # po odrzuceniu mikrozmian (< min_change_pct)
    filtered_out_count: int  # ile odrzucono jako szum walutowy/cennikowy
    unique_products_changed: int
    products_with_many_changes: list[ChaoticProduct] = field(default_factory=list)
    flip_flop_products: list[ChaoticProduct] = field(default_factory=list)
    short_promos: list[ChaoticProduct] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def has_issues(self) -> bool:
        return bool(self.products_with_many_changes or self.flip_flop_products
                     or self.short_promos or self.warnings)


@dataclass
class PriceAnalysisReport:
    """Pełny raport analizy cenowej."""
    account_name: str
    generated_at: str
    total_products: int
    products_with_performance: int
    products_on_promo: int
    total_cost: float = 0.0
    avg_cost_per_product: float = 0.0
    low_spend_warning: str = ""  # ostrzeżenie gdy za mało wydatków na wnioski

    top_performers: list[PriceRow] = field(default_factory=list)
    promo_products: list[PriceRow] = field(default_factory=list)
    price_sensitive: list[PriceImpact] = field(default_factory=list)
    overpriced: list[PriceRow] = field(default_factory=list)
    recent_changes: list[PriceChange] = field(default_factory=list)


# ------------------------------------------------------------------ #
#  Walidacja historii zmian cen (KROK 0)
# ------------------------------------------------------------------ #

def validate_price_changes(
    changes: list[PriceChange],
    max_changes_per_product: int = 3,
    min_promo_days: int = 7,
    min_change_pct: float = 5.0,
    lookback_days: int = 30,
) -> PriceValidation:
    """Sprawdź logiczność historii zmian cen PRZED analizą.

    Filtruje mikrozmiany (< min_change_pct) — typowo szum walutowy/cennikowy
    z automatycznych feedów. Dopiero na znaczących zmianach wykrywa problemy.

    Wykrywa:
    - Produkty z >max_changes_per_product zmianami w lookback_days
    - Flip-flop: promo→podwyżka→promo (zmiana kierunku 2+ razy)
    - Krótkie promocje: promo_start→promo_end w <min_promo_days dni

    Args:
        changes: Lista zmian cen z Price Panda.
        max_changes_per_product: Próg podejrzanej liczby zmian (domyślnie 3).
        min_promo_days: Min. dni promocji, żeby uznać za celową (domyślnie 7).
        min_change_pct: Min. zmiana ceny (%), żeby uznać za znaczącą (domyślnie 5).
            Zmiany poniżej tego progu to szum walutowy/cennikowy — odrzucane.
        lookback_days: Ile dni wstecz analizować (domyślnie 30).

    Returns:
        PriceValidation z ostrzeżeniami i listą problematycznych produktów.
    """
    if not changes:
        return PriceValidation(
            date_range_start="", date_range_end="", date_range_days=0,
            total_changes=0, significant_changes=0, filtered_out_count=0,
            unique_products_changed=0,
            warnings=["Brak historii zmian cen w arkuszu."],
        )

    # Parsuj daty
    dated_changes: list[tuple[datetime, PriceChange]] = []
    for c in changes:
        d = _parse_date(c.change_date)
        if d:
            dated_changes.append((d, c))

    if not dated_changes:
        return PriceValidation(
            date_range_start="", date_range_end="", date_range_days=0,
            total_changes=len(changes), significant_changes=0,
            filtered_out_count=0, unique_products_changed=0,
            warnings=["Nie udało się sparsować dat zmian cen."],
        )

    dated_changes.sort(key=lambda x: x[0])
    earliest = dated_changes[0][0]
    latest = dated_changes[-1][0]
    span_days = (latest - earliest).days

    # Filtruj do lookback_days
    cutoff = latest - timedelta(days=lookback_days)
    recent_all = [(d, c) for d, c in dated_changes if d >= cutoff]

    # Odrzuć mikrozmiany (< min_change_pct) — szum walutowy/cennikowy
    recent = [(d, c) for d, c in recent_all if abs(c.change_pct) >= min_change_pct]
    filtered_out = len(recent_all) - len(recent)

    # Grupuj po produkcie (tylko znaczące zmiany)
    by_product: dict[str, list[tuple[datetime, PriceChange]]] = {}
    for d, c in recent:
        by_product.setdefault(c.item_id, []).append((d, c))

    many_changes: list[ChaoticProduct] = []
    flip_flops: list[ChaoticProduct] = []
    short_promos: list[ChaoticProduct] = []

    for item_id, product_changes in by_product.items():
        product_changes.sort(key=lambda x: x[0])
        title = product_changes[0][1].title
        count = len(product_changes)
        p_span = (product_changes[-1][0] - product_changes[0][0]).days if count > 1 else 0

        # Za dużo zmian
        if count > max_changes_per_product:
            many_changes.append(ChaoticProduct(
                item_id=item_id, title=title, changes_count=count,
                days_span=p_span,
                changes=[c for _, c in product_changes],
                pattern=f"{count} zmian w {p_span} dni",
            ))

        # Flip-flop: zmiana kierunku ceny (spadek→wzrost→spadek)
        if count >= 3:
            directions = []
            for _, c in product_changes:
                if c.change_type in ("promo_start", "price_decrease"):
                    directions.append("down")
                else:
                    directions.append("up")
            reversals = sum(
                1 for i in range(1, len(directions))
                if directions[i] != directions[i - 1]
            )
            if reversals >= 2:
                pattern_parts = []
                for _, c in product_changes:
                    if c.change_type == "promo_start":
                        pattern_parts.append("promo")
                    elif c.change_type == "promo_end":
                        pattern_parts.append("podwyżka")
                    elif c.change_type == "price_decrease":
                        pattern_parts.append("obniżka")
                    else:
                        pattern_parts.append("wzrost")
                flip_flops.append(ChaoticProduct(
                    item_id=item_id, title=title, changes_count=count,
                    days_span=p_span,
                    changes=[c for _, c in product_changes],
                    pattern="→".join(pattern_parts) + f" w {p_span} dni",
                ))

        # Krótkie promocje: promo_start → promo_end w < min_promo_days
        for i in range(len(product_changes) - 1):
            d1, c1 = product_changes[i]
            d2, c2 = product_changes[i + 1]
            if c1.change_type == "promo_start" and c2.change_type in ("promo_end", "price_increase"):
                promo_duration = (d2 - d1).days
                if promo_duration < min_promo_days:
                    short_promos.append(ChaoticProduct(
                        item_id=item_id, title=title, changes_count=2,
                        days_span=promo_duration,
                        changes=[c1, c2],
                        pattern=f"promo trwała tylko {promo_duration} dni",
                    ))

    # Ostrzeżenia
    warnings: list[str] = []
    if span_days < 14:
        warnings.append(f"Historia zmian obejmuje tylko {span_days} dni — za mało na wiarygodną analizę.")
    if not recent:
        warnings.append(f"Brak znaczących zmian cen (>= {min_change_pct}%) w ostatnich {lookback_days} dniach.")
    if filtered_out > 0:
        pct = filtered_out / len(recent_all) * 100 if recent_all else 0
        warnings.append(
            f"Odrzucono {filtered_out} mikrozmian (< {min_change_pct}%) "
            f"— {pct:.0f}% to szum walutowy/cennikowy."
        )

    return PriceValidation(
        date_range_start=earliest.strftime("%Y-%m-%d"),
        date_range_end=latest.strftime("%Y-%m-%d"),
        date_range_days=span_days,
        total_changes=len(changes),
        significant_changes=len(recent),
        filtered_out_count=filtered_out,
        unique_products_changed=len(by_product),
        products_with_many_changes=many_changes,
        flip_flop_products=flip_flops,
        short_promos=short_promos,
        warnings=warnings,
    )


# ------------------------------------------------------------------ #
#  Odczyt danych z Sheets
# ------------------------------------------------------------------ #

def _get_sheet_id(account: Account) -> str:
    """Pobierz price_sheet_id z konta. Rzuć błąd jeśli brak."""
    if not account.price_sheet_id:
        raise ValueError(
            f"Konto '{account.name}' nie ma skonfigurowanego arkusza cenowego.\n"
            f"Dodaj price_sheet_id do konfiguracji konta w ~/.gads/accounts.yaml\n"
            f"(ID arkusza z URL-a Google Sheets od Price Panda Pro)."
        )
    return account.price_sheet_id


def _get_value(row: dict, *keys: str) -> str:
    """Pobierz wartość z dict próbując kolejne klucze (adaptacyjne mapowanie).

    Najpierw szuka dokładnego klucza, potem prefixowego dopasowania
    (np. "Cena regularna" znajdzie "Cena regularna (PLN)").
    """
    # Dokładne dopasowanie
    for key in keys:
        if key in row and row[key]:
            return row[key]
    # Prefix — nagłówek zaczyna się od szukanego klucza (np. waluta w nawiasie)
    for key in keys:
        for col, val in row.items():
            if col.startswith(key) and col != key and val:
                return val
    return ""


def read_current_prices(account: Account, reg: Registry) -> list[PriceRow]:
    """Czytaj zakładkę 'Aktualne ceny' z Price Panda."""
    sheet_id = _get_sheet_id(account)
    rows = read_sheet_as_dicts(sheet_id, "Aktualne ceny!A:Z", reg)

    prices = []
    for r in rows:
        item_id = _get_value(r, "Item ID", "item_id", "ID produktu", "Product ID")
        if not item_id:
            continue

        title = _get_value(r, "Tytuł produktu", "Tytuł", "Title", "title")
        regular = _parse_float(_get_value(r, "Cena regularna", "Cena", "Price", "Regular Price"))
        promo = _parse_float(_get_value(r, "Cena promocyjna", "Sale Price", "Promo Price"))
        effective = _parse_float(_get_value(r, "Cena efektywna", "Effective Price"))
        if effective == 0:
            effective = promo if promo > 0 else regular

        conversions = _parse_float(_get_value(r, "Konwersje (45 dni)", "Konwersje", "Conversions"))
        conv_value = _parse_float(_get_value(r, "Wartość konwersji", "Conv Value", "Conv. Value"))
        clicks = _parse_int(_get_value(r, "Kliknięcia", "Clicks"))
        impressions = _parse_int(_get_value(r, "Wyświetlenia", "Impressions"))
        cost = _parse_float(_get_value(r, "Koszt", "Cost"))
        # ROAS i CR liczymy sami — format w arkuszu bywa niespójny (ratio vs %)
        roas = (conv_value / cost * 100) if cost > 0 else 0.0
        cr = (conversions / clicks * 100) if clicks > 0 else 0.0
        last_check = _get_value(r, "Ostatnie sprawdzenie", "Last Check", "Data")

        prices.append(PriceRow(
            item_id=item_id, title=title,
            regular_price=regular, promo_price=promo, effective_price=effective,
            conversions=conversions, conv_value=conv_value,
            clicks=clicks, impressions=impressions, cost=cost,
            roas=roas, cr=cr, last_check=last_check,
        ))

    return prices


def read_price_changes(account: Account, reg: Registry) -> list[PriceChange]:
    """Czytaj zakładkę 'Historia zmian cen' z Price Panda."""
    sheet_id = _get_sheet_id(account)
    rows = read_sheet_as_dicts(sheet_id, "Historia zmian cen!A:Z", reg)

    changes = []
    for r in rows:
        item_id = _get_value(r, "Item ID", "item_id", "ID produktu", "Product ID")
        if not item_id:
            continue

        title = _get_value(r, "Tytuł produktu", "Tytuł", "Title")
        old_price = _parse_float(_get_value(r, "Poprzednia cena", "Stara cena", "Cena przed", "Old Price", "Previous Price"))
        new_price = _parse_float(_get_value(r, "Nowa cena", "Cena po", "New Price", "Current Price"))
        change_date = _get_value(r, "Data zmiany", "Data", "Date", "Change Date")
        change_type = _classify_price_change(old_price, new_price)

        if old_price == 0 and new_price == 0:
            continue

        changes.append(PriceChange(
            item_id=item_id, title=title,
            old_price=old_price, new_price=new_price,
            change_date=change_date, change_type=change_type,
        ))

    return changes


def read_daily_history(account: Account, reg: Registry) -> list[dict]:
    """Czytaj zakładkę 'Historia dzienna' z Price Panda (surowe dict-y)."""
    sheet_id = _get_sheet_id(account)
    return read_sheet_as_dicts(sheet_id, "Historia dzienna!A:Z", reg)


# ------------------------------------------------------------------ #
#  Klasyfikacja i analiza
# ------------------------------------------------------------------ #

def _classify_price_change(old_price: float, new_price: float) -> str:
    """Klasyfikuj typ zmiany ceny."""
    if old_price == 0:
        return "price_decrease" if new_price > 0 else "price_decrease"
    change_pct = _pct_change(old_price, new_price)
    if change_pct < -15:
        return "promo_start"
    elif change_pct > 15:
        return "promo_end"
    elif change_pct < 0:
        return "price_decrease"
    else:
        return "price_increase"


def _parse_date(date_str: str) -> datetime | None:
    """Parsuj datę z różnych formatów (DD.MM.YYYY, YYYY-MM-DD, z/bez godziny)."""
    if not date_str or not isinstance(date_str, str):
        return None
    s = date_str.strip()
    for fmt in (
        "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
        "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M", "%d.%m.%Y",
        "%d/%m/%Y", "%d-%m-%Y",
    ):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _aggregate_period(
    daily_rows: list[dict],
    item_id: str,
    pivot_date: datetime,
    days_before: int = 7,
    days_after: int = 7,
) -> tuple[dict, dict]:
    """Porównaj metryki punkt-do-punktu: snapshot PRZED zmianą vs PO zmianie.

    Price Panda "Historia dzienna" zawiera kumulatywne snapshoty (45-dniowy lookback),
    NIE dzienne metryki. Dlatego bierzemy najbliższy snapshot sprzed zmiany
    i najbliższy snapshot po zmianie (min. days_after dni później),
    zamiast sumować wiersze.

    Returns:
        (before_metrics, after_metrics) — dict z clicks, cost, conversions, conv_value
    """
    empty = {"clicks": 0, "cost": 0.0, "conversions": 0.0, "conv_value": 0.0}

    # Zbierz snapshoty produktu z datami
    snapshots: list[tuple[datetime, dict]] = []
    for row in daily_rows:
        row_item = _get_value(row, "Item ID", "item_id", "ID produktu", "Product ID")
        if row_item != item_id:
            continue

        row_date_str = _get_value(row, "Data", "Data i czas", "Date", "Dzień")
        row_date = _parse_date(row_date_str)
        if not row_date:
            continue

        snapshots.append((row_date, {
            "clicks": _parse_int(_get_value(row, "Kliknięcia", "Clicks")),
            "cost": _parse_float(_get_value(row, "Koszt", "Cost")),
            "conversions": _parse_float(_get_value(row, "Konwersje", "Conversions")),
            "conv_value": _parse_float(_get_value(row, "Wartość konwersji", "Conv Value")),
        }))

    if not snapshots:
        return empty.copy(), empty.copy()

    snapshots.sort(key=lambda x: x[0])

    # Najbliższy snapshot PRZED zmianą ceny (max days_before dni wcześniej)
    before = empty.copy()
    earliest = pivot_date - timedelta(days=days_before)
    for dt, metrics in reversed(snapshots):
        if earliest <= dt < pivot_date:
            before = metrics
            break

    # Najbliższy snapshot PO zmianie (min. days_after dni później)
    after = empty.copy()
    target_after = pivot_date + timedelta(days=days_after)
    latest = pivot_date + timedelta(days=days_after + 7)  # okno szukania
    for dt, metrics in snapshots:
        if target_after <= dt <= latest:
            after = metrics
            break

    return before, after


def analyze_price_impact(
    changes: list[PriceChange],
    daily_history: list[dict],
    min_clicks: int = 5,
    min_change_pct: float = 5.0,
    min_cost: float = 5.0,
) -> list[PriceImpact]:
    """Koreluj zmiany cen z wynikami (7 dni przed vs 7 dni po).

    Args:
        changes: Lista zmian cen z Price Panda.
        daily_history: Historia dzienna (surowe dict-y).
        min_clicks: Min. kliknięć w okresie, żeby uznać wynik za wiarygodny.
        min_change_pct: Min. zmiana ceny (%), żeby analizować (< 5% = szum walutowy).
        min_cost: Min. koszt w przynajmniej jednym okresie (przed/po).

    Returns:
        Lista PriceImpact posortowana po |roas_change_pct| desc.
    """
    impacts = []

    for change in changes:
        if abs(change.change_pct) < min_change_pct:
            continue

        pivot = _parse_date(change.change_date)
        if not pivot:
            continue

        before, after = _aggregate_period(daily_history, change.item_id, pivot)

        if before["clicks"] < min_clicks and after["clicks"] < min_clicks:
            continue

        # Min. koszt — poniżej nie wyciągamy wniosków
        if before["cost"] < min_cost and after["cost"] < min_cost:
            continue

        before_roas = (
            (before["conv_value"] / before["cost"] * 100) if before["cost"] > 0 else 0.0
        )
        after_roas = (
            (after["conv_value"] / after["cost"] * 100) if after["cost"] > 0 else 0.0
        )

        impacts.append(PriceImpact(
            item_id=change.item_id,
            title=change.title,
            change_date=change.change_date,
            price_change_pct=change.change_pct,
            change_type=change.change_type,
            before_clicks=before["clicks"],
            before_cost=before["cost"],
            before_conversions=before["conversions"],
            before_conv_value=before["conv_value"],
            before_roas=before_roas,
            after_clicks=after["clicks"],
            after_cost=after["cost"],
            after_conversions=after["conversions"],
            after_conv_value=after["conv_value"],
            after_roas=after_roas,
        ))

    impacts.sort(key=lambda x: abs(x.roas_change_pct), reverse=True)
    return impacts


# ------------------------------------------------------------------ #
#  Raport
# ------------------------------------------------------------------ #

def build_report(
    account: Account,
    reg: Registry,
    target_roas: float | None = None,
    top_n: int = 10,
    min_cost: float = 10.0,
) -> PriceAnalysisReport:
    """Zbuduj pełny raport analizy cenowej.

    Args:
        account: Konto Google Ads.
        reg: Registry z credentials.
        target_roas: Docelowy ROAS (%, np. 500). Domyślnie z profilu konta.
        top_n: Ile produktów w top performers.
        min_cost: Min. koszt produktu, żeby uwzględnić w analizie.

    Returns:
        PriceAnalysisReport z podsumowaniem, top performers, promo, wrażliwymi na cenę.
    """
    prices = read_current_prices(account, reg)
    changes = read_price_changes(account, reg)

    # Historia dzienna — potrzebna do price impact
    try:
        daily = read_daily_history(account, reg)
    except Exception:
        daily = []

    if target_roas is None:
        target_roas = account.profile.target_roas or 500.0

    # Filtruj produkty z wydatkami
    active = [p for p in prices if p.has_performance]
    promo = [p for p in active if p.is_on_promo]

    total_cost = sum(p.cost for p in active)
    avg_cost = total_cost / len(active) if active else 0

    # Analiza cenowa wymaga produktów z sensownym wydatkiem
    # Poniżej min_cost = szum statystyczny, nie wyciągamy wniosków
    significant = [p for p in active if p.cost >= min_cost]

    # Low spend warning
    low_spend_warning = ""
    if not significant:
        low_spend_warning = (
            f"Brak produktów z kosztem >= {min_cost:.0f} {account.currency}. "
            f"Łączny koszt {total_cost:.0f} {account.currency} rozłożony na {len(active)} produktów "
            f"(średnio {avg_cost:.2f}/produkt) — za mało na wnioski cenowe."
        )
    elif len(significant) < 10:
        low_spend_warning = (
            f"Tylko {len(significant)} produktów z kosztem >= {min_cost:.0f} {account.currency}. "
            f"Wnioski cenowe mogą być mało wiarygodne."
        )

    # Top performers — najwyższy ROAS, ale tylko z sensownym wydatkiem
    pool = significant if significant else active
    top = sorted(pool, key=lambda p: p.roas, reverse=True)[:top_n]

    # Overpriced — koszt powyżej średniej, ROAS poniżej targetu
    overpriced = [
        p for p in significant
        if p.cost > avg_cost and p.roas < target_roas and p.roas > 0
    ]
    overpriced.sort(key=lambda p: p.cost, reverse=True)

    # Price impact — korelacja zmian cen z wynikami (z min_cost)
    impacts = (
        analyze_price_impact(changes, daily, min_cost=min_cost)
        if changes and daily else []
    )

    # Ostatnie zmiany cen (30 dni)
    now = datetime.now()
    recent = []
    for c in changes:
        d = _parse_date(c.change_date)
        if d and (now - d).days <= 30:
            recent.append(c)
    recent.sort(key=lambda c: c.change_date, reverse=True)

    return PriceAnalysisReport(
        account_name=account.name,
        generated_at=now.strftime("%Y-%m-%d %H:%M"),
        total_products=len(prices),
        products_with_performance=len(active),
        products_on_promo=len(promo),
        total_cost=total_cost,
        avg_cost_per_product=avg_cost,
        low_spend_warning=low_spend_warning,
        top_performers=top,
        promo_products=promo,
        price_sensitive=impacts[:top_n],
        overpriced=overpriced[:top_n],
        recent_changes=recent[:20],
    )
