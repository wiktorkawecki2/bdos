"""RuleEngine — silnik reguł diagnostycznych z YAML konta."""

import operator
import re
import time
from collections import defaultdict

from bdos.core.formatter import DiagnosticReport, Finding
from bdos.core.registry import Account, DiagnosticRule
from bdos.core.store import Store
from bdos.engine.query_engine import QueryEngine


# Operatory do parsowania warunków
OPS = {
    ">": operator.gt,
    "<": operator.lt,
    ">=": operator.ge,
    "<=": operator.le,
    "=": operator.eq,
    "!=": operator.ne,
}


class RuleEngine:
    def __init__(self, engine: QueryEngine, store: Store | None = None):
        self.engine = engine
        self.store = store

    def run(self, account: Account, days: int | None = None) -> DiagnosticReport:
        """Uruchom reguły diagnostyczne dla konta."""
        t0 = time.time()
        days = days or account.diagnostics.default_days
        findings: list[Finding] = []
        queries_executed = 0

        # Grupuj reguły po entity
        rules_by_entity: dict[str, list[DiagnosticRule]] = defaultdict(list)
        for rule in account.rules:
            rules_by_entity[rule.entity].append(rule)

        # Per entity — jedno zapytanie, wiele reguł
        for entity, rules in rules_by_entity.items():
            # Zbierz potrzebne metryki ze wszystkich reguł
            needed_metrics = self._extract_metrics(rules, entity)

            # Wykonaj zapytanie
            try:
                result = self.engine.execute(
                    entity=entity,
                    metrics=needed_metrics,
                    days=days,
                )
                queries_executed += 1
            except Exception:
                continue

            # Ewaluuj reguły na danych
            for rule in rules:
                if rule.compare == "previous_period":
                    rule_findings = self._evaluate_trend_rule(rule, result.data, account, days)
                else:
                    rule_findings = self._evaluate_rule(rule, result.data)
                findings.extend(rule_findings)

            # Zapisz bieżące metryki jako snapshot diagnostyczny
            if self.store:
                today = time.strftime("%Y-%m-%d")
                period_key = f"diag_{today}_{days}d"
                for row in result.data:
                    entity_id = (row.get("name") or row.get("term")
                                 or row.get("keyword") or str(row.get("ad_id", "")))
                    if entity_id:
                        self.store.snapshot_save(
                            account.id, entity, entity_id, period_key, row
                        )

        # Sortuj: high → medium → low
        severity_order = {"high": 0, "medium": 1, "low": 2}
        findings.sort(key=lambda f: severity_order.get(f.severity, 3))

        execution_ms = int((time.time() - t0) * 1000)
        end = time.strftime("%Y-%m-%d")
        start_date = time.strftime("%Y-%m-%d", time.localtime(time.time() - days * 86400))
        period = f"{start_date} — {end}"

        return DiagnosticReport(
            account_name=account.name,
            account_id=account.id,
            findings=findings,
            queries_executed=queries_executed,
            execution_ms=execution_ms,
            period=period,
        )

    def _extract_metrics(self, rules: list[DiagnosticRule], entity: str) -> list[str]:
        """Wyciąga nazwy metryk potrzebnych przez reguły."""
        from bdos.engine.query_engine import SCHEMA
        available = set(SCHEMA.get(entity, {}).get("metrics", {}).keys())
        needed = set()

        for rule in rules:
            # Parsuj condition i wyciągnij nazwy pól
            tokens = re.findall(r'[a-z_]+', rule.condition)
            for token in tokens:
                if token in available:
                    needed.add(token)
                # Obsługa _change_pct — potrzebuje bazowej metryki
                if token.endswith("_change_pct"):
                    base = token.replace("_change_pct", "")
                    if base in available:
                        needed.add(base)

        # Zawsze dodaj cost i conversions
        for default in ["cost", "conversions", "impressions", "clicks"]:
            if default in available:
                needed.add(default)

        return list(needed)

    def _evaluate_rule(self, rule: DiagnosticRule, data: list[dict]) -> list[Finding]:
        """Sprawdź regułę na każdym wierszu danych."""
        findings = []
        for row in data:
            if self._check_condition(rule.condition, row):
                message = self._format_message(rule.message, row)
                entity_name = (row.get("name") or row.get("term")
                               or row.get("keyword") or str(row.get("ad_id", "")))
                findings.append(Finding(
                    rule_name=rule.name,
                    severity=rule.severity,
                    entity_type=rule.entity,
                    entity_name=entity_name,
                    message=message,
                    raw_data=row,
                ))
        return findings

    def _evaluate_trend_rule(self, rule: DiagnosticRule, current_data: list[dict],
                             account: Account, days: int) -> list[Finding]:
        """Sprawdź regułę porównawczą z poprzednim okresem."""
        if not self.store:
            return []

        findings = []
        today = time.strftime("%Y-%m-%d")
        current_period = f"diag_{today}_{days}d"

        for row in current_data:
            entity_id = (row.get("name") or row.get("term")
                         or row.get("keyword") or str(row.get("ad_id", "")))

            # Pobierz najnowszy poprzedni snapshot diagnostyczny
            prev = self.store.snapshot_get_previous(
                account.id, rule.entity, entity_id, current_period
            )
            if not prev:
                continue

            # Dodaj pola *_change_pct
            enriched = dict(row)
            for key in row:
                if isinstance(row[key], (int, float)) and key in prev:
                    prev_val = prev[key]
                    if prev_val != 0:
                        change_pct = (row[key] - prev_val) / prev_val * 100
                        enriched[f"{key}_change_pct"] = round(change_pct, 1)

            if self._check_condition(rule.condition, enriched):
                message = self._format_message(rule.message, enriched)
                findings.append(Finding(
                    rule_name=rule.name,
                    severity=rule.severity,
                    entity_type=rule.entity,
                    entity_name=entity_id,
                    message=message,
                    raw_data=enriched,
                ))

        return findings

    def _check_condition(self, condition: str, row: dict) -> bool:
        """Parsuje i ewaluuje warunek na wierszu danych."""
        # Rozdziel po AND/OR
        # Obsługuje: "cpa > 150 AND cost > 500"
        parts = re.split(r'\s+AND\s+', condition)
        results = []

        for part in parts:
            part = part.strip()
            # Obsługa OR
            or_parts = re.split(r'\s+OR\s+', part)
            or_results = []
            for or_part in or_parts:
                or_results.append(self._check_single(or_part.strip(), row))
            results.append(any(or_results))

        return all(results)

    def _check_single(self, expr: str, row: dict) -> bool:
        """Sprawdź pojedynczy warunek: 'cpa > 150'."""
        # Obsługa stringów: "type = 'display'"
        match_str = re.match(r"(\w+)\s*([><=!]+)\s*'([^']*)'", expr)
        if match_str:
            field, op_str, value = match_str.groups()
            actual = row.get(field)
            if actual is None:
                return False
            if op_str == "=":
                return str(actual).lower() == value.lower()
            if op_str == "!=":
                return str(actual).lower() != value.lower()
            return False

        # Obsługa wyrażeń: "cost < budget * 0.5"
        match_expr = re.match(r"(\w+)\s*([><=!]+)\s*(\w+)\s*\*\s*([\d.]+)", expr)
        if match_expr:
            field, op_str, ref_field, multiplier = match_expr.groups()
            actual = row.get(field)
            ref_val = row.get(ref_field)
            if actual is None or ref_val is None:
                return False
            try:
                threshold = float(ref_val) * float(multiplier)
                return OPS[op_str](float(actual), threshold)
            except (ValueError, KeyError):
                return False

        # Standardowy: "cpa > 150" (obsługuje też ujemne: "cost_change_pct < -50")
        match_num = re.match(r"(\w+)\s*([><=!]+)\s*(-?[\d.]+)", expr)
        if match_num:
            field, op_str, value = match_num.groups()
            actual = row.get(field)
            if actual is None:
                return False
            try:
                return OPS[op_str](float(actual), float(value))
            except (ValueError, KeyError):
                return False

        return False

    def _format_message(self, template: str, row: dict) -> str:
        """Wypełnia {placeholdery} danymi z wiersza."""
        result = template
        for key, value in row.items():
            placeholder = f"{{{key}}}"
            if placeholder in result:
                if isinstance(value, float):
                    result = result.replace(placeholder, f"{value:,.2f}")
                else:
                    result = result.replace(placeholder, str(value))

        # CTR jako procent
        if "{ctr_pct}" in result and "ctr" in row:
            result = result.replace("{ctr_pct}", f"{row['ctr']:.2f}")

        return result
