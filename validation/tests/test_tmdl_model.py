"""Testes estruturais do projeto Power BI (PBIP) em powerbi/.

O modelo semantico e TMDL e o relatorio e PBIR. As convencoes (TAB, CRLF,
lineageTag em todo objeto, versoes de schema) seguem o PBIP de referencia
gravado pelo Power BI Desktop do autor.
"""

import json
import re
import uuid
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
PBI_DIR = REPO_ROOT / "powerbi"
PQ_DIR = REPO_ROOT / "powerquery"
PROJECT = "BacenFinancialIntelligence"
SM_DIR = PBI_DIR / f"{PROJECT}.SemanticModel"
RPT_DIR = PBI_DIR / f"{PROJECT}.Report"
DEF_DIR = SM_DIR / "definition"
TABLES_DIR = DEF_DIR / "tables"

TABLE_COLUMNS = {
    "DimIndicador": [
        "IndicadorID", "CodigoSGS", "Name", "NomePT", "Category", "Unit",
        "Periodicity", "AggregationType", "ChangeType", "SeriesStart",
        "Description", "FonteID", "VerifiedOn",
    ],
    "DimFonte": ["FonteID", "Institution", "System", "URL", "License"],
    "FatoIndicadores": ["Data", "Valor", "IndicadorID", "Origem"],
    "LogIngestao": ["IndicadorID", "Name", "Origem", "Linhas", "UltimaData", "DataHoraRefresh"],
    "DimCalendario": [
        "Date", "Year", "Quarter", "QuarterNumber", "Month", "MonthName",
        "MonthShort", "Semester", "YearMonth", "YearMonthKey", "MonthStart", "Weekday",
        "IsBusinessDay", "Government",
    ],
    "DimIndicadorComparacao": ["IndicadorID", "Name", "Category"],
    "Metric Selector": ["Metric Selector", "Metric Selector Fields", "Metric Selector Order"],
    "_Measures": ["Dummy"],
}
M_TABLES = {
    "DimIndicador": "20_DimIndicador.pq",
    "DimFonte": "21_DimFonte.pq",
    "FatoIndicadores": "40_FatoIndicadores.pq",
    "LogIngestao": "41_LogIngestao.pq",
}
CALCULATED_TABLES = ["DimCalendario", "DimIndicadorComparacao", "_Measures"]
PARAMETERS = [
    "pBaseUrl", "pDataInicio", "pDataFim", "pUsarFallbackCSV",
    "pCaminhoSnapshot", "pCaminhoSeed", "qDataFimPadrao",
]
FUNCTIONS = {
    "fnGetSGS": "10_fnGetSGS.pq",
    "fnGetSnapshot": "11_fnGetSnapshot.pq",
    "fnGetSerie": "12_fnGetSerie.pq",
    "fnLerSeedIndicador": "13_fnLerSeedIndicador.pq",
}
EXPECTED_RELATIONSHIPS = {
    # (lado muitos = fromColumn, lado um = toColumn)
    ("FatoIndicadores.Data", "DimCalendario.Date"),
    ("FatoIndicadores.IndicadorID", "DimIndicador.IndicadorID"),
    ("LogIngestao.IndicadorID", "DimIndicador.IndicadorID"),
    ("DimIndicador.FonteID", "DimFonte.FonteID"),
}
HIDDEN_COLUMNS = {
    ("FatoIndicadores", "IndicadorID"),
    ("DimIndicador", "FonteID"),
    ("LogIngestao", "IndicadorID"),
    ("_Measures", "Dummy"),
    ("Metric Selector", "Metric Selector Fields"),
    ("Metric Selector", "Metric Selector Order"),
}
SORT_BY = {
    ("DimCalendario", "MonthName"): "Month",
    ("DimCalendario", "YearMonth"): "YearMonthKey",
    ("DimCalendario", "Quarter"): "QuarterNumber",
}
DIMENSION_TABLES = ["DimIndicador", "DimFonte", "DimCalendario", "DimIndicadorComparacao", "LogIngestao"]

