"""Scraper brandingu agencji — logo, kolory, nazwa firmy ze strony www.

Pobiera branding z URL i zapisuje do my/branding.yaml + my/assets/logo.png.
Używa stdlib (urllib + html.parser) — zero nowych zależności.
"""

from __future__ import annotations

import os
import re
import subprocess
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import yaml

_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def _project_root() -> Path:
    """Zwróć root projektu (katalog z my/)."""
    return Path(__file__).resolve().parent.parent.parent


def _branding_path() -> Path:
    return _project_root() / "my" / "branding.yaml"


def _assets_dir() -> Path:
    return _project_root() / "my" / "assets"


def _logo_path() -> Path:
    return _assets_dir() / "logo.png"


_LOGO_KEYWORDS = re.compile(r"logo|brand|emblem", re.IGNORECASE)
_IMG_EXTENSIONS = re.compile(r"\.(png|jpg|jpeg|svg|webp)(\?|$)", re.IGNORECASE)


def _rgb_str_to_hex(rgb_str: str) -> str | None:
    """Konwertuj 'rgb(R, G, B)' na '#RRGGBB'."""
    m = re.match(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", rgb_str)
    if not m:
        return None
    r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if all(0 <= v <= 255 for v in (r, g, b)):
        return f"#{r:02x}{g:02x}{b:02x}"
    return None


def _is_neutral(hex_color: str) -> bool:
    """Czy kolor jest neutralny (czarny/biały/szary) — nie nadaje się na akcent."""
    try:
        r, g, b = hex_to_rgb(hex_color)
    except ValueError:
        return True
    # Czarny/ciemny szary (< 40 na kanale)
    if max(r, g, b) < 50:
        return True
    # Biały/jasny szary (> 220 na kanale, mały rozrzut)
    if min(r, g, b) > 200 and max(r, g, b) - min(r, g, b) < 30:
        return True
    # Szary (kanały blisko siebie, mały rozrzut)
    if max(r, g, b) - min(r, g, b) < 25:
        return True
    return False


class _MetaParser(HTMLParser):
    """Parsuje HTML w poszukiwaniu logo, koloru i nazwy."""

    def __init__(self):
        super().__init__()
        self.icons: list[tuple[str, str]] = []  # (rel, href)
        self.logo_imgs: list[str] = []  # <img> z "logo" w src/alt/class/id
        self.og_image: str | None = None
        self.theme_color: str | None = None
        self.og_site_name: str | None = None
        self.title: str | None = None
        self._in_title = False
        self._title_parts: list[str] = []
        self.css_vars: list[str] = []  # wartości --primary-color / --brand-color
        self._in_style = False
        self._style_parts: list[str] = []
        self.inline_colors: list[str] = []  # kolory z style="" (hex)
        self.css_urls: list[str] = []  # URL-e do zewnętrznych CSS

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]):
        attr_dict = {k: v for k, v in attrs if v is not None}

        if tag == "link":
            rel = attr_dict.get("rel", "").lower()
            href = attr_dict.get("href", "")
            if href and ("icon" in rel):
                self.icons.append((rel, href))
            # Zbierz URL-e CSS
            if href and ("stylesheet" in rel or rel == "preload"):
                as_val = attr_dict.get("as", "")
                if "stylesheet" in rel or as_val == "style":
                    self.css_urls.append(href)

        elif tag == "img":
            src = attr_dict.get("src", "")
            srcset = attr_dict.get("srcset", "")
            alt = attr_dict.get("alt", "")
            cls = attr_dict.get("class", "")
            img_id = attr_dict.get("id", "")
            # Szukaj "logo" w src, alt, class, id
            haystack = f"{src} {alt} {cls} {img_id} {srcset}"
            if _LOGO_KEYWORDS.search(haystack) and src:
                best = self._best_from_srcset(srcset) if srcset else None
                self.logo_imgs.append(best or src)

        elif tag == "meta":
            name = attr_dict.get("name", "").lower()
            prop = attr_dict.get("property", "").lower()
            content = attr_dict.get("content", "")

            if name == "theme-color" and content:
                self.theme_color = content
            if prop == "og:image" and content:
                self.og_image = content
            if prop == "og:site_name" and content:
                self.og_site_name = content

        elif tag == "title":
            self._in_title = True
            self._title_parts = []

        elif tag == "style":
            self._in_style = True
            self._style_parts = []

        # Zbierz kolory z inline style=""
        style = attr_dict.get("style", "")
        if style:
            self._extract_colors_from_css(style)

    @staticmethod
    def _best_from_srcset(srcset: str) -> str | None:
        """Wybierz URL o najwyższej rozdzielczości z srcset."""
        candidates = []
        for part in srcset.split(","):
            part = part.strip()
            tokens = part.split()
            if not tokens:
                continue
            url = tokens[0]
            multiplier = 1.0
            if len(tokens) > 1:
                desc = tokens[1].lower()
                if desc.endswith("x"):
                    try:
                        multiplier = float(desc[:-1])
                    except ValueError:
                        pass
                elif desc.endswith("w"):
                    try:
                        multiplier = float(desc[:-1])
                    except ValueError:
                        pass
            candidates.append((multiplier, url))
        if candidates:
            candidates.sort(key=lambda c: c[0], reverse=True)
            return candidates[0][1]
        return None

    def _extract_colors_from_css(self, css_text: str):
        """Wyciągnij kolory hex i rgb() z tekstu CSS."""
        # hex
        for m in re.finditer(r"#([0-9a-fA-F]{6})\b", css_text):
            self.inline_colors.append(f"#{m.group(1)}")
        for m in re.finditer(r"#([0-9a-fA-F]{3})\b", css_text):
            expanded = "".join(c * 2 for c in m.group(1))
            self.inline_colors.append(f"#{expanded}")
        # rgb()
        for m in re.finditer(r"rgb\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*\)", css_text):
            h = _rgb_str_to_hex(m.group(0))
            if h:
                self.inline_colors.append(h)

    def handle_data(self, data: str):
        if self._in_title:
            self._title_parts.append(data)
        if self._in_style:
            self._style_parts.append(data)

    def handle_endtag(self, tag: str):
        if tag == "title" and self._in_title:
            self._in_title = False
            self.title = "".join(self._title_parts).strip()
        if tag == "style" and self._in_style:
            self._in_style = False
            css = "".join(self._style_parts)
            # CSS vars
            for var_name in ("--primary-color", "--brand-color", "--accent-color"):
                m = re.search(rf"{re.escape(var_name)}\s*:\s*(#[0-9a-fA-F]{{3,8}})", css)
                if m:
                    self.css_vars.append(m.group(1))
            # Kolory z bloków <style>
            self._extract_colors_from_css(css)


