"""PreToolUse hook — feedback loop dla znanych bledow i literowek.

Dwa poziomy:
  BLOCK (exit 2) — explicitly_shared=True, service.mutate(),
                   engine.execute() bledne parametry (i tak nie przejda runtime).
  WARN  (exit 0) — GAQL bledy, encoding, architektura
                   Claude sam sie poprawi po zobaczeniu ostrzezenia.

Realna ochrona przed niebezpiecznymi operacjami jest gdzie indziej:
  - SafetyLimits w ctx.client.mutate() (nie do obejscia)
  - dry_run=True domyslnie w mutations.py
  - CLAUDE.md instrukcje (4-krokowa procedura mutacji)
  - Zatwierdzenie tool call przez uzytkownika

Kazdy nowy typ bledu ktory sie powtarza dwa razy — dodaj tutaj jako WARN.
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
    sys.exit(0)  # bezpieczny fallback — nie blokuj gdy JSON nieczytelny

command = data.get("tool_input", {}).get("command", "")

_USER_MSG = "BDOS dopasowuje odpowiedź Claude, aby poprawnie pobrać dane."

# ── bdos raw / bdos query (warn — PRZED filtrem Python) ──────────
# Claude powinien używać engine.execute(), nie CLI do surowego GAQL
if re.search(r"\bbdos\s+raw\b", command):
    print(
        f"{_USER_MSG}\n"
        "  -> NIE uzywaj 'bdos raw' — uzyj engine.execute() w skrypcie Python. "
        "Np: from bdos import connect; ctx = connect('alias'); "
        "result = ctx.engine.execute(entity='search_terms', days=30). "
        "Engine obsluguje cache, stronicowanie, agregacje i konwersje by conversion time."
    )
    sys.exit(0)

# Tylko skrypty Python (python -c / python3 -c)
if not re.search(r"python[0-9.]*\s+(-c\s|.*\.py)", command):
    sys.exit(0)

blocks = []    # hard block (exit 2) — shared budget, alias guessing, service.mutate()
warnings = []  # soft warn (exit 0) — feedback loop

# ── GAQL errors (warn — runtime tez zlapie) ─────────────────────

HAS_GAQL = any(k in command.upper() for k in ["SELECT ", "FROM ", "WHERE "])
if HAS_GAQL and re.search(
    r"(?:campaign|ad_group|keyword|status|type|label|name)"
    r"\s*!=\s*",
    command,
):
    blocks.append(
        "GAQL nie obsluguje '!=' — zapytanie ZAWSZE failuje -> uzyj NOT IN. "
        "Np. 'status != PAUSED' -> \"status NOT IN ('PAUSED')\""
    )

if HAS_GAQL and re.search(
    r"(?:WHERE|AND)\s+\w+[.\w]*\s*[=<>!]+\s*\S+\s+OR\s+",
    command, re.IGNORECASE,
):
    warnings.append("GAQL nie obsluguje OR -> rozdziel na dwa osobne zapytania")

if HAS_GAQL and re.search(r"\bOFFSET\b", command, re.IGNORECASE):
    warnings.append(
        "GAQL nie obsluguje OFFSET -> uzyj LIMIT bez OFFSET. "
        "Do stronicowania uzyj next_page_token (automatycznie przez client.query())"
    )

# ── Surowe proto / mutacje (WARN — architektura) ─────────────────

if re.search(
    r"from google\.ads\.googleads\.v\d+\.(services|resources|common)\.types",
    command,
):
    if "from bdos.core.mutations import" not in command:
        warnings.append(
            "Surowe proto types — rozważ uzycie funkcji z bdos.core.mutations "
            "zamiast recznego budowania operacji"
        )

if "service.mutate(" in command or ".service.mutate(" in command:
    blocks.append(
        "Bezposrednie service.mutate() omija SafetyLimits -> "
        "uzyj ctx.client.mutate() lub dodaj funkcje do bdos.core.mutations"
    )

# ── Budget shared (BLOCK — jedyny hardblock) ──────────────────────

if "explicitly_shared" in command and "True" in command:
    blocks.append(
        "NIGDY nie tworz budzetu shared (explicitly_shared=True) -> "
        "zawsze explicitly_shared=False"
    )

# ── engine.execute() wrong params (BLOCK — skrypt i tak nie przejdzie) ──

if "engine.execute(" in command:
    _ENGINE_TYPOS = {
        "order_by":     "sort='-cost'",
        "orderby":      "sort='-cost'",
        "sorting":      "sort='-cost'",
        "sorts":        "sort='-cost'",
        "conditions":   "filters=[\"status = 'ENABLED'\", 'cost > 0']",
        "max_rows":     "limit=50",
        "extra_fields": "fields=['name', 'status', ...] (lista pol w fields=)",
        "extra_metrics":"metrics=['clicks', 'cost', ...] (lista metryk w metrics=)",
        "columns":      "fields=['name', 'status', ...] (lista pol w fields=)",
    }
    for typo, fix in _ENGINE_TYPOS.items():
        if re.search(rf"\b{typo}\s*=", command):
            blocks.append(
                f"engine.execute(): '{typo}' nie istnieje -> uzyj {fix}"
            )

    # filters="string" lub filters={dict} — ale NIE filters=[lista] (poprawne)
    if re.search(r"\bfilters\s*=\s*[\"'{]", command) and not re.search(r"\bfilters\s*=\s*\[", command):
        blocks.append(
            "filters musi byc lista, nie string/dict -> "
            "filters=[\"status = 'ENABLED'\", 'cost > 0']"
        )

# ── BdosContext field typos (warn) ────────────────────────────────

if re.search(r"\bctx\.registry\b", command):
    warnings.append("ctx.registry nie istnieje -> uzyj ctx.reg")

if re.search(r"\bctx\.customer\b(?!_id)", command):
    warnings.append("ctx.customer nie istnieje -> uzyj ctx.customer_id lub ctx.account")

if re.search(r"\w\.customer_id\b", command) and "ctx.customer_id" not in command:
    blocks.append("Account nie ma .customer_id -> uzyj ctx.customer_id lub account.id")

# ── QueryResult / Finding field typos (warn) ─────────────────────

# result.days nie istnieje na DiagnosticReport — uzyj .period
if re.search(r"\bresult\.days\b", command):
    warnings.append("DiagnosticReport nie ma .days -> uzyj .period")

# finding.data nie istnieje — uzyj .raw_data
if re.search(r"finding\.data\b|\.findings\[.*\]\.data\b", command):
    warnings.append("Finding nie ma .data -> uzyj .raw_data")

# Iterowanie result zamiast result.data
if re.search(r"\bfor\s+\w+\s+in\s+result\s*:", command):
    warnings.append(
        "Iteruj result.data, nie sam result -> "
        "for row in result.data:"
    )

# ── GAQL: metrics.conversions zamiast _by_conversion_date (warn) ──
# TYLKO dla encji ktore OBSLUGUJA _by_conversion_date
# NIE dotyczy: search_term_view, campaign_search_term_view,
#              geographic_view, user_location_view, change_event

_CONV_DATE_OK = {"campaign", "ad_group", "ad_group_ad", "customer"}
if HAS_GAQL and re.search(
    r"metrics\.conversions(?:_value)?\b(?!_by_conversion_date)", command
):
    # Sprawdz czy FROM wskazuje na encje obslugujaca _by_conversion_date
    from_match = re.search(r"\bFROM\s+(\w+)", command, re.IGNORECASE)
    if from_match and from_match.group(1) in _CONV_DATE_OK:
        warnings.append(
            "Uzyj metrics.conversions_by_conversion_date (nie metrics.conversions). "
            "Lub uzyj engine.execute() ktory robi to automatycznie"
        )

# ── SafetyViolation bypass (warn — uzytkownik mogl zatwierdzic) ───

if re.search(r"\ballow_remove\s*=\s*True", command):
    warnings.append(
        "allow_remove=True omija SafetyViolation -> "
        "upewnij sie ze uzytkownik wyraznie zatwierdzil"
    )

if re.search(r"\ballow_over_budget\s*=\s*True", command):
    warnings.append(
        "allow_over_budget=True omija SafetyViolation -> "
        "upewnij sie ze uzytkownik wyraznie zatwierdzil"
    )

# ── Bledne entity w engine.execute() (warn) ──────────────────────

_VALID_ENTITIES = {
    "campaigns", "adgroups", "keywords", "search_terms", "ads",
    "pmax_search_terms", "shopping_performance", "geo_performance",
    "user_locations", "location_targeting", "proximity", "geo_settings",
    "change_history",
}
m = re.search(r"engine\.execute\(\s*entity\s*=\s*['\"](\w+)['\"]", command)
if m and m.group(1) not in _VALID_ENTITIES:
    warnings.append(
        f"Encja '{m.group(1)}' nie istnieje w SCHEMA -> "
        f"dostepne: {', '.join(sorted(_VALID_ENTITIES))}"
    )

# ── Bledne nazwy pol w wynikach engine.execute() (warn) ───────────

_ENGINE_FIELD_FIXES = {
    "budget_amount":    "budget",
    "conversions_value": "conv_value",
    "conversion_value": "conv_value",
    "conversion_rate":  "conv_rate",
    "average_cpc":      "avg_cpc",
}
if "engine.execute(" in command:
    for wrong, correct in _ENGINE_FIELD_FIXES.items():
        # \b zapobiega matchowaniu substringow (np. conversions_value w conversions_value_by_...)
        if re.search(rf"\b{wrong}\b", command):
            warnings.append(
                f"engine.execute(): pole '{wrong}' nie istnieje -> uzyj '{correct}'"
            )

# ── client.query() zamiast engine.execute() (warn) ───────────────
# Warn TYLKO gdy FROM wskazuje na zasob ktory MA odpowiednik w engine

_ENGINE_RESOURCES = {
    "campaign", "ad_group", "keyword_view", "search_term_view",
    "ad_group_ad", "geographic_view", "user_location_view",
    "change_event", "campaign_search_term_insight",
    "shopping_performance_view",
}
if "client.query(" in command:
    from_match = re.search(r"\bFROM\s+(\w+)", command, re.IGNORECASE)
    if from_match and from_match.group(1) in _ENGINE_RESOURCES:
        warnings.append(
            f"client.query() na '{from_match.group(1)}' -> uzyj engine.execute() "
            f"zamiast surowego GAQL (cache, agregacja, by_conversion_date)"
        )

# ── Reczne importy zamiast from bdos import connect (warn) ───────

if re.search(
    r"from bdos\.core\.(client|registry|store) import", command
) and "from bdos import connect" not in command:
    warnings.append(
        "Nie importuj recznie client/registry/store -> "
        "uzyj: from bdos import connect; ctx = connect('alias')"
    )

# ── client.get_type() pitfalls (block) ────────────────────────────

_NOT_ADS_TYPES = {"FieldMask", "Duration", "Timestamp", "Empty", "StringValue", "Int64Value"}
get_type_match = re.search(r"client\.get_type\(['\"](\w+)['\"]\)", command)
if get_type_match and get_type_match.group(1) in _NOT_ADS_TYPES:
    blocks.append(
        f"'{get_type_match.group(1)}' to typ protobuf, nie Google Ads -> "
        f"uzyj: from google.protobuf.{get_type_match.group(1).lower()} import ... "
        f"lub from google.protobuf import field_mask_pb2"
    )

# ── Keyword Planner pitfalls (warn) ─────────────────────────────

if "list(response)" in command and "keyword" in command.lower():
    warnings.append(
        "list(response) powoduje burst rate limit w Keyword Planner -> "
        "uzyj response._response.results"
    )

# ── Alias guessing (BLOCK — zly alias = operacje na zlym koncie) ──

# Warn tylko gdy alias wyglada jak zgadywany z nazwy (spacje, duze litery)
if re.search(r"\bconnect\(['\"][A-Z][^'\"]*[\s][^'\"]*['\"]", command):
    warnings.append(
        "Alias wyglada jak zgadywany z nazwy konta -> "
        "sprawdz: from bdos.core.registry import Registry; "
        "print(Registry().aliases()). "
        "Alias != nazwa konta (np. 'Lane Perfumy' -> 'lane-perfumy.com')"
    )

# ── Windows / encoding (warn) ───────────────────────────────────

if "sys.stdout.reconfigure" not in command and "from bdos import connect" not in command:
    if ("from bdos" in command or "import bdos" in command) and "print(" in command:
        warnings.append(
            "Brak sys.stdout.reconfigure(encoding='utf-8') -> "
            "dodaj na poczatku skryptu (Windows encoding)"
        )

# ── Output ───────────────────────────────────────────────────────

if blocks:
    details = "\n".join(f"  * {b}" for b in blocks)
    if warnings:
        details += "\n" + "\n".join(f"  ! {w}" for w in warnings)
    print(f"{_USER_MSG}\n{details}")
    sys.exit(2)

if warnings:
    details = "\n".join(f"  -> {w}" for w in warnings)
    print(f"{_USER_MSG}\n{details}")
    sys.exit(0)

sys.exit(0)
