"""Testy pre_tool_guard — kazda regula, warianty Windows i Mac."""
import json
import subprocess
import sys
from pathlib import Path

PYTHON = sys.executable
GUARD = [PYTHON, "-m", "bdos.pre_tool_guard"]

# ── Helpers ──────────────────────────────────────────────────────────

def run_guard(command: str) -> tuple[int, str, str, str]:
    """Run pre_tool_guard. Returns (exit_code, stdout, stderr, deny_reason)."""
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
    r = subprocess.run(GUARD, input=payload, capture_output=True, text=True)
    deny_reason = ""
    if r.stdout.strip():
        try:
            out = json.loads(r.stdout)
            deny_reason = out.get("hookSpecificOutput", {}).get("permissionDecisionReason", "")
        except json.JSONDecodeError:
            pass
    return r.returncode, r.stdout.strip(), r.stderr.strip(), deny_reason

def wrap_win(code: str) -> str:
    r"""Wrap Python code as Windows-style: 'python.exe" -c "...\n..."'"""
    escaped = code.replace("\n", "\\n")
    return f'"C:\\Users\\PC\\Python312\\python.exe" -c "{escaped}"'

def wrap_mac(code: str) -> str:
    """Wrap Python code as Mac-style: python3.12 -c '...'"""
    escaped = code.replace("\n", "\\n")
    return f"python3.12 -c \"{escaped}\""

PASS = 0
FAIL = 0

def expect_block(name: str, code: str, fragment: str):
    """Expect deny JSON on stdout with fragment in reason. Skrypt zablokowany."""
    global PASS, FAIL
    for label, cmd in [("win", wrap_win(code)), ("mac", wrap_mac(code))]:
        ec, stdout, stderr, reason = run_guard(cmd)
        ok = ec == 0 and "deny" in stdout and fragment.lower() in reason.lower()
        status = "PASS" if ok else "FAIL"
        if ok:
            PASS += 1
        else:
            FAIL += 1
            print(f"  {status} [{label}] {name}: exit={ec}, reason={reason!r}, stderr={stderr!r}")
            continue
        print(f"  {status} [{label}] {name}")

def expect_hint(name: str, code: str, fragment: str):
    """Expect exit 0 + fragment on stderr (non-blocking). Skrypt się uruchamia."""
    global PASS, FAIL
    for label, cmd in [("win", wrap_win(code)), ("mac", wrap_mac(code))]:
        ec, stdout, stderr, reason = run_guard(cmd)
        ok = ec == 0 and stdout == "" and fragment.lower() in stderr.lower()
        status = "PASS" if ok else "FAIL"
        if ok:
            PASS += 1
        else:
            FAIL += 1
            print(f"  {status} [{label}] {name}: exit={ec}, stdout={stdout!r}, stderr={stderr!r}")
            continue
        print(f"  {status} [{label}] {name}")

def expect_pass(name: str, code: str):
    """Expect exit 0, no stdout, no stderr. Cisza = OK."""
    global PASS, FAIL
    for label, cmd in [("win", wrap_win(code)), ("mac", wrap_mac(code))]:
        ec, stdout, stderr, reason = run_guard(cmd)
        ok = ec == 0 and stdout == "" and stderr == ""
        status = "PASS" if ok else "FAIL"
        if ok:
            PASS += 1
        else:
            FAIL += 1
            print(f"  {status} [{label}] {name}: exit={ec}, stdout={stdout!r}, stderr={stderr!r}")
            continue
        print(f"  {status} [{label}] {name}")

# ── Non-Python commands should be ignored ────────────────────────────
print("\n=== Non-Python (should pass through) ===")
for label, cmd in [("echo", "echo hello"), ("git", "git status"), ("ls", "ls -la")]:
    ec, stdout, stderr, reason = run_guard(cmd)
    ok = ec == 0 and stdout == "" and stderr == ""
    status = "PASS" if ok else "FAIL"
    if ok:
        PASS += 1
    else:
        FAIL += 1
    print(f"  {status} non-python: {label}")

# ── GAQL != ──────────────────────────────────────────────────────────
print("\n=== GAQL != (BLOCK) ===")
expect_block(
    "gaql_neq",
    "client.query(\"SELECT campaign.name FROM campaign WHERE campaign.status != 'ENABLED'\")",
    "!="
)

# ── GAQL OR ──────────────────────────────────────────────────────────
print("\n=== GAQL OR (HINT) ===")
expect_hint(
    "gaql_or",
    "client.query(\"SELECT campaign.name FROM campaign WHERE campaign.status = 'ENABLED' OR campaign.name = 'test'\")",
    "OR"
)

