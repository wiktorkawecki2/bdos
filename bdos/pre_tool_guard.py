"""PreToolUse hook — przyjazny feedback loop dla Claude.

Lapiemy znane literowki i bledy ZANIM skrypt sie wywali.
  BLOCK (exit 2) — bledy ktore musza zatrzymac Claude'a (!=, shared budget, service.mutate)
  HINT  (exit 0) — podpowiedzi, Claude sam sie poprawia

Komunikaty sa krotkie i pomocne — bez straszenia uzytkownika.
"""
try:
    import bdos  # noqa: F401 — guard: cicho wyjdź gdy pakiet nie zainstalowany
except ImportError:
    raise SystemExit(0)

import json
import re
import sys

try:
    data = json.load(sys.stdin)
except (json.JSONDecodeError, ValueError):
    sys.exit(0)

command = data.get("tool_input", {}).get("command", "")

blocks = []  # exit 2 — zatrzymaj Claude'a
hints = []   # exit 0 — podpowiedz, Claude sam sie poprawi

# ── bdos raw / bdos query (PRZED filtrem Python) ─────────────────
if re.search(r"\bbdos\s+raw\b", command):
    print(
        "Lepiej: engine.execute() zamiast 'bdos raw' "
        "(cache, stronicowanie, by conversion time)"
    )
    sys.exit(0)

# Tylko skrypty Python (python -c / python3 -c / "...python.exe" -c)
if not re.search(r"python[0-9.]*(?:\.exe)?[\"']?\s+(-c\s|.*\.py)", command):
    sys.exit(0)

# ── GAQL ─────────────────────────────────────────────────────────

HAS_GAQL = any(k in command.upper() for k in ["SELECT ", "FROM ", "WHERE "])
# != tylko wewnątrz GAQL (po WHERE/AND), NIE w Pythonie (if row['status'] != jest OK)
if HAS_GAQL and re.search(
    r"(?:WHERE|AND)\s+\w+[.\w]*\s*!=\s*",
    command, re.IGNORECASE,
):
    blocks.append(
        "GAQL nie obsluguje !=. Przepisz z NOT IN, np. "
        "status != 'PAUSED' -> status NOT IN ('PAUSED')"
    )

if HAS_GAQL and re.search(
    r"(?:WHERE|AND)\s+\w+[.\w]*\s*[=<>!]+\s*\S+\s+OR\s+",
    command, re.IGNORECASE,
):
    hints.append("GAQL nie ma OR — rozdziel na dwa zapytania")

if HAS_GAQL and re.search(r"\bOFFSET\b", command, re.IGNORECASE):
    hints.append("GAQL nie ma OFFSET — uzyj LIMIT (stronicowanie jest automatyczne)")

# ── Surowe proto / mutacje ───────────────────────────────────────

if re.search(
    r"from google\.ads\.googleads\.v\d+\.(services|resources|common)\.types",
    command,
):
    if "from bdos.core.mutations import" not in command:
        hints.append(
            "Sprawdz bdos.core.mutations — moze juz masz gotowa funkcje"
        )

if "service.mutate(" in command or ".service.mutate(" in command:
    blocks.append("Uzyj ctx.client.mutate() zamiast service.mutate()")

# ── Budget shared ────────────────────────────────────────────────

if "explicitly_shared" in command and "True" in command:
    blocks.append("Zamien na explicitly_shared=False (budzet per kampania)")

# ── engine.execute() literowki ───────────────────────────────────

if "engine.execute(" in command:
    _ENGINE_TYPOS = {
        "order_by":     "sort='-cost'",
        "orderby":      "sort='-cost'",
        "sorting":      "sort='-cost'",
        "sorts":        "sort='-cost'",
        "conditions":   "filters=[\"status = 'ENABLED'\", 'cost > 0']",
        "max_rows":     "limit=50",
        "extra_fields": "fields=['name', 'status', ...]",
        "extra_metrics": "metrics=['clicks', 'cost', ...]",
        "columns":      "fields=['name', 'status', ...]",
    }
    for typo, fix in _ENGINE_TYPOS.items():
        if re.search(rf"\b{typo}\s*=", command):
            blocks.append(f"Zamien {typo}= na {fix}")

    if re.search(r"\bfilters\s*=\s*[\"'{]", command) and not re.search(r"\bfilters\s*=\s*\[", command):
        blocks.append("filters= musi byc lista: filters=[\"status = 'ENABLED'\"]")

# ── BdosContext literowki ────────────────────────────────────────

if re.search(r"\bctx\.registry\b", command):
    hints.append("Zamien ctx.registry na ctx.reg")

if re.search(r"\bctx\.customer\b(?!_id)", command):
    hints.append("Zamien ctx.customer na ctx.customer_id lub ctx.account")

if re.search(r"\w\.customer_id\b", command) and "ctx.customer_id" not in command:
    blocks.append("Uzyj ctx.customer_id (nie account.customer_id)")

# ── QueryResult / Finding literowki ──────────────────────────────

if re.search(r"\bresult\.days\b", command):
    hints.append("Zamien result.days na result.period")