REQUIRED_FILES = [
    f"{PROJECT}.pbip",
    ".gitignore",
    f"{PROJECT}.SemanticModel/.platform",
    f"{PROJECT}.SemanticModel/definition.pbism",
    f"{PROJECT}.SemanticModel/definition/database.tmdl",
    f"{PROJECT}.SemanticModel/definition/model.tmdl",
    f"{PROJECT}.SemanticModel/definition/expressions.tmdl",
    f"{PROJECT}.SemanticModel/definition/relationships.tmdl",
    f"{PROJECT}.SemanticModel/definition/cultures/en-US.tmdl",
    f"{PROJECT}.Report/.platform",
    f"{PROJECT}.Report/definition.pbir",
    f"{PROJECT}.Report/definition/version.json",
    f"{PROJECT}.Report/definition/report.json",
    f"{PROJECT}.Report/definition/pages/pages.json",
    f"{PROJECT}.Report/StaticResources/SharedResources/BaseThemes/Fluent2-CY26SU10.json",
] + [f"{PROJECT}.SemanticModel/definition/tables/{t}.tmdl" for t in TABLE_COLUMNS]

SCHEMA_BASE = "https://developer.microsoft.com/json-schemas/fabric/"
EXPECTED_SCHEMAS = {
    ".platform": SCHEMA_BASE + "gitIntegration/platformProperties/2.0.0/schema.json",
    "version.json": SCHEMA_BASE + "item/report/definition/versionMetadata/1.0.0/schema.json",
    "report.json": SCHEMA_BASE + "item/report/definition/report/3.3.0/schema.json",
    "pages.json": SCHEMA_BASE + "item/report/definition/pagesMetadata/1.1.0/schema.json",
    "page.json": SCHEMA_BASE + "item/report/definition/page/2.1.0/schema.json",
}


# --------------------------------------------------------------------------- helpers


def _text(path: Path) -> str:
    """Conteudo com CRLF normalizado para LF (os arquivos sao CRLF)."""
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def _tmdl_files():
    return sorted(SM_DIR.rglob("*.tmdl"))


def _json_files():
    names = ("*.json", "*.pbip", "*.pbir", "*.pbism", ".platform")
    return sorted({p for pattern in names for p in PBI_DIR.rglob(pattern)})


def _table_text(table: str) -> str:
    return _text(TABLES_DIR / f"{table}.tmdl")


def _blocks(text: str, keyword: str, level: int) -> dict:
    """Mapeia o nome de cada objeto `keyword <nome>` declarado no nivel de
    indentacao `level` para as linhas do seu bloco (sem a declaracao)."""
    prefix = "\t" * level + keyword + " "
    lines = text.split("\n")
    result = {}
    for i, line in enumerate(lines):
        if not line.startswith(prefix):
            continue
        name = line[len(prefix):].split(" =")[0].strip().strip("'")
        body = []
        for nxt in lines[i + 1:]:
            if nxt.strip() and not nxt.startswith("\t" * (level + 1)):
                break
            body.append(nxt)
        result[name] = body
    return result


def _props(body, level: int) -> dict:
    """Propriedades `chave: valor` (ou booleanas `chave`) de um bloco, no nivel dado."""
    prefix = "\t" * level
    props = {}
    for line in body:
        if not line.startswith(prefix) or line.startswith(prefix + "\t"):
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith(("annotation", "///", "variation")):
            continue
        key, _, value = stripped.partition(":")
        if " " in key or "=" in key:
            continue
        props[key] = value.strip()
    return props


def _has_description(text: str, keyword: str, name: str, level: int) -> bool:
    lines = text.split("\n")
    decl = re.compile("^" + "\t" * level + re.escape(keyword) + " '?" + re.escape(name) + r"'?( =|$)")
    for i, line in enumerate(lines):
        if decl.match(line):
            return i > 0 and lines[i - 1].startswith("\t" * level + "/// ") and len(lines[i - 1].strip()) > 10
    return False


