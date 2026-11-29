"""Constantes de layout e paleta do relatorio (fonte unica para tema e gerador)."""

PAGE_W, PAGE_H = 1280, 720
MARGIN, GUTTER, COLS = 24, 16, 12
NAV_W = 72

BG = "#0B1F2A"
SURFACE = "#12303D"
TEXT = "#E6EEF2"
TEXT_SECONDARY = "#9FB3BD"
NEUTRAL = "#8A9BA6"
# Paleta categorica validada (dataviz validate_palette, dark, superficie BG)
CATEGORICAL = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#0ca30c"]
UP = "#c98500"
DOWN = "#3987e5"

PAGES = [
    "Executive Overview",
    "Monetary Policy",
    "Banking and Credit",
    "Inflation and Purchasing Power",
    "Statistical Intelligence",
    "Data Quality and Sources",
]
HIDDEN_PAGES = ["Tooltip", "Series Explorer"]


def col_x(col: int) -> int:
    """Posicao X (px) da coluna 0-based na grade de 12 colunas apos a barra de navegacao."""
    width = _col_w()
    return NAV_W + MARGIN + col * (width + GUTTER)


def _col_w() -> float:
    usable = PAGE_W - NAV_W - 2 * MARGIN - (COLS - 1) * GUTTER
    return usable / COLS


def span_w(n: int) -> float:
    return n * _col_w() + (n - 1) * GUTTER