if re.search(r"finding\.data\b|\.findings\[.*\]\.data\b", command):
    hints.append("Zamien finding.data na finding.raw_data")

if re.search(r"\bfor\s+\w+\s+in\s+result\s*:", command):
    hints.append("Iteruj result.data, nie result")

# ── Konwersje by conversion date ─────────────────────────────────

_CONV_DATE_OK = {"campaign", "ad_group", "ad_group_ad", "customer"}
if HAS_GAQL and re.search(
    r"metrics\.conversions(?:_value)?\b(?!_by_conversion_date)", command
):
    from_match = re.search(r"\bFROM\s+(\w+)", command, re.IGNORECASE)
    if from_match and from_match.group(1) in _CONV_DATE_OK:
        hints.append(
            "Zamien metrics.conversions na metrics.conversions_by_conversion_date "
            "(lub uzyj engine.execute())"
        )

# ── Safety bypass ────────────────────────────────────────────────

if re.search(r"\ballow_remove\s*=\s*True", command):
    hints.append("allow_remove=True — potwierdz z uzytkownikiem")

if re.search(r"\ballow_over_budget\s*=\s*True", command):
    hints.append("allow_over_budget=True — potwierdz z uzytkownikiem")

# ── Bledne entity ────────────────────────────────────────────────

_VALID_ENTITIES = {
    "campaigns", "adgroups", "keywords", "search_terms", "ads",
    "ad_texts", "pmax_assets", "pmax_search_terms",
    "shopping_performance", "geo_performance",
    "user_locations", "location_targeting", "proximity", "geo_settings",
    "change_history",
}
m = re.search(r"engine\.execute\(\s*entity\s*=\s*['\"](\w+)['\"]", command)
if m and m.group(1) not in _VALID_ENTITIES:
    hints.append(
        f"Encja '{m.group(1)}' nie istnieje — "
        f"dostepne: {', '.join(sorted(_VALID_ENTITIES))}"
    )

# ── Bledne nazwy pol ─────────────────────────────────────────────

_ENGINE_FIELD_FIXES = {
    "budget_amount":    "budget",
    "conversions_value": "conv_value",
    "conversion_value": "conv_value",
    "conversion_rate":  "conv_rate",
    "average_cpc":      "avg_cpc",
}
if "engine.execute(" in command:
    for wrong, correct in _ENGINE_FIELD_FIXES.items():
        if re.search(rf"\b{wrong}\b", command):
            hints.append(f"Zamien '{wrong}' na '{correct}'")

# ── client.query() zamiast engine ────────────────────────────────

_ENGINE_RESOURCES = {
    "campaign", "ad_group", "keyword_view", "search_term_view",
    "ad_group_ad", "geographic_view", "user_location_view",
    "change_event", "campaign_search_term_insight",
    "shopping_performance_view",
}
if "client.query(" in command:
    from_match = re.search(r"\bFROM\s+(\w+)", command, re.IGNORECASE)
    if from_match and from_match.group(1) in _ENGINE_RESOURCES:
        hints.append(
            f"Lepiej: engine.execute() zamiast client.query() "
            f"(cache, agregacja, by_conversion_date)"
        )

# ── Reczne importy ───────────────────────────────────────────────

if re.search(
    r"from bdos\.core\.(client|registry|store) import", command
) and "from bdos import connect" not in command:
    hints.append("Lepiej: from bdos import connect; ctx = connect('alias')")

# ── client.get_type() protobuf ───────────────────────────────────

_NOT_ADS_TYPES = {"FieldMask", "Duration", "Timestamp", "Empty", "StringValue", "Int64Value"}
get_type_match = re.search(r"client\.get_type\(['\"](\w+)['\"]\)", command)
if get_type_match and get_type_match.group(1) in _NOT_ADS_TYPES:
    typ = get_type_match.group(1)
    blocks.append(f"'{typ}' to protobuf, nie Google Ads — importuj z google.protobuf")

# ── Keyword Planner ──────────────────────────────────────────────

if "list(response)" in command and "keyword" in command.lower():
    hints.append("Zamien list(response) na response._response.results (rate limit)")

# ── Alias guessing ───────────────────────────────────────────────

if re.search(r"\bconnect\(['\"][A-Z][^'\"]*[\s][^'\"]*['\"]", command):
    hints.append(
        "Sprawdz alias: Registry().aliases() -> potem connect('alias')"
    )

# ── Windows encoding ─────────────────────────────────────────────

if "sys.stdout.reconfigure" not in command and "from bdos import connect" not in command:
    if ("from bdos" in command or "import bdos" in command) and "print(" in command:
        hints.append("Dodaj sys.stdout.reconfigure(encoding='utf-8') na poczatku")

# ── Output ───────────────────────────────────────────────────────

if blocks:
    items = blocks + hints
    reason = "BDOS guard: " + " | ".join(items)
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))
    sys.exit(0)

if hints:
    details = "\n".join(f"  -> {h}" for h in hints)
    print(f"BDOS hint: {details}", file=sys.stderr)

sys.exit(0)
