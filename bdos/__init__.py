"""BDOS — Google Ads Management System."""
__version__ = "0.1.0"

import sys
from dataclasses import dataclass

from bdos.core.registry import Account, Registry
from bdos.core.client import AdsClient
from bdos.core.store import Store
from bdos.engine.query_engine import QueryEngine
from bdos.engine.learner import Learner


@dataclass
class BdosContext:
    """Wszystko czego potrzebujesz do pracy z kontem — w jednym obiekcie."""
    account: Account
    client: AdsClient
    engine: QueryEngine
    store: Store
    learner: Learner
    reg: Registry
    customer_id: str  # acc.id bez myślników (do mutacji)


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
    client = AdsClient(account=acc, credentials=reg.credentials, store=store)
    engine = QueryEngine(client=client, store=store)
    learner = Learner(store)
    customer_id = acc.id.replace("-", "")

    return BdosContext(
        account=acc, client=client, engine=engine,
        store=store, learner=learner, reg=reg,
        customer_id=customer_id,
    )
