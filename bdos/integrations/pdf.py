"""Generator PDF z BDOS-owym stylem.

Używa fpdf2 z systemowym fontem Unicode (Segoe UI / Arial / DejaVu Sans).
"""

from __future__ import annotations

import logging
import platform
import re
from pathlib import Path
from typing import Optional

from fpdf import FPDF

# Wycisz warningi fonttools o MERG table (nie wpływa na wynik)
logging.getLogger("fontTools.subset").setLevel(logging.ERROR)


# --- Kolory ---
COLOR_ACCENT = (0, 82, 155)        # #00529B — akcent (niebieski)
COLOR_DARK = (26, 26, 46)          # #1a1a2e — nagłówki
COLOR_TEXT = (40, 40, 40)          # tekst główny
COLOR_GRAY = (120, 120, 120)      # stopka, drobne
COLOR_TABLE_HDR = (0, 82, 155)    # tło nagłówka tabeli — niebieski
COLOR_TABLE_ALT = (232, 240, 250) # co drugi wiersz tabeli — jasny niebieski
COLOR_NOTE_BG = (230, 230, 235)   # tło blockquote — widoczne szare
COLOR_NOTE_BAR = (0, 82, 155)     # pasek blockquote — niebieski
COLOR_CODE_BG = (240, 240, 240)   # tło kodu
COLOR_WHITE = (255, 255, 255)


# Definicje fontów systemowych — kolejność prób.
# Nazwy plików różnią się między Windows, Mac i Linux — dlatego
# osobne wpisy per platforma + case-insensitive wyszukiwanie.
_FONT_CANDIDATES = [
    # Windows — Segoe UI (najlepszy dla polskich znaków)
    {
        "name": "segoeui",
        "regular": "segoeui.ttf",
        "bold": "segoeuib.ttf",
        "italic": "segoeuii.ttf",
        "bold_italic": "segoeuiz.ttf",
    },
    # Windows — Arial (nazwy skrócone)
    {
        "name": "arial",
        "regular": "arial.ttf",
        "bold": "arialbd.ttf",
        "italic": "ariali.ttf",
        "bold_italic": "arialbi.ttf",
    },
    # Mac — Arial (pełne nazwy ze spacjami)
    {
        "name": "arial",
        "regular": "Arial.ttf",
        "bold": "Arial Bold.ttf",
        "italic": "Arial Italic.ttf",
        "bold_italic": "Arial Bold Italic.ttf",
    },
    # Mac — Helvetica (fallback)
    {
        "name": "helvetica",
        "regular": "Helvetica.ttf",
        "bold": "Helvetica Bold.ttf",
        "italic": "Helvetica Oblique.ttf",
        "bold_italic": "Helvetica BoldOblique.ttf",
    },
    # Mac — Verdana
    {
        "name": "verdana",
        "regular": "Verdana.ttf",
        "bold": "Verdana Bold.ttf",
        "italic": "Verdana Italic.ttf",
        "bold_italic": "Verdana Bold Italic.ttf",
    },
    # Linux — DejaVu Sans
    {
        "name": "dejavu",
        "regular": "DejaVuSans.ttf",
        "bold": "DejaVuSans-Bold.ttf",
        "italic": "DejaVuSans-Oblique.ttf",
        "bold_italic": "DejaVuSans-BoldOblique.ttf",
    },
    # Linux — Liberation Sans (często preinstalowany)
    {
        "name": "liberation",
        "regular": "LiberationSans-Regular.ttf",
        "bold": "LiberationSans-Bold.ttf",
        "italic": "LiberationSans-Italic.ttf",
        "bold_italic": "LiberationSans-BoldItalic.ttf",
    },
]


def _get_font_dirs() -> list[Path]:
    """Zwróć katalogi z fontami systemowymi."""
    dirs = []
    system = platform.system()
    if system == "Windows":
        dirs.append(Path("C:/Windows/Fonts"))
    elif system == "Darwin":
        dirs.extend([
            Path("/Library/Fonts"),
            Path("/System/Library/Fonts/Supplemental"),
            Path("/System/Library/Fonts"),
            Path.home() / "Library/Fonts",
        ])
    else:  # Linux
        dirs.extend([
            Path("/usr/share/fonts/truetype"),
            Path("/usr/share/fonts"),
            Path.home() / ".local/share/fonts",
            Path.home() / ".fonts",
        ])
    # fpdf2 package (w razie gdyby bundlował fonty)
    import fpdf
    dirs.append(Path(fpdf.__file__).parent / "font")
    return [d for d in dirs if d.exists()]


