"""BDOS — Google Ads Management System."""
__version__ = "0.1.0"

import sys
from dataclasses import dataclass

from bdos.core.registry import Account, Registry
from bdos.core.client import AdsClient
from bdos.core.store import Store
from bdos.engine.query_engine import QueryEngine
from bdos.engine.learner import AccountLearner
from bdos.core.core_learner import CoreLearner


@dataclass
class BdosContext:
    """Wszystko czego potrzebujesz do pracy z kontem — w jednym obiekcie."""
    account: Account
    client: AdsClient
    engine: QueryEngine
    store: Store
    account_learner: AccountLearner
    core_learner: CoreLearner
    reg: Registry
    customer_id: str  # acc.id bez myślników (do mutacji)

    @property
    def learner(self) -> AccountLearner:
        """Alias dla account_learner (backward compat)."""
        return self.account_learner


def connect(alias: str) -> BdosContext:
    """Jeden import, zero boilerplate'u.

    Użycie:
        from bdos import connect
        ctx = connect("alias-konta")
        rows = ctx.client.query(gaql)
    """
    sys.stdout.reconfigure(encoding="utf-8")

    reg = Registry()
    acc = reg.get(alias)
    store = Store()
    core_learner = CoreLearner(store)
    core_learner.seed()
    client = AdsClient(account=acc, credentials=reg.credentials, store=store,
                       core_learner=core_learner)
    engine = QueryEngine(client=client, store=store)
    account_learner = AccountLearner(store)
    customer_id = acc.id.replace("-", "")

    return BdosContext(
        account=acc, client=client, engine=engine,
        store=store, account_learner=account_learner, core_learner=core_learner,
        reg=reg, customer_id=customer_id,
    )
