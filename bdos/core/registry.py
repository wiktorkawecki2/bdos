"""Registry — wczytuje konta z ~/.bdos/accounts.yaml."""

import logging
import unicodedata
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator


class AccountProfile(BaseModel):
    """Profil konta — cel, targety, kontekst."""
    goal: str = ""                    # "ecommerce" | "lead_gen" | "brand"
    target_cpa: float | None = None   # docelowy CPA w walucie konta
    target_roas: float | None = None  # docelowy ROAS (procent, np. 500 = 500%)
    notes: str = ""                   # sezonowość, kontekst, specyfika
    onboarded_at: str = ""            # ISO date pierwszego logowania
    preferences: list[str] = Field(default_factory=list)  # "nie chce broad match", "focus na nowych klientach"
    competitors: list[str] = Field(default_factory=list)  # marki konkurencji (brand awareness)
    seasonality: dict[str, float] = Field(default_factory=dict)  # {"1": 99, "2": 77, ...} indeks sezonowy per miesiąc (100=średnia)
    last_year_monthly: dict[str, float] = Field(default_factory=dict)  # {"1": 15000, ...} conv_value per miesiąc z poprzedniego roku

    @field_validator("goal", "notes", "onboarded_at", mode="before")
    @classmethod
    def none_to_empty_str(cls, v: Any) -> str:
        """YAML null → pusty string, żeby Pydantic się nie krzaczył."""
        return v if v is not None else ""


class DiagnosticRule(BaseModel):
    name: str
    entity: str  # campaigns, keywords, search_terms, ads, adgroups
    condition: str  # "cpa > 150 AND cost > 500"
    severity: str = "medium"  # high, medium, low
    message: str = ""


class SafetyLimits(BaseModel):
    model_config = {"extra": "ignore"}  # stare pola z YAML nie crashują

    block_remove: bool = True             # blokuj usuwanie kampanii/grup/keywords/reklam
    require_confirm_above: float = 500.0  # budżet dzienny > X = SafetyViolation
    min_budget: float = 0.0               # budżet dzienny < X = SafetyViolation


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
    configured: bool = False
    skip_labels: bool = False          # True = nie dodawaj etykiet BDOS:DD.MM
    profile: AccountProfile = Field(default_factory=AccountProfile)
    rules: list[DiagnosticRule] = Field(default_factory=list)
    safety: SafetyLimits = Field(default_factory=SafetyLimits)
    diagnostics: DiagnosticsConfig = Field(default_factory=DiagnosticsConfig)
    price_sheet_id: str | None = None  # ID arkusza Price Panda


class Credentials(BaseModel):
    client_id: str
    client_secret: str
    refresh_token: str
    developer_token: str
    mcc_id: str | None = None