def _pq_body(name: str) -> str:
    """Corpo M de um arquivo .pq sem o cabecalho de comentarios."""
    lines = (PQ_DIR / name).read_text(encoding="utf-8").split("\n")
    start = next(i for i, line in enumerate(lines) if line.strip() and not line.startswith("//"))
    return "\n".join(lines[start:]).rstrip("\n")


def _multiline_source(body, prop_level: int, marker: str) -> str:
    """Extrai a expressao multilinha que segue `marker` (ex.: `source =`),
    removendo o prefixo de indentacao (prop_level + 2 tabs, como o Desktop)."""
    prefix = "\t" * (prop_level + 2)
    start = next(i for i, line in enumerate(body) if line == "\t" * prop_level + marker)
    out = []
    for line in body[start + 1:]:
        if line.strip() and not line.startswith(prefix):
            break
        out.append(line[len(prefix):] if line.startswith(prefix) else line.strip("\t"))
    return "\n".join(out).rstrip("\n")


def _expressions() -> dict:
    text = _text(DEF_DIR / "expressions.tmdl")
    result = {}
    lines = text.split("\n")
    for i, line in enumerate(lines):
        m = re.match(r"^expression (\w+) =(.*)$", line)
        if not m:
            continue
        body = []
        for nxt in lines[i + 1:]:
            if nxt.strip() and not nxt.startswith("\t"):
                break
            body.append(nxt)
        result[m.group(1)] = (m.group(2).strip(), body)
    return result


def _relationships():
    rels = _blocks(_text(DEF_DIR / "relationships.tmdl"), "relationship", 0)
    return {rid: _props(body, 1) for rid, body in rels.items()}


# --------------------------------------------------------------------------- existencia


@pytest.mark.parametrize("rel", REQUIRED_FILES)
def test_file_exists(rel):
    assert (PBI_DIR / rel).is_file(), rel


def test_report_opens_on_executive_overview():
    # paginas completas e visuais: validation/tests/test_report_definition.py
    pages = json.loads(_text(RPT_DIR / "definition/pages/pages.json"))
    page_id = pages["pageOrder"][0]
    assert re.fullmatch(r"[0-9a-f]{20}", page_id)
    assert pages["activePageName"] == page_id
    page = json.loads(_text(RPT_DIR / f"definition/pages/{page_id}/page.json"))
    assert page["name"] == page_id
    assert page["displayName"] == "Executive Overview"
    assert (page["width"], page["height"], page["displayOption"]) == (1280, 720, "FitToPage")


def test_no_diagram_layout_or_local_cache_committed():
    assert not (SM_DIR / "diagramLayout.json").exists()
    assert not list(PBI_DIR.rglob("cache.abf"))
    assert not list(PBI_DIR.rglob("localSettings.json"))


def test_gitignore_covers_local_files():
    text = _text(PBI_DIR / ".gitignore")
    for pattern in ("cache.abf", "localSettings.json"):
        assert pattern in text


# --------------------------------------------------------------------------- formato


@pytest.mark.parametrize("path", _tmdl_files(), ids=lambda p: p.name)
def test_tmdl_uses_crlf_and_tab_indentation(path):
    raw = path.read_bytes()
    assert raw.endswith(b"\r\n")
    assert b"\n" not in raw.replace(b"\r\n", b"")
    assert b"\r" not in raw.replace(b"\r\n", b"")
    for line in raw.decode("utf-8").split("\r\n"):
        assert not line.startswith(" "), f"indentacao com espaco: {line!r}"


@pytest.mark.parametrize("path", _json_files(), ids=lambda p: p.name)
def test_json_files_parse_and_use_crlf(path):
    raw = path.read_bytes()
    assert b"\n" not in raw.replace(b"\r\n", b"")
    json.loads(raw.decode("utf-8"))


@pytest.mark.parametrize("path", _json_files(), ids=lambda p: p.name)
def test_json_schema_versions_match_reference(path):
    data = json.loads(_text(path))
    if path.name in EXPECTED_SCHEMAS:
        assert data["$schema"] == EXPECTED_SCHEMAS[path.name]