def _find_file_ci(font_dir: Path, filename: str) -> Path | None:
    """Znajdź plik fontu case-insensitive — działa na Mac/Linux."""
    # Szybka ścieżka — exact match
    exact = font_dir / filename
    if exact.exists():
        return exact

    lower = filename.lower()

    # Szukaj w katalogu (bez rekurencji — szybko)
    try:
        for f in font_dir.iterdir():
            if f.is_file() and f.name.lower() == lower:
                return f
    except (PermissionError, OSError):
        pass

    # Szukaj rekurencyjnie
    try:
        for f in font_dir.rglob("*"):
            if f.is_file() and f.name.lower() == lower:
                return f
    except (PermissionError, OSError):
        pass

    return None


def _find_font() -> tuple[str, dict[str, Path]]:
    """Znajdź pierwszy dostępny font Unicode z obsługą polskich znaków.

    Szuka case-insensitive — rozwiązuje różnice nazw między Windows/Mac/Linux.

    Returns:
        (nazwa_fontu, {"regular": Path, "bold": Path, "italic": Path, "bold_italic": Path})
    """
    font_dirs = _get_font_dirs()

    for candidate in _FONT_CANDIDATES:
        for font_dir in font_dirs:
            regular = _find_file_ci(font_dir, candidate["regular"])
            if not regular:
                continue

            paths = {"regular": regular}
            for style_key in ("bold", "italic", "bold_italic"):
                found = _find_file_ci(font_dir, candidate[style_key])
                paths[style_key] = found if found else regular

            return candidate["name"], paths

    raise FileNotFoundError(
        "Nie znaleziono fontu Unicode z obsługą polskich znaków.\n"
        "Szukano: Segoe UI, Arial, Helvetica, Verdana, DejaVu Sans, Liberation Sans.\n"
        "Zainstaluj jeden z nich lub sprawdź katalogi fontów systemowych."
    )


