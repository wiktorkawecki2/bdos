"""Analiza sezonowości konta Google Ads.

Porównuje ostatnie 30 dni (do wczoraj) z tym samym okresem rok temu na 4 poziomach:
0. Kampanie (pełne konto — campaigns entity)
1. Product types (l1 > l2)
2. Brands
3. Produkty (item_id) — drill-down

Totals z campaigns (pełne konto). Warstwy produktowe z shopping_performance.
Lookahead: porównuje bieżący miesiąc ub.r. z następnym miesiącem ub.r. (pełne miesiące).
"""

from collections import defaultdict
from datetime import date, timedelta
import calendar


def monthly_overview(ctx, today=None):
    """Przegląd 13 miesięcy — miesięczne totale konta.

    Pobiera dane z kampanii (nie shopping_performance) żeby mieć konwersje
    by conversion time. Zwraca listę dict per miesiąc + zapisuje sezonowość
    do profilu konta.

    Returns:
        dict z kluczami:
        - months: list[dict] — 13 miesięcy od najstarszego, każdy z:
            month (int), year (int), label (str), clicks, cost, conversions,
            conv_value, roas, is_current (bool)
        - saved: bool — czy zapisano sezonowość do profilu
    """
    if today is None:
        today = date.today()

    yesterday = today - timedelta(days=1)

    # 13 miesięcy wstecz (bieżący + 12 poprzednich)
    result = ctx.engine.execute(
        entity="campaigns",
        fields=["clicks", "cost", "conversions", "conv_value"],
        filters=["cost > 0"],
        days=395,  # ~13 miesięcy
        segment_by="date",
    )

    # Agregacja per (year, month)
    monthly = defaultdict(lambda: {"clicks": 0, "cost": 0.0, "conv": 0.0, "value": 0.0})

    for r in result.data:
        d = r.get("date", "")
        if not d:
            continue
        parts = d.split("-")
        row_date = date(int(parts[0]), int(parts[1]), int(parts[2]))

        # Pomijaj dziś
        if row_date >= today:
            continue

        key = (row_date.year, row_date.month)
        monthly[key]["clicks"] += r.get("clicks", 0) or 0
        monthly[key]["cost"] += r.get("cost", 0) or 0
        monthly[key]["conv"] += r.get("conversions", 0) or 0
        monthly[key]["value"] += r.get("conv_value", 0) or 0

    # Zbuduj listę 13 miesięcy
    months_list = []
    month_names = [
        "", "sty", "lut", "mar", "kwi", "maj", "cze",
        "lip", "sie", "wrz", "paz", "lis", "gru",
    ]

    # Generuj 13 miesięcy wstecz
    cur_year, cur_month = today.year, today.month
    for i in range(12, -1, -1):
        y = cur_year
        m = cur_month - i
        while m <= 0:
            m += 12
            y -= 1
        key = (y, m)
        data = monthly.get(key, {"clicks": 0, "cost": 0, "conv": 0, "value": 0})
        is_current = (y == cur_year and m == cur_month)
        months_list.append({
            "year": y,
            "month": m,
            "label": f"{month_names[m]} {y}",
            "clicks": data["clicks"],
            "cost": data["cost"],
            "conversions": data["conv"],
            "conv_value": data["value"],
            "roas": _roas(data["value"], data["cost"]),
            "is_current": is_current,
        })

    # Oblicz sezonowość (indeks: 100 = średnia miesięczna z pełnych 12 miesięcy)
    # Bierzemy ostatnie 12 pełnych miesięcy (bez bieżącego)
    full_months = [m for m in months_list if not m["is_current"]][-12:]
    avg_value = sum(m["conv_value"] for m in full_months) / 12 if full_months else 1

    seasonality = {}
    last_year_monthly = {}
    for m in full_months:
        mo_str = str(m["month"])
        seasonality[mo_str] = round(m["conv_value"] / avg_value * 100, 1) if avg_value > 0 else 0
        last_year_monthly[mo_str] = round(m["conv_value"], 2)

    # Zapisz do profilu konta
    saved = False
    try:
        alias = ctx.account.alias
        ctx.reg.update_profile(
            alias,
            seasonality=seasonality,
            last_year_monthly=last_year_monthly,
        )
        saved = True
    except Exception:
        pass

    return {
        "months": months_list,
        "seasonality": seasonality,
        "last_year_monthly": last_year_monthly,
        "saved": saved,
        "currency": ctx.account.currency,
        "account_name": ctx.account.name,
    }