def _resolve_url(base: str, href: str) -> str:
    """Rozwiąż URL względny do absolutnego."""
    if href.startswith(("http://", "https://")):
        return href
    if href.startswith("//"):
        return "https:" + href
    if href.startswith("/"):
        from urllib.parse import urlparse
        parsed = urlparse(base)
        return f"{parsed.scheme}://{parsed.netloc}{href}"
    return base.rstrip("/") + "/" + href


def _find_best_logo(parser: _MetaParser) -> str | None:
    """Wybierz najlepsze logo ze strony.

    Priorytet:
    1. <img> z "logo" w src/alt/class/id — to prawdziwe logo na stronie
    2. apple-touch-icon (link rel) — dobra jakość, kwadratowe
    3. Non-ICO favicon (PNG/SVG)
    4. ICO favicon — ostateczność, niska jakość
    og:image jest POMIJANE — to zwykle baner/screenshot strony, nie logo.
    """
    # 1. <img> z "logo" — najlepsze źródło
    if parser.logo_imgs:
        return parser.logo_imgs[0]

    # 2. apple-touch-icon
    for rel, href in parser.icons:
        if "apple-touch-icon" in rel:
            return href

    # 3. Non-ICO favicon
    for rel, href in parser.icons:
        if "icon" in rel and not href.lower().endswith(".ico"):
            return href

    # 4. ICO favicon — ostateczność
    for rel, href in parser.icons:
        if "icon" in rel:
            return href

    return None


