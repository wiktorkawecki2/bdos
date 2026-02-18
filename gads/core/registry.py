"""Registry — wczytuje konta z ~/.gads/accounts.yaml."""

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class DiagnosticRule(BaseModel):
    name: str
    entity: str  # campaigns, keywords, search_terms, ads, adgroups
    condition: str  # "cpa > 150 AND cost > 500"
    severity: str = "medium"  # high, medium, low
    message: str = ""
    compare: str | None = None  # "previous_period"


class SafetyLimits(BaseModel):
    max_budget_change_pct: float = 50.0
    max_mutations_per_hour: int = 20
    blocked_campaigns: list[str] = Field(default_factory=list)
    require_confirm_above: float = 500.0


class DiagnosticsConfig(BaseModel):
    default_days: int = 14
    compare_period: str = "week"  # week, month
    ignore_paused: bool = True
    min_spend_threshold: float = 10.0


class Account(BaseModel):
    alias: str = ""
    name: str
    id: str
    currency: str = "PLN"
    mcc_id: str | None = None
    rules: list[DiagnosticRule] = Field(default_factory=list)
    safety: SafetyLimits = Field(default_factory=SafetyLimits)
    diagnostics: DiagnosticsConfig = Field(default_factory=DiagnosticsConfig)


class Credentials(BaseModel):
    client_id: str
    client_secret: str
    refresh_token: str
    developer_token: str
    mcc_id: str | None = None


class Registry:
    def __init__(self, gads_dir: str | Path | None = None):
        self.gads_dir = Path(gads_dir) if gads_dir else Path.home() / ".gads"
        self._accounts: dict[str, Account] = {}
        self._credentials: Credentials | None = None
        self._load()

    def _load(self):
        accounts_dir = self.gads_dir / "accounts"
        if not accounts_dir.exists():
            return
        for path in sorted(accounts_dir.glob("*.yaml")):
            alias = path.stem
            with open(path) as f:
                data = yaml.safe_load(f)
            if data:
                account = Account(**data, alias=alias)
                self._accounts[alias] = account

    @property
    def credentials(self) -> Credentials:
        if self._credentials is None:
            cred_path = self.gads_dir / "credentials.yaml"
            if not cred_path.exists():
                raise FileNotFoundError(
                    f"Brak pliku credentials: {cred_path}\n"
                    "Uruchom: gads setup"
                )
            with open(cred_path) as f:
                data = yaml.safe_load(f)
            self._credentials = Credentials(**data)
        return self._credentials

    def get(self, alias: str) -> Account:
        if alias not in self._accounts:
            available = ", ".join(self._accounts.keys()) or "(brak kont)"
            raise KeyError(f"Konto '{alias}' nie istnieje. Dostępne: {available}")
        return self._accounts[alias]

    def all(self) -> list[Account]:
        return list(self._accounts.values())

    def aliases(self) -> list[str]:
        return list(self._accounts.keys())

    def save_account(self, alias: str, account_data: dict):
        accounts_dir = self.gads_dir / "accounts"
        accounts_dir.mkdir(parents=True, exist_ok=True)
        path = accounts_dir / f"{alias}.yaml"
        with open(path, "w") as f:
            yaml.dump(account_data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
        # reload
        account = Account(**account_data, alias=alias)
        self._accounts[alias] = account