def analyze(ctx, days=30, today=None):
    """Główna analiza sezonowości.

    Args:
        ctx: BdosContext
        days: ile dni wstecz (domyślnie 30)
        today: override daty (do testów)

    Returns:
        dict z gotowymi danymi do prezentacji
    """
    if today is None:
        today = date.today()

    account = ctx.account
    currency = account.currency
    current_month = today.month
    next_month = (current_month % 12) + 1
    days_in_month = calendar.monthrange(today.year, current_month)[1]

    # Okres: ostatnie N dni do wczoraj (dziś = niepełne dane)
    yesterday = today - timedelta(days=1)
    period_end = yesterday
    period_start = yesterday - timedelta(days=days - 1)

    # Ten sam okres rok temu
    ly_end = date(yesterday.year - 1, yesterday.month, yesterday.day)
    ly_start = date(period_start.year - 1, period_start.month, period_start.day)

    # Lookahead: pełne miesiące ub.r. (bieżący vs następny)
    next_month_for_lookahead = (current_month % 12) + 1

    # Sezonowość z profilu
    seasonality_insights = None
    if account.profile and account.profile.seasonality:
        from bdos.core.onboarding import get_seasonality_insights
        ly_monthly = (
            account.profile.last_year_monthly
            if hasattr(account.profile, "last_year_monthly")
            else {}
        )
        raw_insights = get_seasonality_insights(
            account.profile.seasonality, last_year_monthly=ly_monthly
        )
        seasonality_insights = [
            {"severity": ins.severity, "message": ins.message, "action": ins.action}
            for ins in raw_insights
        ]

    # Dane historyczne — od ly_start do wczoraj
    total_days_needed = (yesterday - ly_start).days + 1

    # === Warstwa 0: Kampanie (pełne konto) ===
    camps = ctx.engine.execute(
        entity="campaigns",
        fields=["id", "name", "type", "clicks", "cost", "conversions", "conv_value"],
        filters=["cost > 0"],
        days=total_days_needed,
        segment_by="date",
    )

    # Agregacja kampanii per period
    camp_cur = defaultdict(lambda: {"name": "", "type": "", "clicks": 0, "cost": 0.0, "conv": 0.0, "value": 0.0})
    camp_ly = defaultdict(lambda: {"name": "", "type": "", "clicks": 0, "cost": 0.0, "conv": 0.0, "value": 0.0})
    account_cur = {"clicks": 0, "cost": 0.0, "conv": 0.0, "value": 0.0}
    account_ly = {"clicks": 0, "cost": 0.0, "conv": 0.0, "value": 0.0}

    for r in camps.data:
        d = r.get("date", "")
        if not d:
            continue
        parts = d.split("-")
        row_date = date(int(parts[0]), int(parts[1]), int(parts[2]))

        cid = r.get("id", "")
        clicks = r.get("clicks", 0) or 0
        cost = r.get("cost", 0) or 0
        conv = r.get("conversions", 0) or 0
        value = r.get("conv_value", 0) or 0

        if period_start <= row_date <= period_end:
            _add(camp_cur[cid], clicks, cost, conv, value)
            camp_cur[cid]["name"] = r.get("name", "")
            camp_cur[cid]["type"] = r.get("type", "")
            account_cur["clicks"] += clicks
            account_cur["cost"] += cost
            account_cur["conv"] += conv
            account_cur["value"] += value

        if ly_start <= row_date <= ly_end:
            _add(camp_ly[cid], clicks, cost, conv, value)
            camp_ly[cid]["name"] = r.get("name", "")
            camp_ly[cid]["type"] = r.get("type", "")
            account_ly["clicks"] += clicks
            account_ly["cost"] += cost
            account_ly["conv"] += conv
            account_ly["value"] += value

    # Warstwa kampanii — porównanie
    all_camp_ids = set(camp_cur.keys()) | set(camp_ly.keys())
    campaigns_comparison = []
    for cid in all_camp_ids:
        cur = camp_cur.get(cid, {"name": "", "type": "", "clicks": 0, "cost": 0.0, "conv": 0.0, "value": 0.0})
        ly = camp_ly.get(cid, {"name": "", "type": "", "clicks": 0, "cost": 0.0, "conv": 0.0, "value": 0.0})
        if cur["cost"] == 0 and ly["cost"] == 0:
            continue
        name = cur["name"] or ly["name"]
        ctype = cur["type"] or ly["type"]
        campaigns_comparison.append({
            "id": cid,
            "name": name,
            "type": ctype,
            "cur_clicks": cur["clicks"],
            "cur_cost": cur["cost"],
            "cur_conv": cur["conv"],
            "cur_value": cur["value"],
            "cur_roas": _roas(cur["value"], cur["cost"]),
            "ly_clicks": ly["clicks"],
            "ly_cost": ly["cost"],
            "ly_conv": ly["conv"],
            "ly_value": ly["value"],
            "ly_roas": _roas(ly["value"], ly["cost"]),
        })
    campaigns_comparison.sort(key=lambda x: x["cur_cost"], reverse=True)

    # === Warstwa 1-3: Produkty (shopping_performance) ===
    shop = ctx.engine.execute(
        entity="shopping_performance",
        fields=[
            "product_type_l1", "product_type_l2", "product_brand",
            "product_item_id", "product_title",
            "clicks", "cost", "conversions", "conv_value",
        ],
        filters=["cost > 0"],
        days=total_days_needed,
        segment_by="date",
    )

    # Agregacja — dwa buckety: "cur" (ostatnie 30d) i "ly" (te same daty ub.r.)
    # Plus buckety per (yr, mo) dla lookahead
    type_cur = defaultdict(_zero)
    type_ly = defaultdict(_zero)
    type_monthly = defaultdict(lambda: defaultdict(_zero))

    brand_cur = defaultdict(_zero)
    brand_ly = defaultdict(_zero)

    item_cur = defaultdict(_zero_item)
    item_ly = defaultdict(_zero_item)

    for r in shop.data:
        d = r.get("date", "")
        if not d:
            continue
        parts = d.split("-")
        row_date = date(int(parts[0]), int(parts[1]), int(parts[2]))

        l1 = r.get("product_type_l1", "") or ""
        l2 = r.get("product_type_l2", "") or ""
        ptype = f"{l1} > {l2}" if l2 else l1 or "(brak typu)"
        brand = r.get("product_brand", "") or "(brak marki)"
        item_id = r.get("product_item_id", "") or ""
        title = r.get("product_title", "") or ""

        clicks = r.get("clicks", 0) or 0
        cost = r.get("cost", 0) or 0
        conv = r.get("conversions", 0) or 0
        value = r.get("conv_value", 0) or 0

        # Bucket: current period
        if period_start <= row_date <= period_end:
            _add(type_cur[ptype], clicks, cost, conv, value)
            _add(brand_cur[brand], clicks, cost, conv, value)
            if item_id:
                _add(item_cur[item_id], clicks, cost, conv, value)
                if title:
                    item_cur[item_id]["title"] = title
                item_cur[item_id]["type"] = ptype

        # Bucket: same period last year
        if ly_start <= row_date <= ly_end:
            _add(type_ly[ptype], clicks, cost, conv, value)
            _add(brand_ly[brand], clicks, cost, conv, value)
            if item_id:
                _add(item_ly[item_id], clicks, cost, conv, value)
                if title:
                    item_ly[item_id]["title"] = title
                item_ly[item_id]["type"] = ptype

        # Monthly buckets for lookahead (full months last year)
        if row_date.year == today.year - 1:
            mo_key = (row_date.year, row_date.month)
            _add(type_monthly[ptype][mo_key], clicks, cost, conv, value)

    # Keys for lookahead
    ly_mo_key = (today.year - 1, current_month)
    nly_mo_key = (today.year - 1, next_month_for_lookahead)

    # Warstwa 1: Product types
    all_types = set(type_cur.keys()) | set(type_ly.keys())
    types = _build_comparison_from_buckets(all_types, type_cur, type_ly, 0, 0)
    types_lookahead = _build_lookahead_from_monthly(all_types | set(type_monthly.keys()), type_monthly, ly_mo_key, nly_mo_key)

    # Warstwa 2: Brands
    all_brands = set(brand_cur.keys()) | set(brand_ly.keys())
    brands = _build_comparison_from_buckets(all_brands, brand_cur, brand_ly, 50, 300)
    brands_lookahead = _build_lookahead_significant_from_monthly(all_brands, type_monthly, ly_mo_key, nly_mo_key)

    # Warstwa 3: Produkty
    all_items = set(item_cur.keys()) | set(item_ly.keys())
    items_underspend = _find_underspend_from_buckets(all_items, item_cur, item_ly, 200)
    items_waste = _find_waste_from_buckets(item_cur, item_ly, 30)
    items_top = _find_top_from_buckets(item_cur, 20, 500)

    # Totale produktowe (shopping_performance) — do pokrycia
    shop_cur = {"clicks": 0, "cost": 0.0, "value": 0.0}
    shop_ly = {"clicks": 0, "cost": 0.0, "value": 0.0}
    for ptype in all_types:
        cur = type_cur.get(ptype, _zero())
        ly = type_ly.get(ptype, _zero())
        shop_cur["clicks"] += cur["clicks"]
        shop_cur["cost"] += cur["cost"]
        shop_cur["value"] += cur["value"]
        shop_ly["clicks"] += ly["clicks"]
        shop_ly["cost"] += ly["cost"]
        shop_ly["value"] += ly["value"]

    # Pokrycie — ile % wydatków konta jest w danych produktowych
    coverage_cost = (shop_cur["cost"] / account_cur["cost"] * 100) if account_cur["cost"] > 0 else 0
    coverage_value = (shop_cur["value"] / account_cur["value"] * 100) if account_cur["value"] > 0 else 0

    return {
        "account_name": account.name,
        "currency": currency,
        "period_days": days,
        "period_start": period_start.isoformat(),
        "period_end": period_end.isoformat(),
        "ly_start": ly_start.isoformat(),
        "ly_end": ly_end.isoformat(),
        "days_in_month": days_in_month,
        "campaigns": campaigns_comparison,
        "types": types,
        "types_lookahead": types_lookahead,
        "brands": brands,
        "brands_lookahead": brands_lookahead,
        "items_underspend": items_underspend,
        "items_waste": items_waste,
        "items_top": items_top,
        "totals": {
            "cur_clicks": account_cur["clicks"],
            "cur_cost": account_cur["cost"],
            "cur_conv": account_cur["conv"],
            "cur_value": account_cur["value"],
            "ly_clicks": account_ly["clicks"],
            "ly_cost": account_ly["cost"],
            "ly_conv": account_ly["conv"],
            "ly_value": account_ly["value"],
        },
        "product_totals": {
            "cur_clicks": shop_cur["clicks"],
            "cur_cost": shop_cur["cost"],
            "cur_value": shop_cur["value"],
            "ly_clicks": shop_ly["clicks"],
            "ly_cost": shop_ly["cost"],
            "ly_value": shop_ly["value"],
        },
        "coverage": {
            "cost_pct": round(coverage_cost, 1),
            "value_pct": round(coverage_value, 1),
        },
        "seasonality_insights": seasonality_insights,
    }