def test_artifact_versions_match_reference():
    assert json.loads(_text(SM_DIR / "definition.pbism"))["version"] == "4.2"
    assert json.loads(_text(RPT_DIR / "definition.pbir"))["version"] == "4.0"
    assert json.loads(_text(RPT_DIR / "definition/version.json"))["version"] == "2.0.0"
    for folder, kind in ((SM_DIR, "SemanticModel"), (RPT_DIR, "Report")):
        platform = json.loads(_text(folder / ".platform"))
        assert platform["metadata"] == {"type": kind, "displayName": PROJECT}
        uuid.UUID(platform["config"]["logicalId"], version=4)


def test_report_theme_resource_present():
    report = json.loads(_text(RPT_DIR / "definition/report.json"))
    item = report["resourcePackages"][0]["items"][0]
    theme = RPT_DIR / "StaticResources/SharedResources" / item["path"]
    assert theme.is_file()
    assert report["themeCollection"]["baseTheme"]["name"] == item["name"]


def test_lineage_tags_are_unique_uuids():
    tags = []
    for path in _tmdl_files():
        tags += re.findall(r"^\t*lineageTag: (.+)$", _text(path), flags=re.M)
    assert tags
    for tag in tags:
        uuid.UUID(tag)
    assert len(tags) == len(set(tags))


def test_every_object_has_lineage_tag():
    for table in TABLE_COLUMNS:
        text = _table_text(table)
        assert "lineageTag" in _props(_blocks(text, "table", 0)[table], 1), table
        for kind in ("column", "measure"):
            for name, body in _blocks(text, kind, 1).items():
                assert "lineageTag" in _props(body, 2), f"{table}.{name}"
    for name, (_, body) in _expressions().items():
        assert "lineageTag" in _props(body, 1), name


def test_no_co_authored_lines():
    for path in PBI_DIR.rglob("*"):
        if path.is_file():
            assert b"Co-Authored" not in path.read_bytes(), path


# --------------------------------------------------------------------------- pbip / pbir


def test_pbip_references_report():
    pbip = json.loads(_text(PBI_DIR / f"{PROJECT}.pbip"))
    assert pbip["artifacts"] == [{"report": {"path": f"{PROJECT}.Report"}}]


def test_pbir_references_semantic_model_by_relative_path():
    pbir = json.loads(_text(RPT_DIR / "definition.pbir"))
    assert pbir["datasetReference"] == {"byPath": {"path": f"../{PROJECT}.SemanticModel"}}


# --------------------------------------------------------------------------- database / model


def test_database_and_model_settings():
    assert "\tcompatibilityLevel: 1606" in _text(DEF_DIR / "database.tmdl")
    model = _text(DEF_DIR / "model.tmdl")
    assert model.startswith("model Model\n")
    assert "\tculture: en-US\n" in model
    assert "\tsourceQueryCulture: pt-BR\n" in model
    assert "annotation __PBI_TimeIntelligenceEnabled = 0\n" in model
    assert "ref cultureInfo en-US\n" in model
    assert "cultureInfo en-US" in _text(DEF_DIR / "cultures/en-US.tmdl")


def test_model_refs_every_table_file():
    model = _text(DEF_DIR / "model.tmdl")
    refs = {r.strip("'") for r in re.findall(r"^ref table (.+)$", model, flags=re.M)}
    files = {p.stem for p in TABLES_DIR.glob("*.tmdl")}
    assert refs == files == set(TABLE_COLUMNS)


def test_model_query_order_lists_all_m_queries():
    model = _text(DEF_DIR / "model.tmdl")
    m = re.search(r"^annotation PBI_QueryOrder = (\[.*\])$", model, flags=re.M)
    assert m
    order = json.loads(m.group(1))
    assert set(order) == set(PARAMETERS) | set(FUNCTIONS) | set(M_TABLES)
    for table in ("DimIndicador", "FatoIndicadores"):
        assert order.index(table) < order.index("LogIngestao")