class BdosPdf(FPDF):
    """PDF z BDOS-owym stylem — nagłówek, stopka, polskie znaki."""

    def __init__(self, title: str = "BDOS AI"):
        super().__init__()
        self._doc_title = title
        self.set_auto_page_break(auto=True, margin=20)

        # Font Unicode — szuka systemowego z obsługą polskich znaków
        font_name, font_paths = _find_font()
        self._font_name = font_name
        self.add_font(font_name, style="", fname=str(font_paths["regular"]))
        self.add_font(font_name, style="B", fname=str(font_paths["bold"]))
        self.add_font(font_name, style="I", fname=str(font_paths["italic"]))
        self.add_font(font_name, style="BI", fname=str(font_paths["bold_italic"]))

        self.set_font(font_name, size=10)

        # Branding — nadpisz kolory i logo jeśli my/branding.yaml istnieje
        self._brand_name: str | None = None
        self._brand_logo: Path | None = None
        self._brand_color: tuple[int, int, int] | None = None
        self._load_branding()

    def _load_branding(self):
        """Wczytaj branding z my/branding.yaml (jeśli istnieje)."""
        try:
            from bdos.integrations.branding import load_branding, hex_to_rgb
        except ImportError:
            return

        branding = load_branding()
        if not branding:
            return

        # Nazwa firmy
        if branding.get("company_name"):
            self._brand_name = branding["company_name"]

        # Kolor
        if branding.get("primary_color"):
            try:
                self._brand_color = hex_to_rgb(branding["primary_color"])
            except ValueError:
                pass

        # Logo — rozwiąż ścieżkę względną od project root
        if branding.get("logo"):
            project_root = Path(__file__).resolve().parent.parent.parent
            logo = project_root / branding["logo"]
            if logo.exists():
                self._brand_logo = logo

    @property
    def _accent(self) -> tuple[int, int, int]:
        """Kolor akcentowy — z brandingu lub domyślny."""
        return self._brand_color or COLOR_ACCENT

    @property
    def _header_label(self) -> str:
        """Nazwa w nagłówku — firma z brandingu lub BDOS AI."""
        return self._brand_name or "BDOS AI"

    def header(self):
        accent = self._accent

        # Kolorowy pasek na górze
        self.set_fill_color(*accent)
        self.rect(0, 0, self.w, 3, style="F")

        self.set_y(6)

        # Logo (jeśli jest) — oblicz szerokość proporcjonalnie do h=8mm
        x_after_logo = self.l_margin
        if self._brand_logo:
            try:
                logo_h = 8  # mm
                info = self.image(str(self._brand_logo), x=self.l_margin, y=5, h=logo_h)
                # fpdf2 image() zwraca rendered width
                logo_w = info["rendered_width"] if isinstance(info, dict) else logo_h * 2
                x_after_logo = self.l_margin + logo_w + 3  # logo + 3mm margines
            except Exception:
                pass  # uszkodzony plik → pomijaj logo

        self.set_x(x_after_logo)
        self.set_font(self._font_name, style="B", size=9)
        self.set_text_color(*accent)
        self.cell(0, 8, f"{self._header_label}  |  {self._doc_title}", align="L",
                  new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*COLOR_TABLE_ALT)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(4)

    def footer(self):
        self.set_y(-15)
        self.set_font(self._font_name, style="", size=8)
        self.set_text_color(*COLOR_GRAY)
        label = self._header_label
        self.cell(0, 10, f"{label}  |  strona {self.page_no()}", align="C")

    # --- Metody pomocnicze ---

    def _ensure_space(self, min_mm: float):
        """Jeśli na stronie zostało mniej niż min_mm mm, przejdź na nową stronę.

        Zapobiega orphan lines — nagłówek na dole strony bez treści pod spodem.
        """
        remaining = self.h - self.get_y() - self.b_margin
        if remaining < min_mm:
            self.add_page()

    def heading(self, text: str, level: int = 1):
        """Nagłówek h1/h2/h3 z kolorowym akcentem."""
        sizes = {1: 18, 2: 14, 3: 11}
        size = sizes.get(level, 11)
        spacing_before = {1: 10, 2: 8, 3: 5}.get(level, 5)

        # Wymagaj min. miejsca: nagłówek + trochę treści pod spodem
        min_space = {1: 45, 2: 35, 3: 30}.get(level, 30)
        self._ensure_space(min_space)

        if self.get_y() > 20:
            self.ln(spacing_before)

        if level == 1:
            # H1 — duży, z kolorową linią pod spodem
            self.set_font(self._font_name, style="B", size=size)
            self.set_text_color(*COLOR_DARK)
            self.multi_cell(w=0, h=size * 0.55, text=text, new_x="LMARGIN", new_y="NEXT")
            self.ln(1)
            self.set_draw_color(*self._accent)
            self.set_line_width(0.6)
            y = self.get_y()
            self.line(self.l_margin, y, self.l_margin + 50, y)
            self.set_line_width(0.2)
            self.ln(4)
        elif level == 2:
            # H2 — kolor akcentowy
            self.set_font(self._font_name, style="B", size=size)
            self.set_text_color(*self._accent)
            self.multi_cell(w=0, h=size * 0.55, text=text, new_x="LMARGIN", new_y="NEXT")
            self.ln(3)
        else:
            # H3 — ciemnoszary
            self.set_font(self._font_name, style="B", size=size)
            self.set_text_color(*COLOR_DARK)
            self.multi_cell(w=0, h=size * 0.55, text=text, new_x="LMARGIN", new_y="NEXT")
            self.ln(2)

        self._reset_font()

    def paragraph(self, text: str):
        """Akapit tekstu z obsługą **bold** (markdown=True w fpdf2)."""
        self._reset_font()
        self.multi_cell(w=0, h=6, text=text, markdown=True,
                        new_x="LMARGIN", new_y="NEXT")
        self.ln(3)

    def note(self, text: str):
        """Blockquote — szare tło z niebieskim paskiem po lewej."""
        self._ensure_space(20)
        self.ln(2)
        w = self.w - self.l_margin - self.r_margin
        x_start = self.l_margin

        # Oblicz wysokość tekstu
        self.set_font(self._font_name, style="I", size=9)
        # Renderuj do multi_cell z tłem
        y_before = self.get_y()

        # Niebieski pasek po lewej
        self.set_fill_color(*COLOR_NOTE_BG)
        self.set_text_color(*COLOR_TEXT)
        self.set_x(x_start + 6)
        self.multi_cell(w=w - 10, h=5, text=self._strip_md(text), fill=True,
                        new_x="LMARGIN", new_y="NEXT")
        y_after = self.get_y()

        # Dorysuj kolorowy pasek po lewej
        self.set_fill_color(*self._accent)
        self.rect(x_start + 2, y_before, 2, y_after - y_before, style="F")

        self.ln(4)
        self._reset_font()

    def numbered_list(self, items: list[str]):
        """Lista numerowana z obsługą **bold**."""
        self._reset_font()
        for i, item in enumerate(items, 1):
            self.set_x(self.l_margin + 4)
            prefix = f"{i}. "
            self.set_font(self._font_name, style="B", size=10)
            self.cell(w=8, h=6, text=prefix)
            self.set_font(self._font_name, size=10)
            self.multi_cell(w=self.w - self.l_margin - self.r_margin - 12,
                            h=6, text=item, markdown=True,
                            new_x="LMARGIN", new_y="NEXT")
            self.ln(1)
        self.ln(2)

    def bullet_list(self, items: list[str]):
        """Lista z bulletami z obsługą **bold**."""
        self._reset_font()
        for item in items:
            self.set_x(self.l_margin + 4)
            self.set_text_color(*self._accent)
            self.cell(w=6, h=6, text="\u2022")
            self.set_text_color(*COLOR_TEXT)
            self.multi_cell(w=self.w - self.l_margin - self.r_margin - 10,
                            h=6, text=item, markdown=True,
                            new_x="LMARGIN", new_y="NEXT")
            self.ln(1)
        self.ln(2)

    def _auto_col_widths(self, headers: list[str], rows: list[list[str]],
                         available_w: float) -> list[float]:
        """Oblicz szerokości kolumn na podstawie treści."""
        num_cols = len(headers)
        padding = 4  # mm margines wewnętrzny per komórka

        # Zmierz nagłówki (bold)
        self.set_font(self._font_name, style="B", size=9)
        widths = [self.get_string_width(self._strip_md(h)) + padding
                  for h in headers]

        # Zmierz dane (regular) — max z próbki (do 50 wierszy)
        self.set_font(self._font_name, size=9)
        sample = rows[:50]
        for row in sample:
            for i in range(min(len(row), num_cols)):
                w = self.get_string_width(self._strip_md(str(row[i]))) + padding
                widths[i] = max(widths[i], w)

        # Min. 12mm na kolumnę
        widths = [max(w, 12) for w in widths]

        total = sum(widths)
        if total <= available_w:
            # Mieści się — rozłóż nadmiar proporcjonalnie do każdej kolumny
            extra = available_w - total
            for i in range(num_cols):
                widths[i] += extra * (widths[i] / total)
        else:
            # Nie mieści się — skaluj proporcjonalnie
            ratio = available_w / total
            widths = [max(w * ratio, 10) for w in widths]

        # Korekta zaokrągleń — dopasuj do available_w
        diff = available_w - sum(widths)
        widths[0] += diff

        return widths

    def table(self, headers: list[str], rows: list[list[str]],
              col_widths: Optional[list[float]] = None):
        """Tabela z kolorowym nagłówkiem i naprzemiennymi wierszami.

        Gdy col_widths=None, szerokości obliczane automatycznie
        na podstawie treści (nagłówki + dane).
        """
        if not headers:
            return
        # Wymagaj miejsca na nagłówek + min. 2 wiersze
        self._ensure_space(30)

        available_w = self.w - self.l_margin - self.r_margin
        if col_widths is None:
            col_widths = self._auto_col_widths(headers, rows, available_w)

        # Nagłówek tabeli — kolor akcentowy
        self.set_font(self._font_name, style="B", size=9)
        self.set_fill_color(*self._accent)
        self.set_text_color(*COLOR_WHITE)
        for i, h in enumerate(headers):
            self.cell(w=col_widths[i], h=8, text=h, border=1, fill=True, align="C")
        self.ln()

        # Wiersze — naprzemienne tło
        self.set_font(self._font_name, size=9)
        self.set_text_color(*COLOR_TEXT)
        for row_idx, row in enumerate(rows):
            if row_idx % 2 == 0:
                self.set_fill_color(*COLOR_TABLE_ALT)
                fill = True
            else:
                fill = False
            for i, cell_text in enumerate(row):
                w = col_widths[i] if i < len(col_widths) else col_widths[-1]
                self.cell(w=w, h=7, text=self._strip_md(cell_text),
                          border=1, fill=fill)
            self.ln()

        self.ln(4)
        self._reset_font()

    def code_block(self, text: str):
        """Blok kodu — monospace na szarym tle."""
        self._ensure_space(20)
        self.ln(2)
        self.set_fill_color(*COLOR_CODE_BG)
        self.set_font(self._font_name, size=8)
        self.set_text_color(60, 60, 60)

        for line in text.split("\n"):
            self.set_x(self.l_margin + 4)
            self.cell(w=self.w - self.l_margin - self.r_margin - 8, h=5,
                      text=line, fill=True, new_x="LMARGIN", new_y="NEXT")
        self.ln(4)
        self._reset_font()

    # --- Markdown parser ---

    def from_markdown(self, path: str | Path) -> "BdosPdf":
        """Parsuj plik Markdown i wyrenderuj do PDF.

        Obsługuje: h1-h3, bold, listy (- i numerowane), tabele, blockquote, code blocks.
        """
        path = Path(path)
        text = path.read_text(encoding="utf-8")
        self.add_page()
        self._parse_md(text)
        return self

    def from_markdown_string(self, text: str) -> "BdosPdf":
        """Parsuj string Markdown i wyrenderuj do PDF."""
        self.add_page()
        self._parse_md(text)
        return self

    def _parse_md(self, text: str):
        """Parsuj markdown i renderuj elementy."""
        lines = text.split("\n")
        i = 0

        while i < len(lines):
            line = lines[i]

            # Pusta linia
            if not line.strip():
                i += 1
                continue

            # Nagłówek
            m = re.match(r"^(#{1,3})\s+(.+)", line)
            if m:
                level = len(m.group(1))
                self.heading(self._strip_md(m.group(2)), level=level)
                i += 1
                continue

            # Separator ---
            if re.match(r"^-{3,}\s*$", line):
                self.ln(2)
                self.set_draw_color(*COLOR_TABLE_ALT)
                y = self.get_y()
                self.line(self.l_margin, y, self.w - self.r_margin, y)
                self.ln(4)
                i += 1
                continue

            # Code block ```
            if line.strip().startswith("```"):
                code_lines = []
                i += 1
                while i < len(lines) and not lines[i].strip().startswith("```"):
                    code_lines.append(lines[i])
                    i += 1
                i += 1  # skip closing ```
                self.code_block("\n".join(code_lines))
                continue

            # Tabela (linia z |)
            if "|" in line and line.strip().startswith("|"):
                table_lines = []
                while i < len(lines) and "|" in lines[i] and lines[i].strip().startswith("|"):
                    table_lines.append(lines[i])
                    i += 1
                self._render_md_table(table_lines)
                continue

            # Blockquote
            if line.strip().startswith(">"):
                quote_lines = []
                while i < len(lines) and lines[i].strip().startswith(">"):
                    quote_lines.append(re.sub(r"^>\s*", "", lines[i]))
                    i += 1
                self.note(" ".join(quote_lines))
                continue

            # Lista numerowana (1. 2. 3.)
            if re.match(r"^\d+\.\s+", line):
                items = []
                while i < len(lines) and re.match(r"^\d+\.\s+", lines[i]):
                    items.append(re.sub(r"^\d+\.\s+", "", lines[i]))
                    i += 1
                self.numbered_list(items)
                continue

            # Lista z wcięciem (sub-items: 3 spacje + -)
            if re.match(r"^\s{2,}[-*]\s+", line):
                items = []
                while i < len(lines) and re.match(r"^\s{2,}[-*]\s+", lines[i]):
                    items.append(re.sub(r"^\s+[-*]\s+", "", lines[i]))
                    i += 1
                # Renderuj jako sub-list z dodatkowym wcięciem
                self._reset_font()
                for item in items:
                    self.set_x(self.l_margin + 10)
                    self.set_text_color(*COLOR_GRAY)
                    self.cell(w=4, h=6, text="-")
                    self.set_text_color(*COLOR_TEXT)
                    self.multi_cell(w=self.w - self.l_margin - self.r_margin - 14,
                                    h=6, text=item, markdown=True,
                                    new_x="LMARGIN", new_y="NEXT")
                    self.ln(1)
                self.ln(1)
                continue

            # Lista z - lub *
            if re.match(r"^[-*]\s+", line.strip()):
                items = []
                while i < len(lines) and re.match(r"^\s*[-*]\s+", lines[i]):
                    items.append(re.sub(r"^\s*[-*]\s+", "", lines[i]))
                    i += 1
                self.bullet_list(items)
                continue

            # Zwykły akapit — łącz kolejne linie tekstu
            para_lines = []
            while (i < len(lines)
                   and lines[i].strip()
                   and not re.match(r"^#{1,3}\s+", lines[i])
                   and not re.match(r"^-{3,}\s*$", lines[i])
                   and not lines[i].strip().startswith("```")
                   and not lines[i].strip().startswith(">")
                   and not re.match(r"^\d+\.\s+", lines[i])
                   and not re.match(r"^\s*[-*]\s+", lines[i])
                   and not ("|" in lines[i] and lines[i].strip().startswith("|"))):
                para_lines.append(lines[i])
                i += 1
            if para_lines:
                self.paragraph(" ".join(para_lines))

    def _render_md_table(self, lines: list[str]):
        """Renderuj tabelę MD (z |)."""
        def parse_row(line: str) -> list[str]:
            cells = line.strip().strip("|").split("|")
            return [c.strip() for c in cells]

        if len(lines) < 2:
            return

        headers = parse_row(lines[0])

        # Pomijamy separator (---) jeśli jest
        data_start = 1
        if len(lines) > 1 and re.match(r"^[\s|:-]+$", lines[1]):
            data_start = 2

        rows = [parse_row(l) for l in lines[data_start:]]

        # Wyrównaj kolumny
        for row in rows:
            while len(row) < len(headers):
                row.append("")

        self.table(headers, rows)

    def _strip_md(self, text: str) -> str:
        """Usuń formatowanie markdown z tekstu (**bold**, `code`)."""
        text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
        text = re.sub(r"`([^`]+)`", r"\1", text)
        return text

    def _reset_font(self):
        """Resetuj font do domyślnego."""
        self.set_font(self._font_name, size=10)
        self.set_text_color(*COLOR_TEXT)

    def save(self, path: str | Path):
        """Zapisz PDF do pliku."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.output(str(path))


def generate_report(
    title: str,
    subtitle: str,
    sections: list[dict],
    output_path: str | Path | None = None,
) -> Path:
    """Generuj PDF z listy sekcji — shortcut do budowania raportów.

    Args:
        title: Tytuł raportu (wyświetlany w nagłówku PDF i jako h1).
        subtitle: Podtytuł — np. okres, waluta (wyświetlany pod tytułem).
        sections: Lista sekcji. Każda sekcja to dict z kluczami:
            - type: "table" | "bullets" | "numbered" | "text" | "note" | "code"
            - heading (opcjonalne): tekst nagłówka przed sekcją
            - level (opcjonalne): poziom nagłówka 1-3, domyślnie 2
            - Dla type="table": headers (list[str]), rows (list[list[str]])
            - Dla type="bullets"/"numbered": items (list[str])
            - Dla type="text"/"note"/"code": content (str)
        output_path: Ścieżka docelowa. Domyślnie: raport.pdf w bieżącym katalogu.

    Returns:
        Ścieżka do wygenerowanego pliku.
    """
    if output_path is None:
        output_path = Path.cwd() / "raport.pdf"
    else:
        output_path = Path(output_path)

    pdf = BdosPdf(title=title)
    pdf.add_page()

    pdf.heading(title, level=1)
    pdf.paragraph(subtitle)

    for section in sections:
        # Nagłówek sekcji (opcjonalny)
        if "heading" in section:
            level = section.get("level", 2)
            pdf.heading(section["heading"], level=level)

        sec_type = section.get("type", "text")

        if sec_type == "table":
            headers = section.get("headers", [])
            rows = section.get("rows", [])
            col_widths = section.get("col_widths")
            if headers and rows:
                pdf.table(headers, rows, col_widths=col_widths)

        elif sec_type == "bullets":
            items = section.get("items", [])
            if items:
                pdf.bullet_list(items)

        elif sec_type == "numbered":
            items = section.get("items", [])
            if items:
                pdf.numbered_list(items)

        elif sec_type == "text":
            content = section.get("content", "")
            if content:
                pdf.paragraph(content)

        elif sec_type == "note":
            content = section.get("content", "")
            if content:
                pdf.note(content)

        elif sec_type == "code":
            content = section.get("content", "")
            if content:
                pdf.code_block(content)

    pdf.save(output_path)
    return output_path


def generate_onboarding(output_path: Optional[str | Path] = None) -> Path:
    """Generuj PDF onboardingowy z szablonu.

    Args:
        output_path: Ścieżka docelowa. Domyślnie: onboarding.pdf w bieżącym katalogu.

    Returns:
        Ścieżka do wygenerowanego pliku.
    """
    if output_path is None:
        output_path = Path.cwd() / "onboarding.pdf"
    else:
        output_path = Path(output_path)

    template = Path(__file__).parent.parent / "data" / "templates" / "onboarding.md"
    if not template.exists():
        raise FileNotFoundError(f"Brak szablonu: {template}")

    pdf = BdosPdf(title="Instrukcja instalacji")
    pdf.from_markdown(template)
    pdf.save(output_path)
    return output_path