# ── Helpers ──────────────────────────────────────────────────────


def _zero():
    return {"clicks": 0, "cost": 0.0, "conv": 0.0, "value": 0.0}


def _zero_item():
    return {"clicks": 0, "cost": 0.0, "conv": 0.0, "value": 0.0, "title": "", "type": ""}


def _add(bucket, clicks, cost, conv, value):
    bucket["clicks"] += clicks
    bucket["cost"] += cost
    bucket["conv"] += conv
    bucket["value"] += value


def _roas(value, cost):
    return (value / cost * 100) if cost > 0 else 0.0


def _build_comparison_from_buckets(names, cur_data, ly_data, min_cost, min_ly_value):
    results = []
    for name in names:
        cur = cur_data.get(name, _zero())
        ly = ly_data.get(name, _zero())
        if cur["cost"] < min_cost and ly["value"] < min_ly_value:
            continue
        if cur["cost"] == 0 and ly["cost"] == 0:
            continue
        results.append({
            "name": name,
            "cur_clicks": cur["clicks"],
            "cur_cost": cur["cost"],
            "cur_value": cur["value"],
            "cur_conv": cur["conv"],
            "cur_roas": _roas(cur["value"], cur["cost"]),
            "ly_clicks": ly["clicks"],
            "ly_cost": ly["cost"],
            "ly_value": ly["value"],
            "ly_conv": ly["conv"],
        })
    results.sort(key=lambda x: x["cur_cost"], reverse=True)
    return results