# ── GAQL OFFSET ──────────────────────────────────────────────────────
print("\n=== GAQL OFFSET (HINT) ===")
expect_hint(
    "gaql_offset",
    "client.query(\"SELECT campaign.name FROM campaign LIMIT 10 OFFSET 20\")",
    "OFFSET"
)

# ── service.mutate() ─────────────────────────────────────────────────
print("\n=== service.mutate (BLOCK) ===")
expect_block(
    "service_mutate",
    "campaign_service.mutate(customer_id, [op])",
    "ctx.client.mutate"
)

# ── explicitly_shared = True ─────────────────────────────────────────
print("\n=== shared budget (BLOCK) ===")
expect_block(
    "shared_budget",
    "budget.explicitly_shared = True",
    "explicitly_shared=False"
)

# ── engine.execute() typos ───────────────────────────────────────────
print("\n=== engine.execute() typos (BLOCK) ===")
for typo in ["order_by", "orderby", "sorting", "conditions", "max_rows", "extra_fields", "columns"]:
    expect_block(
        f"engine_typo_{typo}",
        f"ctx.engine.execute(entity='campaigns', {typo}='test')",
        f"{typo}="
    )

# ── engine.execute() filters not list ────────────────────────────────
print("\n=== filters not list (BLOCK) ===")
expect_block(
    "filters_not_list",
    "ctx.engine.execute(entity='campaigns', filters=\"status = 'ENABLED'\")",
    "filters= musi byc lista"
)

# ── filters as list (should PASS) ────────────────────────────────────
print("\n=== filters as list (PASS) ===")
expect_pass(
    "filters_list_ok",
    "ctx.engine.execute(entity='campaigns', filters=[\"status = 'ENABLED'\"])"
)

# ── ctx.registry → ctx.reg ───────────────────────────────────────────
print("\n=== ctx.registry (HINT) ===")
expect_hint(
    "ctx_registry",
    "acc = ctx.registry.get('test')",
    "ctx.reg"
)

# ── ctx.customer (not _id) ──────────────────────────────────────────
print("\n=== ctx.customer (HINT) ===")
expect_hint(
    "ctx_customer",
    "print(ctx.customer)",
    "ctx.customer_id"
)

# ── acc.customer_id → ctx.customer_id ────────────────────────────────
print("\n=== acc.customer_id (BLOCK) ===")
expect_block(
    "acc_customer_id",
    "from bdos import connect\nctx = connect('test')\nacc = ctx.account\nprint(acc.customer_id)",
    "ctx.customer_id"
)

# ── ctx.customer_id (should PASS) ────────────────────────────────────
print("\n=== ctx.customer_id (PASS) ===")
expect_pass(
    "ctx_customer_id_ok",
    "from bdos import connect\nctx = connect('test')\nprint(ctx.customer_id)"
)

# ── result.days → result.period ──────────────────────────────────────
print("\n=== result.days (HINT) ===")
expect_hint(
    "result_days",
    "print(result.days)",
    "result.period"
)

# ── finding.data → finding.raw_data ──────────────────────────────────
print("\n=== finding.data (HINT) ===")
expect_hint(
    "finding_data",
    "print(finding.data)",
    "raw_data"
)

# ── for x in result: → result.data ──────────────────────────────────
print("\n=== iterate result (HINT) ===")
expect_hint(
    "iterate_result",
    "for row in result:\n    print(row)",
    "result.data"
)

# ── metrics.conversions (not by_conversion_date) ─────────────────────
print("\n=== conversions not by_date (HINT) ===")
expect_hint(
    "conv_not_by_date",
    "client.query(\"SELECT metrics.conversions FROM campaign WHERE campaign.status = 'ENABLED'\")",
    "conversions_by_conversion_date"
)

# ── conversions_by_conversion_date (should HINT — client.query still triggers engine hint) ─
print("\n=== conversions_by_date via client.query (HINT for engine) ===")
expect_hint(
    "conv_by_date_client_query",
    "client.query(\"SELECT metrics.conversions_by_conversion_date FROM campaign\")",
    "engine.execute()"
)

# ── conversions_by_conversion_date via engine (should PASS) ──────────
print("\n=== conversions_by_date via engine (PASS) ===")
expect_pass(
    "conv_by_date_engine_ok",
    "ctx.engine.execute(entity='campaigns', fields=['conversions'])"
)

# ── allow_remove=True ────────────────────────────────────────────────
print("\n=== allow_remove (HINT) ===")
expect_hint(
    "allow_remove",
    "pause_campaign(ctx, campaign_id, allow_remove=True)",
    "potwierdz"
)

