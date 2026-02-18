"""Formatter — dane → tekst (max 30 linii dla MCP, z kolorami dla CLI)."""

from dataclasses import dataclass
from typing import Any


@dataclass
class QueryResult:
    data: list[dict]
    gaql: str
    row_count: int
    from_cache: bool
    execution_ms: int
    account_id: str
    date_range: tuple[str, str]


@dataclass
class Finding:
    rule_name: str
    severity: str
    entity_type: str
    entity_name: str
    message: str
    raw_data: dict


@dataclass
class DiagnosticReport:
    account_name: str
    account_id: str
    findings: list[Finding]
    queries_executed: int
    execution_ms: int
    period: str

    @property
    def high(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "high"]

    @property
    def medium(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "medium"]

    @property
    def low(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "low"]


@dataclass
class OpResult:
    executed: bool
    preview: str
    before: dict | None = None
    after: dict | None = None
    operation_id: int | None = None
    error: str | None = None


class Formatter:
    """Formatuje wyniki do tekstu."""

    SEVERITY_ICONS = {"high": "🔴", "medium": "🟡", "low": "🟢"}

    def query_for_mcp(self, result: QueryResult, max_rows: int = 15) -> str:
        """Krótki wynik zapytania dla Claude (max ~30 linii)."""
        lines = []
        lines.append(f"Konto: {result.account_id} | {result.row_count} wierszy | "
                      f"{'cache' if result.from_cache else 'API'} | {result.execution_ms}ms")
        lines.append("")

        if not result.data:
            lines.append("Brak danych.")
            return "\n".join(lines)

        # Nagłówki z pierwszego wiersza
        keys = list(result.data[0].keys())
        display_keys = keys[:8]  # max 8 kolumn

        # Dane
        for row in result.data[:max_rows]:
            parts = []
            for k in display_keys:
                v = row.get(k)
                if isinstance(v, float):
                    v = f"{v:,.2f}"
                parts.append(f"{k}={v}")
            lines.append("  ".join(parts))

        if result.row_count > max_rows:
            lines.append(f"... i {result.row_count - max_rows} więcej")

        return "\n".join(lines)

    def query_for_cli(self, result: QueryResult) -> str:
        """Wynik zapytania dla terminala (z tabelą)."""
        if not result.data:
            return "Brak danych."

        keys = list(result.data[0].keys())
        display_keys = keys[:10]

        # Oblicz szerokości kolumn
        widths = {k: len(k) for k in display_keys}
        for row in result.data[:30]:
            for k in display_keys:
                v = self._format_value(row.get(k))
                widths[k] = max(widths[k], len(v))

        # Header
        header = " | ".join(k.ljust(widths[k]) for k in display_keys)
        sep = "-+-".join("-" * widths[k] for k in display_keys)
        lines = [header, sep]

        # Rows
        for row in result.data[:30]:
            line = " | ".join(
                self._format_value(row.get(k)).ljust(widths[k])
                for k in display_keys
            )
            lines.append(line)

        if result.row_count > 30:
            lines.append(f"... i {result.row_count - 30} więcej")

        info = (f"\n{result.row_count} wierszy | "
                f"{'cache' if result.from_cache else 'API'} | {result.execution_ms}ms")
        lines.append(info)
        return "\n".join(lines)

    def diagnostic_for_mcp(self, report: DiagnosticReport, max_findings: int = 10) -> str:
        """Diagnostyka dla Claude (max ~30 linii)."""
        lines = []
        lines.append(f"Diagnostyka: {report.account_name} ({report.period})")
        lines.append(f"Zapytań: {report.queries_executed} | {report.execution_ms}ms")
        lines.append("")

        if not report.findings:
            lines.append("✅ Brak problemów wg zdefiniowanych reguł.")
            return "\n".join(lines)

        counts = f"{len(report.high)} high, {len(report.medium)} medium, {len(report.low)} low"
        lines.append(f"Znaleziono: {len(report.findings)} problemów ({counts})")
        lines.append("")

        for f in report.findings[:max_findings]:
            icon = self.SEVERITY_ICONS.get(f.severity, "⚪")
            lines.append(f"{icon} {f.severity.upper()}: {f.message}")

        if len(report.findings) > max_findings:
            lines.append(f"... i {len(report.findings) - max_findings} więcej")

        return "\n".join(lines)

    def diagnostic_for_cli(self, report: DiagnosticReport) -> str:
        """Diagnostyka dla terminala."""
        return self.diagnostic_for_mcp(report, max_findings=30)

    def op_for_mcp(self, result: OpResult) -> str:
        """Wynik operacji dla Claude."""
        if result.error:
            return f"❌ Błąd: {result.error}"
        if not result.executed:
            return f"PODGLĄD: {result.preview}\nPotwierdź z confirm=True"
        return f"✓ {result.preview}"

    def op_for_cli(self, result: OpResult) -> str:
        """Wynik operacji dla terminala."""
        return self.op_for_mcp(result)

    def compare_for_mcp(self, account_name: str, current: dict, previous: dict,
                        period: str) -> str:
        """Porównanie okresów dla Claude."""
        lines = [f"{account_name} — {period}:", ""]

        for key in current:
            if key in previous and isinstance(current[key], (int, float)):
                cur = current[key]
                prev = previous[key]
                if prev != 0:
                    change_pct = (cur - prev) / prev * 100
                    arrow = "▲" if change_pct > 0 else "▼" if change_pct < 0 else "="
                    lines.append(
                        f"  {key}: {self._format_value(cur)} "
                        f"{arrow} {change_pct:+.1f}% (było: {self._format_value(prev)})"
                    )
                else:
                    lines.append(f"  {key}: {self._format_value(cur)} (brak danych porównawczych)")

        return "\n".join(lines)

    def _format_value(self, v: Any) -> str:
        if v is None:
            return "-"
        if isinstance(v, float):
            return f"{v:,.2f}"
        if isinstance(v, int):
            return f"{v:,}"
        return str(v)
