"""Testes estaticos da biblioteca DAX (tabela _Measures do modelo TMDL).

Nao executam DAX: verificam nomes, pastas, descricoes, regras de estilo
(DIVIDE em vez de `/`, TODAY/NOW so onde permitido) e se as referencias
`Tabela[Coluna]` e `[Medida]` apontam para objetos existentes. A conferencia
numerica contra o oraculo Python e feita no Power BI Desktop.
"""

import re
from pathlib import Path

import pytest

from tools.export_from_tmdl import parse_tmdl_measures

REPO_ROOT = Path(__file__).resolve().parents[2]
TABLES_DIR = REPO_ROOT / "powerbi/BacenFinancialIntelligence.SemanticModel/definition/tables"
MEASURES_FILE = TABLES_DIR / "_Measures.tmdl"

REQUIRED = {
    "00 Base": [
        "Last Date", "Current Value", "Previous Value", "Record Count",
        "Selected Change Type", "Selected Aggregation", "Monthly Value", "Is Complete Period",
    ],
    "10 Change": [
        "Abs Change", "Pct Change", "MoM Change", "YoY Change", "Period Comparison", "Change Unit",
        "Real Interest Rate ex-post", "Index Base 100",
    ],
    "20 Moving Averages": ["MA 3M", "MA 6M", "MA 12M"],
    "30 Cumulative": ["YTD Value", "12M Cumulative", "Period Cumulative"],
    "40 Statistics": [
        "Historical Max", "Historical Min", "Std Dev", "Coefficient of Variation", "Z-Score",
        "Is Outlier", "Volatility 12M", "Instability Rank",
    ],
    "50 Correlation": [
        "Comparison Value", "Pearson Correlation", "Correlation Pairs", "Correlation Warning",
    ],
    "60 Ranking": ["Rank by Pct Change", "Rank by Volatility"],
    "70 Narrative": ["Narrative Change", "Narrative Trend", "Narrative Volatility"],
    "80 Purchasing Power": ["Real Value of 100 BRL"],
    "90 Data Quality": [
        "Rows Loaded", "Missing Periods", "Days Since Last Observation", "Source Used",
        "Series With Issues", "Last Refresh",
    ],
}
ALLOWED_FOLDERS = set(REQUIRED)
CHANGE_TYPE_MEASURES = ["12M Cumulative", "YTD Value", "Period Cumulative", "Volatility 12M", "Change Unit"]
TODAY_ALLOWED = {"Days Since Last Observation", "Series With Issues", "Last Refresh"}


def _measures():
    return {m.name: m for m in parse_tmdl_measures(MEASURES_FILE)}


def _strip(expression: str) -> str:
    """Remove literais de texto ("" escapado) e comentarios // e -- da expressao."""
    out = re.sub(r'"(?:[^"]|"")*"', '""', expression)
    return "\n".join(re.split(r"//|--", line)[0] for line in out.split("\n"))


def _columns() -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    for path in TABLES_DIR.glob("*.tmdl"):
        text = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
        table = re.search(r"^table\s+('(?:[^']|'')*'|\S+)", text, flags=re.M).group(1).strip("'")
        names = re.findall(r"^\tcolumn\s+('(?:[^']|'')*'|[^\s=]+)", text, flags=re.M)
        result[table] = {n.strip("'").replace("''", "'") for n in names}
    return result


def _lineage_tags() -> dict[str, str]:
    """Nome da medida -> lineageTag do seu bloco (propriedade em 2 TABs)."""
    lines = MEASURES_FILE.read_bytes().decode("utf-8").replace("\r\n", "\n").split("\n")
    tags: dict[str, str] = {}
    current = None
    for line in lines:
        m = re.match(r"^\tmeasure\s+('(?:[^']|'')*'|[^\s=]+)", line)
        if m:
            current = m.group(1).strip("'")
            continue
        if line.startswith("\t") and not line.startswith("\t\t") and line.strip():
            current = None
        tag = re.match(r"^\t\tlineageTag:\s*(\S+)", line)
        if current and tag:
            tags[current] = tag.group(1)
    return tags


ALL_REQUIRED = [(folder, name) for folder, names in REQUIRED.items() for name in names]


@pytest.mark.parametrize("folder,name", ALL_REQUIRED)
def test_required_measure_exists_in_folder(folder, name):
    measures = _measures()
    assert name in measures, f"medida ausente: {name}"
    assert measures[name].display_folder == folder


def test_every_measure_has_folder_description_and_lineage_tag():
    tags = _lineage_tags()
    for name, m in _measures().items():
        assert m.display_folder in ALLOWED_FOLDERS, name
        assert m.description and len(m.description.strip()) > 20, name
        assert tags.get(name), name
        assert m.expression.strip(), name


def test_measure_names_are_unique():
    names = [m.name for m in parse_tmdl_measures(MEASURES_FILE)]
    assert len(names) == len(set(names))


@pytest.mark.parametrize("name", CHANGE_TYPE_MEASURES)
def test_change_type_aware_measures(name):
    assert "DimIndicador[ChangeType]" in _measures()[name].expression


@pytest.mark.parametrize("name", REQUIRED["30 Cumulative"])
def test_cumulative_measures_let_level_fall_through_to_blank(name):
    assert '"Level"' not in _measures()[name].expression


def test_today_and_now_only_where_allowed():
    for name, m in _measures().items():
        code = _strip(m.expression).upper()
        if re.search(r"\b(TODAY|NOW)\s*\(", code):
            assert name in TODAY_ALLOWED, name


def test_no_division_operator():
    for name, m in _measures().items():
        assert "/" not in _strip(m.expression), f"use DIVIDE em {name}"


def test_balanced_parentheses():
    for name, m in _measures().items():
        depth = 0
        for ch in _strip(m.expression):
            depth += {"(": 1, ")": -1}.get(ch, 0)
            assert depth >= 0, name
        assert depth == 0, name


def test_column_references_exist():
    columns = _columns()
    pattern = re.compile(r"('(?:[^']|'')+'|\b[A-Za-z_][A-Za-z0-9_]*)\[([^\]]+)\]")
    for name, m in _measures().items():
        for table, column in pattern.findall(_strip(m.expression)):
            table = table.strip("'").replace("''", "'")
            assert table in columns, f"{name}: tabela {table}"
            assert column in columns[table], f"{name}: {table}[{column}]"


def test_measure_references_exist():
    measures = _measures()
    # [Nome] sem tabela antes; colunas temporarias de ADDCOLUMNS usam o prefixo @.
    pattern = re.compile(r"(?<![\w'\]])\[([^\]]+)\]")
    for name, m in measures.items():
        for ref in pattern.findall(_strip(m.expression)):
            if ref.startswith("@"):
                continue
            assert ref in measures, f"{name}: [{ref}]"
