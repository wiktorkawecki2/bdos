"""BDOS — Google Ads Management System."""
__version__ = "1.0.1"

import io
import sys

# --- Sprawdzenie wersji Pythona (PRZED importami z nową składnią) ---
if sys.version_info < (3, 12):
    raise SystemExit(
        "\n  BDOS wymaga Python 3.12 lub nowszego.\n"
        "  Masz: Python {}.{}\n\n"
        "  Pobierz najnowszego Pythona: https://www.python.org/downloads/\n"
        "  Po instalacji uruchom ponownie terminal.\n".format(*sys.version_info[:2])
    )

from dataclasses import dataclass

from bdos.core.registry import Account, Registry
from bdos.core.client import AdsClient
from bdos.core.store import Store
from bdos.engine.query_engine import QueryEngine


@dataclass
class BdosContext:
    """Wszystko czego potrzebujesz do pracy z kontem — w jednym obiekcie."""
    account: Account
    client: AdsClient
    engine: QueryEngine
    store: Store
    reg: Registry
    customer_id: str  # acc.id bez myślników (do mutacji)


def connect(alias: str) -> BdosContext:
    """Jeden import, zero boilerplate'u.

    Użycie:
        from bdos import connect
        ctx = connect("alias-konta")
        rows = ctx.client.query(gaql)
    """
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, io.UnsupportedOperation):
        pass  # stdout jest pipe/przekierowany

    reg = Registry()
    acc = reg.get(alias)
    store = Store()
    client = AdsClient(account=acc, credentials=reg.credentials, store=store)
    engine = QueryEngine(client=client, store=store)
    customer_id = acc.id.replace("-", "")

    return BdosContext(
        account=acc, client=client, engine=engine,
        store=store, reg=reg, customer_id=customer_id,
    )