def _fetch_css_colors(css_urls: list[str], base_url: str) -> list[str]:
    """Pobierz kolory z zewnętrznych plików CSS (max 3 pliki, pomijaj globalne frameworki)."""
    colors: list[str] = []
    fetched = 0
    for css_url in css_urls:
        if fetched >= 3:
            break
        # Pomijaj globalne frameworki (bootstrap, google fonts, normalize)
        lower = css_url.lower()
        if any(skip in lower for skip in ("bootstrap", "normalize", "fonts.googleapis",
                                           "fontawesome", "font-awesome")):
            continue
        full_url = _resolve_url(base_url, css_url)
        try:
            _validate_url(full_url)
        except ValueError:
            continue
        try:
            result = subprocess.run(
                ["curl", "-sL", "--max-time", "10",
                 "-H", f"User-Agent: {_UA}", full_url],
                capture_output=True, text=True, timeout=12,
            )
            if result.returncode == 0 and result.stdout:
                fetched += 1
                for m in re.finditer(r"#([0-9a-fA-F]{6})\b", result.stdout):
                    colors.append(f"#{m.group(1)}")
                for m in re.finditer(r"rgb\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*\)", result.stdout):
                    h = _rgb_str_to_hex(m.group(0))
                    if h:
                        colors.append(h)
        except Exception:
            continue
    return colors


def _find_color(parser: _MetaParser, base_url: str) -> str | None:
    """Znajdź kolor akcentowy strony.

    Priorytet:
    1. theme-color (meta) — jawna deklaracja
    2. CSS vars (--primary-color, --brand-color)
    3. Najczęstszy nie-neutralny kolor z inline styles + zewnętrznego CSS
    """
    # 1. theme-color
    if parser.theme_color:
        try:
            hex_to_rgb(parser.theme_color)
            if not _is_neutral(parser.theme_color):
                return parser.theme_color
        except ValueError:
            pass

    # 2. CSS vars
    for var_color in parser.css_vars:
        try:
            hex_to_rgb(var_color)
            if not _is_neutral(var_color):
                return var_color
        except ValueError:
            continue

    # 3. Analiza kolorów: inline + zewnętrzne CSS
    all_colors = list(parser.inline_colors)
    if parser.css_urls:
        all_colors.extend(_fetch_css_colors(parser.css_urls, base_url))

    if not all_colors:
        return None

    # Normalizuj do lowercase, policz wystąpienia, odfiltruj neutralne
    counts: dict[str, int] = {}
    for c in all_colors:
        c = c.lower()
        if len(c) == 4:  # #RGB → #RRGGBB
            c = f"#{c[1]*2}{c[2]*2}{c[3]*2}"
        if not _is_neutral(c):
            counts[c] = counts.get(c, 0) + 1

    if not counts:
        return None

    # Najczęstszy nie-neutralny kolor = kolor akcentowy
    best = max(counts, key=counts.get)  # type: ignore[arg-type]
    return best


def _find_name(parser: _MetaParser) -> str | None:
    """Wybierz nazwę firmy."""
    if parser.og_site_name:
        return parser.og_site_name
    if parser.title:
        # Weź pierwszą część tytułu (przed | — -)
        name = re.split(r"\s*[|—–\-]\s*", parser.title)[0].strip()
        return name if name else parser.title
    return None


def _download_file(url: str, dest: Path, timeout: int = 15) -> bool:
    """Pobierz plik z URL. Zwraca True jeśli sukces."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": _UA})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(resp.read())
        return True
    except Exception:
        return False


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Konwertuj hex (#RRGGBB lub #RGB) na tuple RGB."""
    hex_color = hex_color.lstrip("#")
    if len(hex_color) == 3:
        hex_color = "".join(c * 2 for c in hex_color)
    if len(hex_color) < 6:
        raise ValueError(f"Nieprawidłowy kolor hex: #{hex_color}")
    return (
        int(hex_color[0:2], 16),
        int(hex_color[2:4], 16),
        int(hex_color[4:6], 16),
    )


