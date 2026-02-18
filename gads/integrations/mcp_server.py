"""MCP Server — 3 narzędzia dla Claude Code."""

import json
import sys
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from gads.core.formatter import Formatter
from gads.core.registry import Registry
from gads.core.store import Store

server = Server("gads")
formatter = Formatter()


def _get_engine(alias: str):
    """Inicjalizuje engine dla konta."""
    from gads.core.client import AdsClient
    from gads.engine.query_engine import QueryEngine

    registry = Registry()
    store = Store()
    account = registry.get(alias)
    client = AdsClient(account=account, credentials=registry.credentials, store=store)
    engine = QueryEngine(client=client, store=store)
    return registry, store, account, client, engine


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="gads",
            description=(
                "Google Ads — zapytania i diagnostyka. "
                "account: alias konta lub 'all'. "
                "action: query, diagnose, compare, accounts, status, log. "
                "params: zależne od action."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "account": {"type": "string", "description": "Alias konta lub 'all'"},
                    "action": {
                        "type": "string",
                        "enum": ["query", "diagnose", "compare", "accounts", "status", "log"],
                    },
                    "params": {
                        "type": "object",
                        "description": "Parametry akcji",
                        "default": {},
                    },
                },
                "required": ["account", "action"],
            },
        ),
        Tool(
            name="gads_op",
            description=(
                "Google Ads — zmiany w koncie. Domyślnie podgląd (dry-run). "
                "operation: budget, pause, enable, add-negatives, set-bid. "
                "confirm=true żeby wykonać."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "account": {"type": "string"},
                    "operation": {
                        "type": "string",
                        "enum": ["budget", "pause", "enable", "add-negatives", "set-bid"],
                    },
                    "params": {"type": "object", "default": {}},
                    "confirm": {"type": "boolean", "default": False},
                },
                "required": ["account", "operation", "params"],
            },
        ),
        Tool(
            name="gads_sql",
            description=(
                "SQL na lokalnej bazie GADS (cache, snapshoty, logi). "
                "Tabele: query_cache, metric_snapshots, op_log. Max 50 wierszy."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Zapytanie SQL"},
                },
                "required": ["query"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    try:
        if name == "gads":
            result = _handle_gads(arguments)
        elif name == "gads_op":
            result = _handle_gads_op(arguments)
        elif name == "gads_sql":
            result = _handle_gads_sql(arguments)
        else:
            result = f"Nieznane narzędzie: {name}"
    except Exception as e:
        result = f"Błąd: {e}"

    return [TextContent(type="text", text=result)]


def _handle_gads(args: dict) -> str:
    account = args.get("account", "")
    action = args.get("action", "")
    params = args.get("params", {})

    if action == "accounts":
        registry = Registry()
        accs = registry.all()
        if not accs:
            return "Brak kont. Użyj: gads init <alias>"
        lines = []
        for a in accs:
            lines.append(f"{a.alias}  {a.name}  ({a.id})  {a.currency}  reguł: {len(a.rules)}")
        return "\n".join(lines)

    if action == "log":
        store = Store()
        registry = Registry()
        account_id = registry.get(account).id if account != "all" else None
        entries = store.log_list(account_id=account_id, limit=params.get("limit", 10))
        lines = []
        for e in entries:
            lines.append(f"#{e['id']} {e['created_at']} [{e['action']}] {e['detail'][:60]}")
        return "\n".join(lines) or "Brak operacji."

    if account == "all":
        registry = Registry()
        store = Store()
        results = []
        for acc in registry.all():
            try:
                text = _handle_gads({"account": acc.alias, "action": action, "params": params})
                results.append(f"═══ {acc.name} ═══\n{text}")
            except Exception as e:
                results.append(f"═══ {acc.name} ═══\nBłąd: {e}")
        return "\n\n".join(results)

    registry, store, acc, client, engine = _get_engine(account)

    if action == "query":
        result = engine.execute(
            entity=params.get("entity", "campaigns"),
            metrics=params.get("metrics"),
            filters=params.get("filters"),
            segment_by=params.get("segment"),
            sort=params.get("sort"),
            limit=params.get("limit"),
            days=params.get("days", 30),
        )
        return formatter.query_for_mcp(result)

    if action == "diagnose":
        from gads.engine.rule_engine import RuleEngine
        rule_engine = RuleEngine(engine=engine, store=store)
        report = rule_engine.run(acc, days=params.get("days"))
        return formatter.diagnostic_for_mcp(report)

    if action == "compare":
        period = params.get("period", "week")
        days = 7 if period == "week" else 30

        from datetime import datetime, timedelta
        current = engine.execute(entity="campaigns",
                                 metrics=["cost", "conversions", "conv_value", "cpa"],
                                 days=days)
        end = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        start = (datetime.now() - timedelta(days=days * 2)).strftime("%Y-%m-%d")
        prev = engine.execute(entity="campaigns",
                              metrics=["cost", "conversions", "conv_value", "cpa"],
                              date_from=start, date_to=end)

        cur_agg = _agg(current.data)
        prev_agg = _agg(prev.data)
        return formatter.compare_for_mcp(acc.name, cur_agg, prev_agg,
                                          f"ten {period} vs poprzedni")

    if action == "status":
        entries = store.log_list(account_id=acc.id, limit=5)
        cache = store.cache_stats()
        lines = [f"Konto: {acc.name} ({acc.id})", f"Cache: {cache['entries']} wpisów",
                 "Ostatnie operacje:"]
        for e in entries:
            lines.append(f"  #{e['id']} [{e['action']}] {e['detail'][:50]}")
        return "\n".join(lines)

    return f"Nieznana akcja: {action}"


def _handle_gads_op(args: dict) -> str:
    account = args.get("account", "")
    operation = args.get("operation", "")
    params = args.get("params", {})
    confirm = args.get("confirm", False)

    from gads.engine.operator import Operator
    registry, store, acc, client, engine = _get_engine(account)
    op = Operator(client=client, engine=engine, store=store)

    if operation == "budget":
        result = op.set_budget(params["campaign"], params["amount"], confirm=confirm)
    elif operation == "pause":
        result = op.pause(params.get("entity_type", "campaign"), params["name"], confirm=confirm)
    elif operation == "enable":
        result = op.enable(params.get("entity_type", "campaign"), params["name"], confirm=confirm)
    elif operation == "add-negatives":
        result = op.add_negatives(params["keywords"], params.get("level", "account"),
                                   params.get("campaign"), confirm=confirm)
    elif operation == "set-bid":
        result = op.set_bid(params["keyword"], params["adgroup"],
                             params["bid"], confirm=confirm)
    else:
        return f"Nieznana operacja: {operation}"

    return formatter.op_for_mcp(result)


def _handle_gads_sql(args: dict) -> str:
    store = Store()
    rows = store.sql(args.get("query", ""))
    if not rows:
        return "Brak wyników."
    lines = []
    for row in rows:
        lines.append("  ".join(f"{k}={v}" for k, v in row.items()))
    return "\n".join(lines)


def _agg(data: list[dict]) -> dict:
    agg: dict = {}
    for row in data:
        for k in ["cost", "conversions", "conv_value", "clicks", "impressions"]:
            if k in row and isinstance(row[k], (int, float)):
                agg[k] = agg.get(k, 0) + row[k]
    if agg.get("conversions", 0) > 0:
        agg["cpa"] = round(agg.get("cost", 0) / agg["conversions"], 2)
    if agg.get("cost", 0) > 0:
        agg["roas"] = round(agg.get("conv_value", 0) / agg["cost"], 2)
    return agg


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
