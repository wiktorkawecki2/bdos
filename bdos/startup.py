"""Startup banner — wyświetlany przy starcie sesji Claude Code."""
import sys
from pathlib import Path


def banner() -> str:
    """Zwraca status systemu przy starcie."""
    parts = []

    # Nagłówek
    try:
        from bdos import __version__
        parts.append(f"BDOS AI v{__version__} by Krzysztof & Karol")
    except Exception:
        parts.append("BDOS AI by Krzysztof & Karol")

    # Wersja API + Python
    info = []
    try:
        from bdos.engine.query_engine import SCHEMA_API_VERSION
        info.append(f"Google Ads API {SCHEMA_API_VERSION}")
    except Exception:
        pass
    info.append(f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")

    parts.append(" | ".join(info))

    # Konta + credentials (BEZ czytania zawartości pliku)
    status = []
    try:
        from bdos.core.registry import Registry
        reg = Registry()
        accs = reg.all()
        status.append(f"Kont: {len(accs)}")
    except Exception:
        status.append("Kont: 0")

    cred_path = Path.home() / ".bdos" / "credentials.yaml"
    if cred_path.exists():
        status.append("Credentials: OK")
    else:
        status.append("Credentials: brak — uruchom bdos config")

    parts.append(" | ".join(status))

    return "\n".join(parts)


if __name__ == "__main__":
    print(banner())