def _build_lookahead_from_monthly(names, monthly_data, ly_mo_key, nly_mo_key):
    results = []
    for name in names:
        months = monthly_data.get(name, {})
        ly = months.get(ly_mo_key, _zero())
        nly = months.get(nly_mo_key, _zero())
        if ly["clicks"] == 0 and nly["clicks"] == 0:
            continue
        if ly["clicks"] > 0:
            click_ratio = nly["clicks"] / ly["clicks"]
        else:
            click_ratio = 999
        if click_ratio > 1.3:
            trend = "UP"
        elif click_ratio < 0.7:
            trend = "DOWN"
        else:
            trend = "FLAT"
        results.append({
            "name": name,
            "ly_clicks": ly["clicks"],
            "ly_value": ly["value"],
            "nly_clicks": nly["clicks"],
            "nly_value": nly["value"],
            "trend": trend,
        })
    results.sort(key=lambda x: x["nly_value"], reverse=True)
    return results


def _build_lookahead_significant_from_monthly(names, monthly_data, ly_mo_key, nly_mo_key):
    results = []
    for name in names:
        months = monthly_data.get(name, {})
        ly = months.get(ly_mo_key, _zero())
        nly = months.get(nly_mo_key, _zero())
        if nly["value"] > ly["value"] * 1.5 and nly["value"] > 500:
            results.append({"name": name, "ly_value": ly["value"], "nly_value": nly["value"], "direction": "UP"})
        elif ly["value"] > nly["value"] * 1.5 and ly["value"] > 500:
            results.append({"name": name, "ly_value": ly["value"], "nly_value": nly["value"], "direction": "DOWN"})
    return results