# --------------------------------------------------------------------------- tabelas


@pytest.mark.parametrize("table", TABLE_COLUMNS)
def test_table_declares_expected_columns(table):
    text = _table_text(table)
    declared = f"'{table}'" if " " in table else table
    assert text.startswith(f"table {declared}\n") or f"\ntable {declared}\n" in text
    assert list(_blocks(text, "column", 1)) == TABLE_COLUMNS[table]


@pytest.mark.parametrize("table", M_TABLES)
def test_m_partition_matches_powerquery_file(table):
    body = _blocks(_table_text(table), "partition", 1)
    assert list(body) == [table]
    assert body[table][0] == "\t\tmode: import"
    assert _multiline_source(body[table], 2, "source =") == _pq_body(M_TABLES[table])
    assert f"\tpartition {table} = m\n" in _table_text(table)


@pytest.mark.parametrize("table", M_TABLES)
def test_m_table_columns_have_types_and_source(table):
    for name, body in _blocks(_table_text(table), "column", 1).items():
        props = _props(body, 2)
        assert props.get("sourceColumn") == name
        assert props.get("dataType") in {"int64", "double", "dateTime", "string", "boolean"}
        if props["dataType"] == "dateTime":
            assert props.get("formatString", "").startswith("yyyy-MM-dd")


def test_specific_column_formats():
    fato = _blocks(_table_text("FatoIndicadores"), "column", 1)
    valor = _props(fato["Valor"], 2)
    assert (valor["dataType"], valor["formatString"], valor["summarizeBy"]) == ("double", "0.00", "none")
    data = _props(fato["Data"], 2)
    assert (data["dataType"], data["formatString"]) == ("dateTime", "yyyy-MM-dd")


@pytest.mark.parametrize("table", CALCULATED_TABLES)
def test_calculated_partition(table):
    text = _table_text(table)
    assert f"\tpartition {table} = calculated\n" in text
    for name, body in _blocks(text, "column", 1).items():
        props = _props(body, 2)
        assert "isNameInferred" in props
        assert props["sourceColumn"] == f"[{name}]"


def test_calendar_dax():
    body = _blocks(_table_text("DimCalendario"), "partition", 1)["DimCalendario"]
    dax = _multiline_source(body, 2, "source =")
    assert "DATE(2000, 1, 1)" in dax
    assert "MAX(FatoIndicadores[Data])" in dax
    assert "CALENDAR(_min, _max)" in dax
    for label in ("FHC II", "Lula I-II", "Dilma", "Temer", "Bolsonaro", "Lula III"):
        assert f'"{label}"' in dax
    for key in ("101", "421", "501", "907", "1012", "1102", "1115", "1225"):
        assert re.search(rf"\b{key}\b", dax)
    date = _props(_blocks(_table_text("DimCalendario"), "column", 1)["Date"], 2)
    assert date["formatString"] == "yyyy-MM-dd"


def test_comparison_table_dax():
    body = _blocks(_table_text("DimIndicadorComparacao"), "partition", 1)["DimIndicadorComparacao"]
    source = "\n".join(body)
    assert "SELECTCOLUMNS(" in source and "DimIndicador[Category]" in source


def test_metric_selector_is_a_field_parameter():
    text = _table_text("Metric Selector")
    assert "\tpartition 'Metric Selector' = calculated\n" in text
    assert "ParameterMetadata" in text
    fields = _props(_blocks(text, "column", 1)["Metric Selector Fields"], 2)
    assert fields["sourceColumn"] == "[Value2]"
    for metric in ("Current Value", "YoY Change", "MA 12M", "12M Cumulative", "Z-Score"):
        assert f"NAMEOF('_Measures'[{metric}])" in text
    measures = {m for m in re.findall(r"^\tmeasure '?([^'=]+?)'? =", _table_text("_Measures"), flags=re.M)}
    for metric in re.findall(r"NAMEOF\('_Measures'\[([^\]]+)\]\)", text):
        assert metric in measures


