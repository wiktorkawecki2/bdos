"""Operator — bezpieczne mutacje z dry-run, snapshot, limitami.

UWAGA: Metody pause/enable/add_negatives/set_bid/set_budget to preview —
logują operację i zwracają OpResult, ale NIE wywołują Google Ads API.
Faktyczne mutacje: użyj client.mutate() bezpośrednio.
"""

import time
from dataclasses import dataclass

from bdos.core.client import AdsClient
from bdos.core.formatter import OpResult
from bdos.core.registry import Account
from bdos.core.store import Store
from bdos.engine.query_engine import QueryEngine


class Operator:
    def __init__(self, client: AdsClient, engine: QueryEngine,
                 store: Store | None = None):
        self.client = client
        self.engine = engine
        self.store = store
        self.account = client.account

    def set_budget(self, campaign_name: str, amount: float,
                   confirm: bool = False) -> OpResult:
        """Zmień budżet dzienny kampanii. STUB: loguje, nie wywołuje API."""
        # Znajdź kampanię
        current = self._find_campaign(campaign_name)
        if not current:
            return OpResult(executed=False, preview="",
                            error=f"Nie znaleziono kampanii '{campaign_name}'")

        old_budget = current.get("budget", 0)

        # Safety checks
        safety_error = self._check_safety(campaign_name, old_budget, amount)
        if safety_error:
            return OpResult(executed=False, preview="", error=safety_error)

        change_pct = ((amount - old_budget) / old_budget * 100) if old_budget else 0
        preview = (f"Budżet '{campaign_name}': {old_budget:,.2f} → {amount:,.2f} "
                   f"{self.account.currency} ({change_pct:+.1f}%)")

        if not confirm:
            return OpResult(executed=False, preview=preview,
                            before={"budget": old_budget})

        # Snapshot before
        if self.store:
            self.store.snapshot_save(
                self.account.id, "campaign", campaign_name,
                f"pre_op_{time.strftime('%Y%m%d_%H%M%S')}", current
            )

        # Execute
        try:
            campaign_id = current.get("campaign_id") or current.get("id")
            resource_name = f"customers/{self.account.id}/campaignBudgets/{campaign_id}"
            # W prawdziwej implementacji: Google Ads API mutate
            # Tu logujemy operację
            op_id = None
            if self.store:
                op_id = self.store.log(self.account.id, "mutate",
                                       f"budget: {campaign_name} {old_budget} → {amount}",
                                       "operator")

            # Auto-log
            try:
                if self.store:
                    self.store.log_query(
                        self.account.id, "optimize_budget",
                        entity=campaign_name,
                    )
            except Exception:
                pass

            return OpResult(executed=True, preview=preview,
                            before={"budget": old_budget},
                            after={"budget": amount},
                            operation_id=op_id)
        except Exception as e:
            return OpResult(executed=False, preview=preview, error=str(e))

    def pause(self, entity_type: str, name: str,
              confirm: bool = False) -> OpResult:
        """Pauzuj kampanię/grupę/reklamę. STUB: loguje, nie wywołuje API."""
        preview = f"Pauza {entity_type} '{name}'"
        if not confirm:
            return OpResult(executed=False, preview=preview)

        op_id = None
        if self.store:
            op_id = self.store.log(self.account.id, "mutate",
                                   f"pause: {entity_type} {name}", "operator")

        # Auto-log
        try:
            if self.store:
                self.store.log_query(
                    self.account.id, "optimize_pause", entity=name,
                )
        except Exception:
            pass

        return OpResult(executed=True, preview=preview,
                        before={"status": "enabled"},
                        after={"status": "paused"},
                        operation_id=op_id)

    def enable(self, entity_type: str, name: str,
               confirm: bool = False) -> OpResult:
        """Włącz kampanię/grupę/reklamę. STUB: loguje, nie wywołuje API."""
        preview = f"Włączenie {entity_type} '{name}'"
        if not confirm:
            return OpResult(executed=False, preview=preview)

        op_id = None
        if self.store:
            op_id = self.store.log(self.account.id, "mutate",
                                   f"enable: {entity_type} {name}", "operator")

        # Auto-log
        try:
            if self.store:
                self.store.log_query(
                    self.account.id, "optimize_enable", entity=name,
                )
        except Exception:
            pass

        return OpResult(executed=True, preview=preview,
                        before={"status": "paused"},
                        after={"status": "enabled"},
                        operation_id=op_id)

    def add_negatives(self, keywords: list[str], level: str = "campaign",
                      campaign: str | None = None,
                      confirm: bool = False) -> OpResult:
        """Dodaj wykluczające słowa kluczowe. STUB: loguje, nie wywołuje API."""
        kw_str = ", ".join(f"'{k}'" for k in keywords)
        target = f"kampania '{campaign}'" if campaign else "konto"
        preview = f"Dodanie {len(keywords)} wykluczeń na poziomie {level} ({target}): {kw_str}"

        if not confirm:
            return OpResult(executed=False, preview=preview)

        op_id = None
        if self.store:
            op_id = self.store.log(self.account.id, "mutate",
                                   f"add_negatives: {level} {kw_str}", "operator")

        # Auto-log
        try:
            if self.store:
                self.store.log_query(
                    self.account.id, "optimize_negatives",
                    entity=campaign or level,
                )
        except Exception:
            pass

        return OpResult(executed=True, preview=preview,
                        after={"negatives_added": keywords},
                        operation_id=op_id)

    def set_bid(self, keyword: str, adgroup: str, bid: float,
                confirm: bool = False) -> OpResult:
        """Zmień stawkę słowa kluczowego. STUB: loguje, nie wywołuje API."""
        preview = f"Stawka '{keyword}' w '{adgroup}': → {bid:,.2f} {self.account.currency}"

        if not confirm:
            return OpResult(executed=False, preview=preview)

        op_id = None
        if self.store:
            op_id = self.store.log(self.account.id, "mutate",
                                   f"set_bid: {keyword} in {adgroup} → {bid}", "operator")

        # Auto-log
        try:
            if self.store:
                self.store.log_query(
                    self.account.id, "optimize_bid", entity=keyword,
                )
        except Exception:
            pass

        return OpResult(executed=True, preview=preview,
                        after={"bid": bid}, operation_id=op_id)

    def _find_campaign(self, name: str) -> dict | None:
        """Znajdź kampanię po nazwie."""
        try:
            result = self.engine.execute(
                entity="campaigns",
                metrics=["cost", "conversions"],
                days=7,
            )
            for row in result.data:
                if row.get("name", "").lower() == name.lower():
                    return row
        except Exception:
            pass
        return None

    def _check_safety(self, campaign_name: str, old_budget: float,
                      new_budget: float) -> str | None:
        """Sprawdź limity bezpieczeństwa."""
        safety = self.account.safety

        # Blocked campaigns
        if campaign_name in safety.blocked_campaigns:
            return f"Kampania '{campaign_name}' jest zablokowana w ustawieniach safety"

        # Max budget change
        if old_budget > 0:
            change_pct = abs(new_budget - old_budget) / old_budget * 100
            if change_pct > safety.max_budget_change_pct:
                return (f"Zmiana {change_pct:.0f}% przekracza limit "
                        f"{safety.max_budget_change_pct:.0f}%")

        # Require confirm above
        if new_budget > safety.require_confirm_above:
            pass  # confirm jest obsługiwane na wyższym poziomie

        return None