def _find_underspend_from_buckets(all_items, cur_data, ly_data, min_ly_value):
    results = []
    for item_id in all_items:
        ly = ly_data.get(item_id, _zero_item())
        cur = cur_data.get(item_id, _zero_item())
        if ly["value"] > min_ly_value and cur["cost"] < ly["cost"] * 0.3:
            results.append({
                "item_id": item_id,
                "title": cur.get("title") or ly.get("title") or "",
                "type": cur.get("type") or ly.get("type") or "",
                "cur_clicks": cur["clicks"],
                "cur_cost": cur["cost"],
                "ly_clicks": ly["clicks"],
                "ly_cost": ly["cost"],
                "ly_value": ly["value"],
            })
    results.sort(key=lambda x: x["ly_value"], reverse=True)
    return results[:15]


def _find_waste_from_buckets(cur_data, ly_data, min_cost):
    results = []
    for item_id, cur in cur_data.items():
        if cur["cost"] > min_cost and cur["value"] == 0:
            ly = ly_data.get(item_id, _zero_item())
            results.append({
                "item_id": item_id,
                "title": cur.get("title") or "",
                "type": cur.get("type") or "",
                "cur_clicks": cur["clicks"],
                "cur_cost": cur["cost"],
                "ly_value": ly["value"],
            })
    results.sort(key=lambda x: x["cur_cost"], reverse=True)
    return results[:10]


def _find_top_from_buckets(cur_data, min_cost, min_roas):
    results = []
    for item_id, cur in cur_data.items():
        if cur["cost"] > min_cost and cur["value"] > 0:
            roas = _roas(cur["value"], cur["cost"])
            if roas > min_roas:
                results.append({
                    "item_id": item_id,
                    "title": cur.get("title") or "",
                    "type": cur.get("type") or "",
                    "cur_clicks": cur["clicks"],
                    "cur_cost": cur["cost"],
                    "cur_value": cur["value"],
                    "cur_roas": roas,
                })
    results.sort(key=lambda x: x["cur_roas"], reverse=True)
    return results[:10]