def test_measures_table_has_record_count():
    measures = _blocks(_table_text("_Measures"), "measure", 1)
    assert "Record Count" in measures
    props = _props(measures["Record Count"], 2)
    assert props["formatString"] == "#,0"
    assert props["displayFolder"] == "00 Base"
    assert "COUNTROWS(FatoIndicadores)" in _table_text("_Measures")
    assert _has_description(_table_text("_Measures"), "measure", "Record Count", 1)


@pytest.mark.parametrize("table,column", sorted(HIDDEN_COLUMNS))
def test_hidden_columns(table, column):
    assert "isHidden" in _props(_blocks(_table_text(table), "column", 1)[column], 2)


@pytest.mark.parametrize("key,target", SORT_BY.items(), ids=lambda x: str(x))
def test_sort_by_columns(key, target):
    table, column = key
    assert _props(_blocks(_table_text(table), "column", 1)[column], 2)["sortByColumn"] == target


def test_summarize_by_none_on_dimensions_and_valor():
    for table in DIMENSION_TABLES:
        for name, body in _blocks(_table_text(table), "column", 1).items():
            assert _props(body, 2).get("summarizeBy") == "none", f"{table}.{name}"


@pytest.mark.parametrize("table", TABLE_COLUMNS)
def test_descriptions_on_tables_and_visible_columns(table):
    text = _table_text(table)
    if table != "_Measures":
        assert _has_description(text, "table", table, 0), table
    for name, body in _blocks(text, "column", 1).items():
        if "isHidden" not in _props(body, 2):
            assert _has_description(text, "column", name, 1), f"{table}.{name}"


# --------------------------------------------------------------------------- relacoes


def test_relationships_exactly_as_spec():
    rels = _relationships()
    assert len(rels) == 4
    pairs = {(p["fromColumn"], p["toColumn"]) for p in rels.values()}
    assert pairs == EXPECTED_RELATIONSHIPS
    for rid, props in rels.items():
        uuid.UUID(rid)
        assert props.get("crossFilteringBehavior", "oneDirection") == "oneDirection"
        assert "isActive" not in props
    assert "bothDirections" not in _text(DEF_DIR / "relationships.tmdl")


def test_relationships_reference_existing_columns():
    for props in _relationships().values():
        for side in ("fromColumn", "toColumn"):
            table, column = props[side].split(".")
            assert column in TABLE_COLUMNS[table], props[side]


def test_calendar_relationship_joins_on_date_part():
    for props in _relationships().values():
        if props["toColumn"] == "DimCalendario.Date":
            assert props.get("joinOnDateBehavior") == "datePartOnly"


# --------------------------------------------------------------------------- expressions


def test_expressions_contain_parameters_and_functions():
    assert set(_expressions()) == set(PARAMETERS) | set(FUNCTIONS)


@pytest.mark.parametrize("name", [p for p in PARAMETERS if p != "qDataFimPadrao"])
def test_parameter_values_match_powerquery_file(name):
    pq = (PQ_DIR / "00_parameters.pq").read_text(encoding="utf-8")
    block = pq.split(f"// ---- {name} ----\n")[1]
    value = next(line for line in block.split("\n") if line.strip() and not line.startswith("//"))
    inline, body = _expressions()[name]
    assert inline == value
    assert "IsParameterQuery=true" in inline


def test_default_end_date_query():
    inline, _ = _expressions()["qDataFimPadrao"]
    assert inline == "Date.From(DateTime.LocalNow())"


@pytest.mark.parametrize("name", FUNCTIONS)
def test_function_bodies_match_powerquery_files(name):
    inline, body = _expressions()[name]
    assert inline == ""
    prefix = "\t\t"
    lines = []
    for line in body:
        if line.strip() and not line.startswith(prefix):
            break
        lines.append(line[len(prefix):] if line.startswith(prefix) else line.strip("\t"))
    assert "\n".join(lines).rstrip("\n") == _pq_body(FUNCTIONS[name])
    assert "\tannotation PBI_ResultType = Function" in body
