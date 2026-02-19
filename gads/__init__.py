"""GADS — Google Ads Management System."""
__version__ = "0.1.0"

import sys
from dataclasses import dataclass

from gads.core.registry import Account, Registry
from gads.core.client import AdsClient
from gads.core.store import Store
from gads.engine.query_engine import QueryEngine
from gads.engine.learner import Learner


@dataclass
class GadsContext:
    """Wszystko czego potrzebujesz do pracy z kontem — w jednym obiekcie."""
    account: Account
    client: AdsClient
    engine: QueryEngine
    store: Store
    learner: Learner
    reg: Registry
    customer_id: str  # acc.id bez myślników (do mutacji)


def connect(alias: str) -> GadsContext:
    """Jeden import, zero boilerplate'u.

    Użycie:
        from gads import connect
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

    return GadsContext(
        account=acc, client=client, engine=engine,
        store=store, learner=learner, reg=reg,
        customer_id=customer_id,
    )
