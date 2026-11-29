"""Especificacao declarativa do relatorio: layout, paleta, paginas e visuais.

Fonte unica para o tema e para o gerador (tools/build_report.py), que traduz esta
especificacao em PBIR. Nada aqui conhece o formato JSON do Power BI.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

PAGE_W, PAGE_H = 1280, 720
MARGIN, GUTTER, COLS = 24, 16, 12
NAV_W = 72

BG = "#0B1F2A"
SURFACE = "#143545"
TEXT = "#F4F8FA"
TEXT_SECONDARY = "#C9D6DD"
GRID = "#2C4A5A"
BORDER = "#2F5568"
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


# --------------------------------------------------------------------------- campos e filtros

MEASURES = "_Measures"
SYNC_GROUP = "PeriodSync"
FIXED_PAGE_IDS = {"Executive Overview": "7dd6575324fbe7d0a3bd"}  # pagina criada no Desktop

# Codigos SGS (DimIndicador[CodigoSGS])
SELIC, SELIC_EFFECTIVE, IPCA, IPCA_12M, IGPM = 432, 1178, 433, 13522, 189
CREDIT, DELINQUENCY, CREDIT_RATE = 20539, 21082, 20714
DEMAND, SAVINGS, TIME_DEPOSITS, FX = 27790, 1835, 27805, 1
DEFAULT_INDICATOR = "Interest rate - Selic target"
METRIC_SELECTOR_MEASURES = ["Current Value", "YoY Change", "MA 12M", "12M Cumulative", "Z-Score"]
DEFAULT_COMPARISON = "Broad national consumer price index (IPCA) - in 12 months"


@dataclass(frozen=True)
class Field:
    kind: str  # "Column" ou "Measure"
    table: str
    name: str

    @property
    def ref(self) -> str:
        return f"{self.table}.{self.name}"


def col(table: str, name: str) -> Field:
    return Field("Column", table, name)


def mea(name: str) -> Field:
    return Field("Measure", MEASURES, name)


@dataclass(frozen=True)
class Filter:
    """Filtro em nivel de visual.

    kind: "codes" (CodigoSGS in valores), "not_zero" (medida diferente de zero),
    "is_true" (medida verdadeira), "last_months" (ultimos N meses da coluna de data).
    """

    kind: str
    field: Field
    values: tuple = ()


def codes(*values: int) -> Filter:
    return Filter("codes", col("DimIndicador", "CodigoSGS"), tuple(values))


@dataclass
class Visual:
    key: str
    type: str
    rect: tuple  # x, y, largura, altura
    roles: dict = field(default_factory=dict)  # papel -> [Field]
    title: str | None = None
    filters: list = field(default_factory=list)
    sort: tuple | None = None  # (Field, "Ascending" | "Descending")
    paragraphs: list = field(default_factory=list)  # textbox: (texto, estilo)
    tooltip: bool = False
    sync: str | None = None
    action: tuple | None = None  # ("PageNavigation", pagina) | ("Bookmark", pagina) | ("Back", None)
    selection: tuple | None = None  # (Field, valor) selecao inicial de slicer de lista
    mode: str | None = None  # slicer: "Between" ou "Dropdown"
    parameters: dict = field(default_factory=dict)  # papel -> coluna do parametro de campos
    style: str = "default"  # nav_active, nav, bar, ghost, ghost_button, panel, card_small, narrative


@dataclass
class Page:
    name: str
    kind: str  # "visible", "tooltip" ou "drillthrough"
    width: int
    height: int
    visuals: list
    background: str = BG


def stable_id(*parts: str) -> str:
    """Identificador de 20 hex derivado de texto: o relatorio gerado e reproduzivel."""
    return hashlib.sha1("/".join(parts).encode("utf-8")).hexdigest()[:20]


def page_id(name: str) -> str:
    return FIXED_PAGE_IDS.get(name) or stable_id("page", name)


def bookmark_id(page_name: str) -> str:
    return stable_id("bookmark", page_name)


# --------------------------------------------------------------------------- grade

TOP, BOTTOM = 80, PAGE_H - 16
PAGE_SUBTITLES = {
    "Executive Overview": "Key Brazilian macro indicators from the Central Bank open data service",
    "Monetary Policy": "Selic target and effective rate against inflation, and the resulting real interest rate",
    "Banking and Credit": "Credit stock, deposits, delinquency and average lending rates",
    "Inflation and Purchasing Power": "Monthly, trailing-year and year-to-date inflation, and what a real is worth over time",
    "Statistical Intelligence": "Correlation, moving averages, outliers and volatility across indicators",
    "Data Quality and Sources": "Freshness, coverage and origin of every series loaded into the model",
}

NAV_LABELS = {
    "Executive Overview": "Overview",
    "Monetary Policy": "Policy",
    "Banking and Credit": "Credit",
    "Inflation and Purchasing Power": "Inflation",
    "Statistical Intelligence": "Stats",
    "Data Quality and Sources": "Quality",
}


def cell(col_: int, span: int, y: float, h: float) -> tuple:
    """Retangulo (x, y, largura, altura) de `span` colunas a partir da coluna `col_`."""
    return (col_x(col_), y, span_w(span), h)


def stack(*heights: float | None, top: float = TOP, bottom: float = BOTTOM) -> list[tuple[float, float]]:
    """Linhas empilhadas (y, altura) com GUTTER entre elas; a altura None ocupa o que sobra."""
    fixed = sum(h for h in heights if h is not None) + GUTTER * (len(heights) - 1)
    flex = (bottom - top) - fixed
    assert sum(h is None for h in heights) <= 1 and flex >= 0
    rows, y = [], top
    for h in heights:
        h = flex if h is None else h
        rows.append((y, h))
        y += h + GUTTER
    return rows


def _chrome(page: str, title: str) -> list[Visual]:
    """Barra de navegacao (fundo + 6 botoes), titulo, reset de filtros e slicer de periodo."""
    visuals = [Visual("nav-bar", "textbox", (0, 0, NAV_W, PAGE_H), paragraphs=[("BACEN", "bar")], style="bar")]
    for i, target in enumerate(PAGES):
        visuals.append(Visual(
            f"nav-{i}", "actionButton", (8, 56 + i * 64, NAV_W - 16, 56), title=NAV_LABELS[target],
            action=("PageNavigation", target), style="nav_active" if target == page else "nav",
        ))
    visuals += [
        Visual("title", "textbox", cell(0, 7, 12, 60),
               paragraphs=[(title, "title"), (PAGE_SUBTITLES[title], "subtitle")], style="ghost"),
        Visual("reset", "actionButton", cell(7, 1, 22, 32), title="Reset filters",
               action=("Bookmark", page), style="ghost_button"),
        Visual("period", "slicer", cell(8, 4, 12, 56), roles={"Values": [col("DimCalendario", "Date")]},
               title="Period", sync=SYNC_GROUP, mode="Between"),
    ]
    return visuals


def _card(key, rect, title, measure, *flt, style="card") -> Visual:
    return Visual(key, "card", rect, roles={"Values": [measure]}, title=title, filters=list(flt), style=style)


def _line(key, rect, title, measures, *flt, series=True, tooltip=False) -> Visual:
    roles = {"Category": [col("DimCalendario", "MonthStart")], "Y": list(measures)}
    if series:
        roles["Series"] = [col("DimIndicador", "Name")]
    return Visual(key, "lineChart", rect, roles=roles, title=title, filters=list(flt),
                  sort=(col("DimCalendario", "MonthStart"), "Ascending"), tooltip=tooltip)


def _columns(key, rect, title, measure, *flt) -> Visual:
    return Visual(key, "clusteredColumnChart", rect,
                  roles={"Category": [col("DimCalendario", "MonthStart")], "Y": [measure]},
                  title=title, filters=list(flt), sort=(col("DimCalendario", "MonthStart"), "Ascending"))


def _table(key, rect, title, fields, *flt, sort=None) -> Visual:
    return Visual(key, "tableEx", rect, roles={"Values": list(fields)}, title=title, filters=list(flt), sort=sort)


def _executive_overview() -> Page:
    r1, r2, r3, r4 = stack(104, 88, 200, None)
    n = lambda i: cell(3 * i, 3, r1[0], r1[1])  # noqa: E731
    m = lambda i: cell(3 * i, 3, r2[0], r2[1])  # noqa: E731
    narrative_h = (r3[1] - GUTTER) / 2
    visuals = _chrome("Executive Overview", "Executive Overview") + [
        _card("selic", n(0), "Selic target (% a.a.)", mea("Current Value"), codes(SELIC)),
        _card("ipca12", n(1), "IPCA in 12 months (%)", mea("Current Value"), codes(IPCA_12M)),
        _card("credit-yoy", n(2), "Credit growth, 12 months (%)", mea("YoY Change"), codes(CREDIT)),
        _card("fx", n(3), "US dollar (R$/US$)", mea("Current Value"), codes(FX)),
        _card("demand", m(0), "Demand deposits (R$ thousand)", mea("Current Value"), codes(DEMAND), style="card_small"),
        _card("savings", m(1), "Savings deposits (R$ thousand)", mea("Current Value"), codes(SAVINGS), style="card_small"),
        _card("time", m(2), "Time deposits (R$ thousand)", mea("Current Value"), codes(TIME_DEPOSITS), style="card_small"),
        _card("refresh", m(3), "Last refresh", mea("Last Refresh"), style="card_small"),
        _line("selic-vs-ipca", cell(0, 8, r3[0], r3[1]), "Selic target and IPCA in 12 months",
              [mea("Monthly Value")], codes(SELIC, IPCA_12M), tooltip=True),
        _card("narrative-change", cell(8, 4, r3[0], narrative_h), "What changed", mea("Narrative Change"),
              codes(SELIC), style="narrative"),
        _card("narrative-trend", cell(8, 4, r3[0] + narrative_h + GUTTER, narrative_h), "Trend", mea("Narrative Trend"),
              codes(SELIC), style="narrative"),
        _table("trend-table", cell(0, 12, r4[0], r4[1]), "Indicator trends", [
            col("DimIndicador", "Name"), mea("Current Value"), mea("MoM Change"), mea("YoY Change"),
            mea("Rank by Pct Change"),
        ], sort=(col("DimIndicador", "Name"), "Ascending")),
    ]
    return Page("Executive Overview", "visible", PAGE_W, PAGE_H, visuals)


def _monetary_policy() -> Page:
    r1, r2, r3 = stack(96, 224, None)
    n = lambda i: cell(3 * i, 3, r1[0], r1[1])  # noqa: E731
    visuals = _chrome("Monetary Policy", "Monetary Policy") + [
        _card("selic", n(0), "Selic target (% a.a.)", mea("Current Value"), codes(SELIC)),
        _card("selic-effective", n(1), "Selic, annualized (% a.a.)", mea("Current Value"), codes(SELIC_EFFECTIVE)),
        _card("real-rate", n(2), "Real interest rate, ex-post (p.p.)", mea("Real Interest Rate ex-post")),
        _card("selic-change", n(3), "Last target change (p.p.)", mea("Abs Change"), codes(SELIC)),
        _line("target-vs-effective", cell(0, 8, r2[0], r2[1]), "Selic target and effective rate",
              [mea("Monthly Value")], codes(SELIC, SELIC_EFFECTIVE), tooltip=True),
        _table("target-changes", cell(8, 4, r2[0], r2[1]), "Changes of the Selic target",
               [col("DimCalendario", "YearMonth"), mea("Abs Change")], codes(SELIC),
               Filter("not_zero", mea("Abs Change")), sort=(col("DimCalendario", "YearMonth"), "Descending")),
        _line("selic-vs-ipca", cell(0, 6, r3[0], r3[1]), "Selic target and IPCA in 12 months",
              [mea("Monthly Value")], codes(SELIC, IPCA_12M), tooltip=True),
        _line("real-rate-line", cell(6, 6, r3[0], r3[1]), "Real interest rate, ex-post (p.p.)",
              [mea("Real Interest Rate ex-post")], series=False),
    ]
    return Page("Monetary Policy", "visible", PAGE_W, PAGE_H, visuals)


def _banking_and_credit() -> Page:
    r1, r2, r3 = stack(96, 232, None)
    n = lambda i: cell(3 * i, 3, r1[0], r1[1])  # noqa: E731
    visuals = _chrome("Banking and Credit", "Banking and Credit") + [
        _card("credit", n(0), "Credit outstanding (R$ million)", mea("Current Value"), codes(CREDIT)),
        _card("credit-yoy", n(1), "Credit growth, 12 months (%)", mea("YoY Change"), codes(CREDIT)),
        _card("delinquency", n(2), "Delinquency, loans overdue (%)", mea("Current Value"), codes(DELINQUENCY)),
        _card("credit-rate", n(3), "Avg. new credit rate (% a.a.)", mea("Current Value"), codes(CREDIT_RATE)),
        _line("credit-line", cell(0, 4, r2[0], r2[1]), "Credit outstanding (R$ million)",
              [mea("Monthly Value")], codes(CREDIT), tooltip=True),
        _line("deposits-line", cell(4, 4, r2[0], r2[1]), "Deposits (R$ thousand)",
              [mea("Monthly Value")], codes(DEMAND, SAVINGS, TIME_DEPOSITS), tooltip=True),
        _line("delinquency-rate", cell(8, 4, r2[0], r2[1]), "Delinquency and new credit rate (%)",
              [mea("Monthly Value")], codes(DELINQUENCY, CREDIT_RATE), tooltip=True),
        _line("base-100", cell(0, 6, r3[0], r3[1]), "Credit and deposits, index (start of period = 100)",
              [mea("Index Base 100")], codes(CREDIT, DEMAND, SAVINGS, TIME_DEPOSITS), tooltip=True),
        _columns("credit-yoy-columns", cell(6, 6, r3[0], r3[1]), "Credit growth, 12 months (%)",
                 mea("YoY Change"), codes(CREDIT)),
    ]
    return Page("Banking and Credit", "visible", PAGE_W, PAGE_H, visuals)


def _inflation() -> Page:
    r1, r2, r3 = stack(96, 232, None)
    n = lambda i: cell(3 * i, 3, r1[0], r1[1])  # noqa: E731
    visuals = _chrome("Inflation and Purchasing Power", "Inflation and Purchasing Power") + [
        _card("ipca", n(0), "IPCA, latest month (%)", mea("Current Value"), codes(IPCA)),
        _card("ipca12", n(1), "IPCA in 12 months (%)", mea("Current Value"), codes(IPCA_12M)),
        _card("ipca-ytd", n(2), "IPCA, year to date (%)", mea("YTD Value"), codes(IPCA)),
        _card("real-value", n(3), "Real value of R$ 100 (start)", mea("Real Value of 100 BRL"),
              codes(IPCA)),
        _columns("ipca-columns", cell(0, 6, r2[0], r2[1]), "IPCA, monthly (%)", mea("Monthly Value"), codes(IPCA)),
        _line("ipca12-line", cell(6, 6, r2[0], r2[1]), "IPCA in 12 months (%)", [mea("Monthly Value")],
              codes(IPCA_12M), series=False),
        Visual("ipca-matrix", "pivotTable", cell(0, 6, r3[0], r3[1]), title="IPCA by year and month (%)", roles={
            "Rows": [col("DimCalendario", "Year")], "Columns": [col("DimCalendario", "MonthShort")],
            "Values": [mea("Monthly Value")],
        }, filters=[codes(IPCA)]),
        _line("igpm-vs-ipca", cell(6, 6, r3[0], r3[1]), "IGP-M and IPCA, monthly (%)", [mea("Monthly Value")],
              codes(IPCA, IGPM), tooltip=True),
    ]
    return Page("Inflation and Purchasing Power", "visible", PAGE_W, PAGE_H, visuals)


def _statistical_intelligence() -> Page:
    r1, r2, r3, r4 = stack(84, 84, 200, None)
    n = lambda i: cell(3 * i, 3, r2[0], r2[1])  # noqa: E731
    visuals = _chrome("Statistical Intelligence", "Statistical Intelligence") + [
        Visual("slicer-indicator", "slicer", cell(0, 4, r1[0], r1[1]), roles={"Values": [col("DimIndicador", "Name")]},
               title="Indicator", mode="Dropdown", selection=(col("DimIndicador", "Name"), DEFAULT_INDICATOR)),
        Visual("slicer-comparison", "slicer", cell(4, 4, r1[0], r1[1]),
               roles={"Values": [col("DimIndicadorComparacao", "Name")]}, title="Compare with", mode="Dropdown",
               selection=(col("DimIndicadorComparacao", "Name"), DEFAULT_COMPARISON)),
        Visual("slicer-metric", "slicer", cell(8, 4, r1[0], r1[1]),
               roles={"Values": [col("Metric Selector", "Metric Selector")]}, title="Metric", mode="Dropdown",
               selection=(col("Metric Selector", "Metric Selector"), "Current Value")),
        _card("pearson", n(0), "Pearson correlation", mea("Pearson Correlation")),
        _card("pairs", n(1), "Months compared", mea("Correlation Pairs")),
        _card("warning", n(2), "Reading note", mea("Correlation Warning"), style="narrative"),
        _card("zscore", n(3), "Z-score of the latest month", mea("Z-Score")),
        Visual("scatter", "scatterChart", cell(0, 4, r3[0], r3[1]), title="Indicator versus comparison, by month", roles={
            "Category": [col("DimCalendario", "YearMonth")], "X": [mea("Monthly Value")],
            "Y": [mea("Comparison Value")],
        }),
        _line("moving-averages", cell(4, 4, r3[0], r3[1]), "Monthly value and moving averages",
              [mea("Monthly Value"), mea("MA 3M"), mea("MA 6M"), mea("MA 12M")], series=False),
        _line("bands", cell(8, 4, r3[0], r3[1]), "Monthly value against its historical range",
              [mea("Monthly Value"), mea("Historical Mean"), mea("Historical Max"), mea("Historical Min")],
              series=False),
        _table("outliers", cell(0, 4, r4[0], r4[1]), "Outlier months", [
            col("DimCalendario", "YearMonth"), mea("Monthly Value"), mea("Z-Score"), mea("Is Outlier"),
        ], Filter("is_true", mea("Is Outlier")), sort=(col("DimCalendario", "YearMonth"), "Descending")),
        _table("instability", cell(4, 4, r4[0], r4[1]), "Instability ranking by year", [
            col("DimCalendario", "Year"), mea("Avg Volatility 12M"), mea("Instability Rank"),
        ], sort=(mea("Instability Rank"), "Ascending")),
        Visual("metric-explorer", "lineChart", cell(8, 4, r4[0], r4[1]), title="Metric explorer", roles={
            "Category": [col("DimCalendario", "MonthStart")], "Y": [mea(name) for name in METRIC_SELECTOR_MEASURES],
        }, parameters={"Y": col("Metric Selector", "Metric Selector Fields")},
            sort=(col("DimCalendario", "MonthStart"), "Ascending")),
    ]
    return Page("Statistical Intelligence", "visible", PAGE_W, PAGE_H, visuals)


METHODOLOGY = (
    "Values come from the Time Series Management System of the Central Bank of Brazil. "
    "Daily series are reduced to one value per month by the rule of each indicator: last observation, "
    "average or sum. When the interface is unavailable, a saved snapshot is used and the table shows it. "
    "Statistics are descriptive; correlation does not imply causation."
)


def _data_quality() -> Page:
    r1, r2, r3 = stack(88, 240, None)
    n = lambda i: cell(3 * i, 3, r1[0], r1[1])  # noqa: E731
    visuals = _chrome("Data Quality and Sources", "Data Quality and Sources") + [
        _card("issues", n(0), "Series with issues", mea("Series With Issues")),
        _card("refresh", n(1), "Last refresh", mea("Last Refresh")),
        _card("rows", n(2), "Rows loaded", mea("Rows Loaded")),
        _card("records", n(3), "Rows in the selected period", mea("Record Count")),
        _table("health", cell(0, 12, r2[0], r2[1]), "Series health", [
            col("DimIndicador", "Name"), col("DimIndicador", "CodigoSGS"), col("DimIndicador", "Periodicity"),
            mea("Rows Loaded"), mea("Last Date"), mea("Days Since Last Observation"), mea("Source Used"),
            mea("Missing Periods"),
        ], sort=(col("DimIndicador", "Name"), "Ascending")),
        _table("ingestion-log", cell(0, 4, r3[0], r3[1]), "Last ingestion", [
            col("LogIngestao", "Name"), col("LogIngestao", "Origem"), col("LogIngestao", "Linhas"),
            col("LogIngestao", "UltimaData"), col("LogIngestao", "DataHoraRefresh"),
        ], sort=(col("LogIngestao", "Name"), "Ascending")),
        _table("sources", cell(4, 4, r3[0], r3[1]), "Sources", [
            col("DimFonte", "Institution"), col("DimFonte", "System"), col("DimFonte", "URL"),
            col("DimFonte", "License"),
        ], sort=(col("DimFonte", "Institution"), "Ascending")),
        Visual("methodology", "textbox", cell(8, 4, r3[0], r3[1]),
               paragraphs=[("Method", "heading"), (METHODOLOGY, "body")], style="panel"),
    ]
    return Page("Data Quality and Sources", "visible", PAGE_W, PAGE_H, visuals)


def _tooltip() -> Page:
    w, h = 320, 240
    visuals = [
        Visual("summary", "multiRowCard", (8, 8, w - 16, 88), roles={"Values": [
            col("DimIndicador", "Name"), mea("Current Value"), mea("MoM Change"), mea("YoY Change"),
        ]}),
        Visual("mini-line", "lineChart", (8, 104, w - 16, h - 112), title="Last 24 months", roles={
            "Category": [col("DimCalendario", "MonthStart")], "Y": [mea("Monthly Value")],
        }, filters=[Filter("last_months", col("DimCalendario", "Date"), (24,))],
            sort=(col("DimCalendario", "MonthStart"), "Ascending")),
    ]
    return Page("Tooltip", "tooltip", w, h, visuals, background=SURFACE)


def _series_explorer() -> Page:
    r1, r2 = stack(88, None)
    visuals = [
        Visual("title", "textbox", cell(0, 4, 16, 44), paragraphs=[("Series Explorer", "title")], style="ghost"),
        Visual("selected", "multiRowCard", cell(4, 6, 12, 56), roles={"Values": [col("DimIndicador", "Name")]}),
        Visual("back", "actionButton", cell(10, 2, 22, 32), title="Back", action=("Back", None), style="ghost_button"),
        _card("current", cell(0, 3, r1[0], r1[1]), "Latest value", mea("Current Value")),
        _card("mom", cell(3, 3, r1[0], r1[1]), "Change on the previous month", mea("MoM Change")),
        _card("yoy", cell(6, 3, r1[0], r1[1]), "Change on the same month last year", mea("YoY Change")),
        _card("last-date", cell(9, 3, r1[0], r1[1]), "Latest observation", mea("Last Date")),
        _line("history", cell(0, 8, r2[0], r2[1]), "Full history", [mea("Monthly Value")], series=False),
        _table("history-table", cell(8, 4, r2[0], r2[1]), "Monthly history", [
            col("DimCalendario", "YearMonth"), mea("Monthly Value"), mea("MoM Change"), mea("YoY Change"),
        ], sort=(col("DimCalendario", "YearMonth"), "Descending")),
    ]
    return Page("Series Explorer", "drillthrough", PAGE_W, PAGE_H, visuals)


def pages() -> list[Page]:
    """Seis paginas visiveis (na ordem de PAGES) e as duas ocultas."""
    result = [
        _executive_overview(), _monetary_policy(), _banking_and_credit(), _inflation(),
        _statistical_intelligence(), _data_quality(), _tooltip(), _series_explorer(),
    ]
    assert [p.name for p in result] == PAGES + HIDDEN_PAGES
    return result