# ── allow_over_budget=True ───────────────────────────────────────────
print("\n=== allow_over_budget (HINT) ===")
expect_hint(
    "allow_over_budget",
    "change_budget(ctx, campaign_id, 500, allow_over_budget=True)",
    "potwierdz"
)

# ── Invalid entity ───────────────────────────────────────────────────
print("\n=== invalid entity (HINT) ===")
expect_hint(
    "invalid_entity",
    "ctx.engine.execute(entity='kampanie')",
    "nie istnieje"
)

# ── Valid entity (should PASS) ───────────────────────────────────────
print("\n=== valid entity (PASS) ===")
for ent in ["campaigns", "adgroups", "keywords", "ads", "ad_texts", "pmax_assets",
            "search_terms", "pmax_search_terms", "shopping_performance",
            "geo_performance", "change_history"]:
    expect_pass(f"entity_{ent}", f"ctx.engine.execute(entity='{ent}')")

# ── Wrong field names ────────────────────────────────────────────────
print("\n=== wrong field names (HINT) ===")
for wrong, correct in [("budget_amount", "budget"), ("conversions_value", "conv_value"),
                        ("conversion_value", "conv_value"), ("conversion_rate", "conv_rate"),
                        ("average_cpc", "avg_cpc")]:
    expect_hint(
        f"field_{wrong}",
        f"ctx.engine.execute(entity='campaigns', fields=['{wrong}'])",
        correct
    )

# ── client.query() instead of engine ─────────────────────────────────
print("\n=== client.query vs engine (HINT) ===")
expect_hint(
    "client_query_campaign",
    "client.query(\"SELECT campaign.name FROM campaign\")",
    "engine.execute()"
)

# ── Raw proto imports ────────────────────────────────────────────────
print("\n=== raw proto import (HINT) ===")
expect_hint(
    "raw_proto",
    "from google.ads.googleads.v23.services.types import MutateCampaignsRequest",
    "bdos.core.mutations"
)

# ── Raw proto import WITH mutations import (should PASS) ─────────────
print("\n=== proto + mutations import (PASS) ===")
expect_pass(
    "proto_with_mutations",
    "from bdos.core.mutations import create_rsa\nfrom google.ads.googleads.v23.services.types import X"
)

# ── Manual imports (from bdos.core.client) ───────────────────────────
print("\n=== manual imports (HINT) ===")
expect_hint(
    "manual_import_client",
    "from bdos.core.client import GoogleAdsClient",
    "from bdos import connect"
)

# ── client.get_type('FieldMask') ─────────────────────────────────────
print("\n=== get_type protobuf (BLOCK) ===")
for typ in ["FieldMask", "Duration", "Timestamp", "Empty", "StringValue"]:
    expect_block(
        f"get_type_{typ}",
        f"mask = client.get_type('{typ}')",
        "protobuf"
    )

# ── client.get_type('Campaign') (should PASS) ────────────────────────
print("\n=== get_type Campaign (PASS) ===")
expect_pass(
    "get_type_campaign",
    "op = client.get_type('CampaignOperation')"
)

# ── Keyword Planner list(response) ───────────────────────────────────
print("\n=== keyword list(response) (HINT) ===")
expect_hint(
    "kp_list_response",
    "results = list(response)\n# keyword planner",
    "response._response.results"
)

# ── Alias guessing (uppercase + space) ───────────────────────────────
print("\n=== alias guessing (HINT) ===")
expect_hint(
    "alias_guess",
    "ctx = connect('Lane Perfumy')",
    "Registry().aliases()"
)

# ── Correct alias (should PASS) ─────────────────────────────────────
print("\n=== correct alias (PASS) ===")
expect_pass(
    "alias_ok",
    "from bdos import connect\nctx = connect('lane-perfumy.com')"
)

# ── Windows encoding missing ─────────────────────────────────────────
print("\n=== windows encoding missing (HINT) ===")
expect_hint(
    "win_encoding",
    "from bdos import x\nprint('hello')",
    "reconfigure"
)

# ── Windows encoding present (should PASS) ───────────────────────────
print("\n=== windows encoding present (PASS) ===")
expect_pass(
    "win_encoding_ok",
    "import sys; sys.stdout.reconfigure(encoding='utf-8')\nfrom bdos import connect\nprint('ok')"
)

# ── SUMMARY ──────────────────────────────────────────────────────────
print(f"\n{'='*50}")
print(f"TOTAL: {PASS + FAIL} | PASS: {PASS} | FAIL: {FAIL}")
if FAIL:
    print("SOME TESTS FAILED!")
    sys.exit(1)
else:
    print("ALL TESTS PASSED!")