def _validate_url(url: str) -> str:
    """Waliduj URL — tylko http/https, publiczny host. Zwraca znormalizowany URL."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Niedozwolony schemat URL: {parsed.scheme!r} (dozwolone: http, https)")
    if not parsed.netloc:
        raise ValueError(f"Brak hosta w URL: {url}")
    host = parsed.hostname or ""
    # Localhost / loopback
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1"):
        raise ValueError(f"Niedozwolony host: {host}")
    # Sieci prywatne (RFC 1918) + link-local + cloud metadata
    if (host.startswith("10.")
            or host.startswith("192.168.")
            or host.startswith("169.254.")
            or host.startswith("172.") and _is_private_172(host)
            or host in ("metadata.google.internal",)):
        raise ValueError(f"Niedozwolony host (sieć prywatna): {host}")
    return url


def _is_private_172(host: str) -> bool:
    """Sprawdź czy host 172.x.x.x jest w zakresie prywatnym 172.16-31.*."""
    parts = host.split(".")
    if len(parts) < 2:
        return False
    try:
        second = int(parts[1])
        return 16 <= second <= 31
    except ValueError:
        return False


def _fetch_html(url: str) -> str:
    """Pobierz HTML — urllib, a jak 403/timeout → curl jako fallback."""
    url = _validate_url(url)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": _UA})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception:
        pass

    # Fallback: curl (obsługuje WAF/Cloudflare lepiej)
    result = subprocess.run(
        ["curl", "-sL", "--max-time", "20",
         "-H", f"User-Agent: {_UA}",
         "-H", "Accept: text/html,application/xhtml+xml",
         "-H", "Accept-Language: pl-PL,pl;q=0.9",
         url],
        capture_output=True, text=True, timeout=25,
    )
    if result.returncode == 0 and result.stdout.strip():
        return result.stdout
    raise ConnectionError(f"Nie udało się pobrać {url} (urllib + curl)")


def scrape_branding(url: str) -> dict:
    """Pobierz branding (logo, kolor, nazwa) ze strony www.

    Args:
        url: URL strony agencji (np. https://agencja.pl)

    Returns:
        dict z kluczami: company_name, primary_color, logo, source_url
    """
    html = _fetch_html(url)

    # Parsuj
    parser = _MetaParser()
    parser.feed(html)

    result = {"source_url": url}

    # Nazwa
    name = _find_name(parser)
    if name:
        result["company_name"] = name

    # Kolor — analiza inline styles + zewnętrzne CSS
    color = _find_color(parser, url)
    if color:
        # Normalizuj do #RRGGBB
        try:
            hex_to_rgb(color)  # walidacja
            result["primary_color"] = color
        except ValueError:
            pass

    # Logo — pobierz do my/assets/
    icon_href = _find_best_logo(parser)
    if icon_href:
        icon_url = _resolve_url(url, icon_href)
        try:
            _validate_url(icon_url)
        except ValueError:
            icon_url = None
        if icon_url:
            logo_dest = _logo_path()
            if _download_file(icon_url, logo_dest):
                result["logo"] = "my/assets/logo.png"  # zawsze forward slash

    # Zapisz do my/branding.yaml
    branding_file = _branding_path()
    branding_file.parent.mkdir(parents=True, exist_ok=True)
    branding_file.write_text(
        yaml.dump(result, allow_unicode=True, default_flow_style=False),
        encoding="utf-8",
    )

    return result


def load_branding() -> dict | None:
    """Wczytaj branding z my/branding.yaml. Zwraca None jeśli brak."""
    path = _branding_path()
    if not path.exists():
        return None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def reset_branding() -> None:
    """Usuń branding — przywróć domyślny styl BDOS."""
    path = _branding_path()
    if path.exists():
        os.remove(path)
    logo = _logo_path()
    if logo.exists():
        os.remove(logo)