class Registry:
    def __init__(self, bdos_dir: str | Path | None = None):
        self.bdos_dir = Path(bdos_dir) if bdos_dir else Path.home() / ".bdos"
        self._accounts: dict[str, Account] = {}
        self._credentials: Credentials | None = None
        self._load()

    def _load(self):
        path = self.bdos_dir / "accounts.yaml"
        if not path.exists():
            return
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        for alias, account_data in data.items():
            self._accounts[alias] = Account(**account_data, alias=alias)

    @property
    def credentials(self) -> Credentials:
        if self._credentials is None:
            cred_path = self.bdos_dir / "credentials.yaml"
            if not cred_path.exists():
                raise FileNotFoundError(
                    f"Brak pliku credentials: {cred_path}\n"
                    "Uruchom INSTALUJ.bat (Windows) lub bash INSTALUJ.sh (Mac) z katalogu projektu."
                )
            with open(cred_path, encoding="utf-8") as f:
                data = yaml.safe_load(f)
            self._credentials = Credentials(**data)
        return self._credentials

    @staticmethod
    def _normalize(text: str) -> str:
        """Normalizuj tekst: usuń diakrytyki, separatory, lowercase."""
        nfkd = unicodedata.normalize("NFKD", text)
        stripped = "".join(c for c in nfkd if not unicodedata.combining(c))
        return stripped.lower().replace("-", "").replace(".", "").replace(" ", "")

    def get(self, alias: str) -> Account:
        log = logging.getLogger(__name__)
        if alias in self._accounts:
            return self._accounts[alias]
        # Fuzzy: zamień separatory (. ↔ -) i spróbuj ponownie
        for variant in [alias.replace("-", "."), alias.replace(".", "-")]:
            if variant in self._accounts:
                log.info("Registry: '%s' → '%s' (separator match)", alias, variant)
                return self._accounts[variant]
        # Fuzzy: szukaj po fragmencie aliasu i nazwy konta (bez diakrytyków)
        needle = self._normalize(alias)
        matches: list[tuple[str, Account]] = []
        for key, acc in self._accounts.items():
            norm_key = self._normalize(key)
            norm_name = self._normalize(acc.name)
            if needle == norm_key or needle in norm_key:
                matches.append((key, acc))
            elif needle == norm_name or needle in norm_name:
                matches.append((key, acc))
        if len(matches) == 1:
            matched_alias, matched_acc = matches[0]
            log.warning(
                "Registry: '%s' → '%s' (%s) — fuzzy match. "
                "Użyj dokładnego aliasu '%s' żeby uniknąć pomyłek.",
                alias, matched_alias, matched_acc.name, matched_alias,
            )
            return matched_acc
        if len(matches) > 1:
            found = ", ".join(k for k, _ in matches)
            raise KeyError(
                f"Alias '{alias}' pasuje do {len(matches)} kont: {found}. "
                f"Podaj dokładniejszy alias."
            )
        available = ", ".join(self._accounts.keys()) or "(brak kont)"
        raise KeyError(f"Konto '{alias}' nie istnieje. Dostępne: {available}")

    def all(self) -> list[Account]:
        return list(self._accounts.values())

    def aliases(self) -> list[str]:
        return list(self._accounts.keys())

    def update_profile(self, alias: str, **fields):
        """Zaktualizuj wybrane pola profilu konta (bez nadpisywania reszty).

        Przykłady:
            reg.update_profile("konto", preferences=["nie chce broad match"])
            reg.update_profile("konto", target_roas=500, notes="sezonowy peak w Q4")
        """
        account = self.get(alias)
        path = self.bdos_dir / "accounts.yaml"
        with open(path, encoding="utf-8") as f:
            all_data = yaml.safe_load(f) or {}
        # Znajdź klucz w YAML (alias może być fuzzy-matched)
        yaml_key = alias if alias in all_data else account.alias
        account_data = all_data.get(yaml_key, {})
        profile = account_data.get("profile", {})
        profile.update(fields)
        account_data["profile"] = profile
        all_data[yaml_key] = account_data
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(all_data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
        # Odśwież in-memory
        self._accounts[yaml_key] = Account(**account_data, alias=yaml_key)
        return self._accounts[yaml_key]

    def add_preference(self, alias: str, preference: str) -> list[str]:
        """Dodaj preferencję do konta. Zwraca aktualną listę preferencji."""
        account = self.get(alias)
        current = list(account.profile.preferences)
        if preference not in current:
            current.append(preference)
            self.update_profile(alias, preferences=current)
        return current

    def remove_preference(self, alias: str, preference: str) -> list[str]:
        """Usuń preferencję z konta. Zwraca aktualną listę preferencji."""
        account = self.get(alias)
        current = [p for p in account.profile.preferences if p != preference]
        self.update_profile(alias, preferences=current)
        return current

    def save_account(self, alias: str, account_data: dict):
        self.bdos_dir.mkdir(parents=True, exist_ok=True)
        path = self.bdos_dir / "accounts.yaml"
        existing = {}
        if path.exists():
            with open(path, encoding="utf-8") as f:
                existing = yaml.safe_load(f) or {}
        existing[alias] = account_data
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(existing, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
        self._accounts[alias] = Account(**account_data, alias=alias)
