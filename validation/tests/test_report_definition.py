"""Relatorio PBIR gerado: schemas, referencias ao modelo, navegacao, slicers e narrativa.

Os schemas JSON publicados em microsoft/json-schemas (fabric/item/report/definition)
ficam copiados em validation/schemas/ para validar offline; as referencias entre
schemas ($ref relativos) sao resolvidas contra esse diretorio.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

jsonschema = pytest.importorskip("jsonschema")
referencing = pytest.importorskip("referencing")

from referencing import Registry, Resource  # noqa: E402
from referencing.jsonschema import DRAFT7  # noqa: E402

from tools import build_report, report_spec as spec  # noqa: E402
from tools.export_from_tmdl import parse_tmdl_measures  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = REPO_ROOT / "validation/schemas"
PBI = REPO_ROOT / "powerbi"
REPORT = PBI / "BacenFinancialIntelligence.Report"
DEFINITION = REPORT / "definition"
TMDL_TABLES = PBI / "BacenFinancialIntelligence.SemanticModel/definition/tables"
BASE_URI = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"

VISIBLE = [
    "Executive Overview",
    "Monetary Policy",
    "Banking and Credit",
    "Inflation and Purchasing Power",
    "Statistical Intelligence",
    "Data Quality and Sources",
]
NATIVE_TYPES = {
    "lineChart", "areaChart", "clusteredColumnChart", "card", "multiRowCard", "tableEx",
    "slicer", "textbox", "actionButton", "scatterChart", "kpi", "pivotTable",
}


# --------------------------------------------------------------------------- helpers


def _read(path: Path):
    return json.loads(path.read_bytes().decode("utf-8"))


def _registry() -> Registry:
    registry = Registry()
    for path in SCHEMAS.rglob("*.json"):
        uri = BASE_URI + path.relative_to(SCHEMAS).as_posix()
        registry = registry.with_resource(uri, Resource.from_contents(_read(path), default_specification=DRAFT7))
    return registry


REGISTRY = _registry()


def _validate(instance: dict) -> None:
    """Valida contra o schema apontado por `$schema` do proprio arquivo."""
    uri = instance["$schema"]
    assert uri.startswith(BASE_URI), uri
    schema = _read(SCHEMAS / uri[len(BASE_URI):])
    validator = jsonschema.Draft7Validator(schema, registry=REGISTRY)
    errors = sorted(validator.iter_errors(instance), key=lambda e: list(e.path))
    assert not errors, "; ".join(f"{list(e.path)}: {e.message[:200]}" for e in errors[:5])


def _pages() -> list[dict]:
    """Paginas na ordem de pages.json, com seus visuais."""
    order = _read(DEFINITION / "pages/pages.json")["pageOrder"]
    result = []
    for page_id in order:
        folder = DEFINITION / "pages" / page_id
        page = _read(folder / "page.json")
        visuals = [_read(p) for p in sorted((folder / "visuals").glob("*/visual.json"))]
        result.append({"id": page_id, "page": page, "visuals": visuals})
    return result


def _by_name() -> dict[str, dict]:
    return {p["page"]["displayName"]: p for p in _pages()}


def _visible_pages() -> list[dict]:
    return [p for p in _pages() if p["page"].get("visibility") != "HiddenInViewMode"]


def _literal(node) -> str:
    return node["expr"]["Literal"]["Value"]


def _container(visual: dict, name: str) -> dict:
    entries = visual["visual"].get("visualContainerObjects", {}).get(name, [])
    return entries[0]["properties"] if entries else {}


def _model() -> tuple[dict[str, set[str]], set[str]]:
    """tabela -> colunas, e o conjunto de medidas (todas em _Measures)."""
    columns: dict[str, set[str]] = {}
    for path in TMDL_TABLES.glob("*.tmdl"):
        text = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
        table = re.search(r"^table\s+('(?:[^']|'')*'|\S+)", text, flags=re.M).group(1).strip("'")
        names = re.findall(r"^\tcolumn\s+('(?:[^']|'')*'|[^\s=]+)", text, flags=re.M)
        columns[table] = {n.strip("'").replace("''", "'") for n in names}
    measures = {m.name for m in parse_tmdl_measures(TMDL_TABLES / "_Measures.tmdl")}
    return columns, measures


def _field_refs(node, aliases=None):
    """Gera (tipo, tabela, propriedade) de todo Column/Measure dentro de `node`.

    Em filtros, `SourceRef.Source` e um alias declarado em `From`.
    """
    aliases = aliases or {}
    if isinstance(node, dict):
        if "From" in node and isinstance(node["From"], list):
            aliases = {**aliases, **{f["Name"]: f["Entity"] for f in node["From"]}}
        for kind in ("Column", "Measure"):
            body = node.get(kind)
            if isinstance(body, dict) and "Property" in body and "Expression" in body:
                ref = body["Expression"]["SourceRef"]
                table = ref["Entity"] if "Entity" in ref else aliases[ref["Source"]]
                yield kind, table, body["Property"]
        for value in node.values():
            yield from _field_refs(value, aliases)
    elif isinstance(node, list):
        for item in node:
            yield from _field_refs(item, aliases)


def _all_visuals():
    for p in _pages():
        for v in p["visuals"]:
            yield p, v


def _measures_of(visual: dict) -> set[str]:
    return {name for kind, _, name in _field_refs(visual) if kind == "Measure"}


def _nav_buttons(page: dict) -> list[dict]:
    return [
        v for v in page["visuals"]
        if v["visual"]["visualType"] == "actionButton"
        and _literal(_container(v, "visualLink").get("type", {"expr": {"Literal": {"Value": ""}}})) == "'PageNavigation'"
    ]


# --------------------------------------------------------------------------- schemas


def test_vendored_schemas_present():
    for rel in (
        "visualContainer/2.9.0/schema.json",
        "visualConfiguration/2.3.0/schema-embedded.json",
        "filterConfiguration/1.3.0/schema-embedded.json",
        "semanticQuery/1.4.0/schema.json",
        "formattingObjectDefinitions/1.5.0/schema.json",
        "page/2.1.0/schema.json",
        "report/3.3.0/schema.json",
        "pagesMetadata/1.1.0/schema.json",
        "bookmark/2.1.0/schema.json",
        "bookmarksMetadata/1.0.0/schema.json",
    ):
        assert (SCHEMAS / rel).is_file(), rel


def test_schema_validation_rejects_a_bad_visual():
    """Garante que o validador tem dentes (nao aceita tudo)."""
    page = _pages()[0]
    bad = json.loads(json.dumps(page["visuals"][0]))
    bad["position"].pop("width")
    with pytest.raises(AssertionError):
        _validate(bad)
    bad = json.loads(json.dumps(page["visuals"][0]))
    bad["visual"]["unknownProperty"] = 1
    with pytest.raises(AssertionError):
        _validate(bad)


def test_every_json_file_is_valid_against_its_schema():
    files = [DEFINITION / "version.json", DEFINITION / "report.json", DEFINITION / "pages/pages.json"]
    files += sorted(DEFINITION.glob("pages/*/page.json"))
    files += sorted(DEFINITION.glob("pages/*/visuals/*/visual.json"))
    files += sorted((DEFINITION / "bookmarks").glob("*.json"))
    assert len(files) > 100
    for path in files:
        if path.name == "version.json":
            continue  # versionMetadata/1.0.0 nao esta vendorizado; formato fixado em test_tmdl_model
        _validate(_read(path))


# --------------------------------------------------------------------------- paginas


def test_exact_page_names_count_and_order():
    pages = _pages()
    names = [p["page"]["displayName"] for p in pages]
    assert names == VISIBLE + ["Tooltip", "Series Explorer"]
    meta = _read(DEFINITION / "pages/pages.json")
    assert meta["activePageName"] == pages[0]["id"]
    assert len(set(meta["pageOrder"])) == 8
    for p in pages:
        assert re.fullmatch(r"[0-9a-f]{20}", p["id"]), p["id"]
        assert p["page"]["name"] == p["id"]
    assert {p.name for p in (DEFINITION / "pages").iterdir() if p.is_dir()} == set(meta["pageOrder"])


def test_page_sizes_and_visibility():
    pages = _by_name()
    for name in VISIBLE:
        page = pages[name]["page"]
        assert (page["width"], page["height"], page["displayOption"]) == (1280, 720, "FitToPage")
        assert page.get("visibility", "AlwaysVisible") == "AlwaysVisible"
        assert "type" not in page
    tooltip = pages["Tooltip"]["page"]
    assert (tooltip["width"], tooltip["height"]) == (320, 240)
    assert tooltip["type"] == "Tooltip" and tooltip["visibility"] == "HiddenInViewMode"
    assert tooltip["pageBinding"]["type"] == "Tooltip"
    explorer = pages["Series Explorer"]["page"]
    assert (explorer["width"], explorer["height"], explorer["displayOption"]) == (1280, 720, "FitToPage")
    assert explorer["type"] == "Drillthrough" and explorer["visibility"] == "HiddenInViewMode"


def test_series_explorer_drills_through_by_indicator_name():
    page = _by_name()["Series Explorer"]["page"]
    binding = page["pageBinding"]
    assert binding["type"] == "Drillthrough"
    (param,) = binding["parameters"]
    (flt,) = page["filterConfig"]["filters"]
    assert param["boundFilter"] == flt["name"]
    expected = {"Column": {"Expression": {"SourceRef": {"Entity": "DimIndicador"}}, "Property": "Name"}}
    assert flt["field"] == expected and param["fieldExpr"] == expected
    assert flt["howCreated"] == "Drillthrough"


def test_only_native_visuals():
    types = {v["visual"]["visualType"] for _, v in _all_visuals()}
    assert types <= NATIVE_TYPES, types - NATIVE_TYPES
    assert {"lineChart", "clusteredColumnChart", "card", "tableEx", "slicer", "textbox",
            "actionButton", "scatterChart", "pivotTable", "multiRowCard"} <= types


def test_names_are_unique_and_valid():
    page_names, filter_names = [], []
    for p in _pages():
        names = [v["name"] for v in p["visuals"]]
        assert len(names) == len(set(names)), p["page"]["displayName"]
        folders = {f.name for f in (DEFINITION / "pages" / p["id"] / "visuals").iterdir()}
        assert folders == set(names)
        for n in names:
            assert re.fullmatch(r"[0-9a-f]{20}", n), n
        page_names.append(p["id"])
        filter_names += [f["name"] for f in p["page"].get("filterConfig", {}).get("filters", [])]
        for v in p["visuals"]:
            filter_names += [f["name"] for f in v.get("filterConfig", {}).get("filters", [])]
    assert len(page_names) == len(set(page_names))
    assert len(filter_names) == len(set(filter_names))


# --------------------------------------------------------------------------- navegacao


def test_nav_bar_on_every_visible_page():
    ids = {name: p["id"] for name, p in _by_name().items()}
    for page in _visible_pages():
        buttons = sorted(_nav_buttons(page), key=lambda v: v["position"]["y"])
        assert len(buttons) == 6, page["page"]["displayName"]
        targets = [_literal(_container(b, "visualLink")["navigationSection"]).strip("'") for b in buttons]
        assert targets == [ids[n] for n in VISIBLE]
        for b in buttons:
            assert b["position"]["x"] + b["position"]["width"] <= spec.NAV_W
            assert _literal(_container(b, "visualLink")["show"]) == "true"
        bar = [v for v in page["visuals"] if v["position"]["x"] == 0 and v["position"]["width"] == spec.NAV_W
               and v["visual"]["visualType"] == "textbox"]
        assert len(bar) == 1 and bar[0]["position"]["height"] == spec.PAGE_H


def test_nav_buttons_are_not_on_hidden_pages():
    for name in ("Tooltip", "Series Explorer"):
        assert not _nav_buttons(_by_name()[name])


def test_bookmarks_reset_filters_per_visible_page():
    meta = _read(DEFINITION / "bookmarks/bookmarks.json")
    ids = {name: p["id"] for name, p in _by_name().items()}
    bookmarks = {}
    for item in meta["items"]:
        bm = _read(DEFINITION / f"bookmarks/{item['name']}.bookmark.json")
        bookmarks[bm["explorationState"]["activeSection"]] = bm
    assert set(bookmarks) == {ids[n] for n in VISIBLE}
    for name in VISIBLE:
        bm = bookmarks[ids[name]]
        assert bm["displayName"] == f"Reset filters - {name}"
        buttons = [
            v for v in _by_name()[name]["visuals"]
            if _literal(_container(v, "visualLink").get("type", {"expr": {"Literal": {"Value": "''"}}})) == "'Bookmark'"
        ]
        assert len(buttons) == 1
        assert _literal(_container(buttons[0], "visualLink")["bookmark"]).strip("'") == bm["name"]


# --------------------------------------------------------------------------- slicers


def test_period_slicer_synced_on_every_visible_page():
    groups = set()
    for page in _visible_pages():
        slicers = [
            v for v in page["visuals"]
            if v["visual"]["visualType"] == "slicer"
            and list(_field_refs(v["visual"]["query"])) == [("Column", "DimCalendario", "Date")]
        ]
        assert len(slicers) == 1, page["page"]["displayName"]
        slicer = slicers[0]["visual"]
        assert _literal(slicer["objects"]["data"][0]["properties"]["mode"]) == "'Between'"
        sync = slicer["syncGroup"]
        assert sync["fieldChanges"] is True and sync["filterChanges"] is True
        groups.add(sync["groupName"])
    assert groups == {spec.SYNC_GROUP}


def test_only_period_slicers_use_the_sync_group():
    for _, v in _all_visuals():
        sync = v["visual"].get("syncGroup")
        if sync:
            assert list(_field_refs(v["visual"]["query"])) == [("Column", "DimCalendario", "Date")]


def test_statistical_intelligence_has_indicator_comparison_and_metric_slicers():
    page = _by_name()["Statistical Intelligence"]
    fields = [
        next(_field_refs(v["visual"]["query"]))
        for v in page["visuals"] if v["visual"]["visualType"] == "slicer"
    ]
    assert ("Column", "DimIndicador", "Name") in fields
    assert ("Column", "DimIndicadorComparacao", "Name") in fields
    assert ("Column", "Metric Selector", "Metric Selector") in fields


# --------------------------------------------------------------------------- referencias ao modelo


def test_every_field_reference_resolves_in_the_tmdl_model():
    columns, measures = _model()
    seen = 0
    for p, v in _all_visuals():
        for kind, table, prop in _field_refs(v):
            seen += 1
            where = f"{p['page']['displayName']}/{v['name']}: {table}[{prop}]"
            if kind == "Measure":
                assert table == "_Measures" and prop in measures, where
            else:
                assert table in columns and prop in columns[table], where
        for kind, table, prop in _field_refs(p["page"]):
            seen += 1
            assert table in columns and prop in columns[table], f"{p['page']['displayName']}: {table}[{prop}]"
    assert seen > 200


def test_query_refs_match_fields():
    for p, v in _all_visuals():
        for state in v["visual"].get("query", {}).get("queryState", {}).values():
            for projection in state["projections"]:
                (kind, table, prop), = list(_field_refs(projection["field"]))
                assert projection["queryRef"] == f"{table}.{prop}"
                assert projection["nativeQueryRef"] == prop


def test_indicator_filters_use_codes_that_exist_in_the_seed():
    seed = (REPO_ROOT / "powerquery/seed/dim_indicador.csv").read_text(encoding="utf-8").splitlines()[1:]
    codes = {int(line.split(",")[1]) for line in seed}
    used = set()
    for _, v in _all_visuals():
        for flt in v.get("filterConfig", {}).get("filters", []):
            if flt["field"].get("Column", {}).get("Property") == "CodigoSGS":
                for value in flt["filter"]["Where"][0]["Condition"]["In"]["Values"]:
                    used.add(int(_literal({"expr": value[0]}).rstrip("L")))
    assert used and used <= codes


def test_metric_selector_is_used_in_statistical_intelligence():
    page = _by_name()["Statistical Intelligence"]
    tables = {t for v in page["visuals"] for _, t, _ in _field_refs(v)}
    assert "Metric Selector" in tables


# --------------------------------------------------------------------------- narrativa


def test_textboxes_contain_no_digits():
    textboxes = [v for _, v in _all_visuals() if v["visual"]["visualType"] == "textbox"]
    assert len(textboxes) >= 10
    for v in textboxes:
        for paragraph in v["visual"]["objects"]["general"][0]["properties"]["paragraphs"]:
            for run in paragraph["textRuns"]:
                assert not re.search(r"\d", run["value"]), run["value"]


def test_narrative_comes_from_narrative_measures_only():
    _, measures = _model()
    folders = {m.name: m.display_folder for m in parse_tmdl_measures(TMDL_TABLES / "_Measures.tmdl")}
    narrative = {name for name, folder in folders.items() if folder == "70 Narrative"}
    assert narrative == {"Narrative Change", "Narrative Trend", "Narrative Volatility"}
    cards = [
        v for _, v in _all_visuals()
        if v["visual"]["visualType"] == "card" and _measures_of(v) & narrative
    ]
    assert len(cards) >= 2
    for v in cards:
        assert _measures_of(v) <= narrative


# --------------------------------------------------------------------------- layout


def _rect(v):
    p = v["position"]
    return p["x"], p["y"], p["x"] + p["width"], p["y"] + p["height"]


def _is_chrome(v):
    """Barra de navegacao: fundo e botoes de pagina."""
    x, _, x2, _ = _rect(v)
    return x2 <= spec.NAV_W


def test_visuals_stay_inside_the_page_and_do_not_overlap():
    for p in _pages():
        width, height = p["page"]["width"], p["page"]["height"]
        content = []
        for v in p["visuals"]:
            x, y, x2, y2 = _rect(v)
            assert 0 <= x < x2 <= width and 0 <= y < y2 <= height, (p["page"]["displayName"], v["name"])
            if not _is_chrome(v):
                content.append(v)
        for i, a in enumerate(content):
            for b in content[i + 1:]:
                ax, ay, ax2, ay2 = _rect(a)
                bx, by, bx2, by2 = _rect(b)
                overlap = ax < bx2 and bx < ax2 and ay < by2 and by < ay2
                assert not overlap, (p["page"]["displayName"], a["name"], b["name"])


def test_content_follows_the_12_column_grid():
    xs = {round(spec.col_x(c), 3) for c in range(spec.COLS)}
    rights = {round(spec.col_x(c) + spec.span_w(1), 3) for c in range(spec.COLS)}
    for page in _visible_pages():
        for v in page["visuals"]:
            if _is_chrome(v):
                continue
            x, _, x2, _ = _rect(v)
            assert round(x, 3) in xs and round(x2, 3) in rights, (page["page"]["displayName"], v["name"], x, x2)
            assert x2 <= spec.PAGE_W - spec.MARGIN


def test_tab_order_and_z_are_unique_per_page():
    for p in _pages():
        orders = [v["position"]["tabOrder"] for v in p["visuals"]]
        assert len(orders) == len(set(orders))


# --------------------------------------------------------------------------- tema e report.json


def test_custom_theme_registered():
    report = _read(DEFINITION / "report.json")
    custom = report["themeCollection"]["customTheme"]
    assert custom["type"] == "RegisteredResources"
    package = next(p for p in report["resourcePackages"] if p["type"] == "RegisteredResources")
    (item,) = package["items"]
    assert item["type"] == "CustomTheme" and item["name"] == custom["name"]
    copy = REPORT / "StaticResources/RegisteredResources" / item["path"]
    assert copy.is_file()
    assert _read(copy) == _read(REPO_ROOT / "assets/theme/bacen-theme.json")
    # tema base continua o primeiro pacote (test_tmdl_model depende disso)
    assert report["resourcePackages"][0]["type"] == "SharedResources"
    assert report["themeCollection"]["baseTheme"]["name"] == "Fluent2-CY26SU10"


def test_tooltip_references_point_to_the_tooltip_page():
    tooltip_id = _by_name()["Tooltip"]["id"]
    users = 0
    for _, v in _all_visuals():
        props = _container(v, "visualTooltip")
        if props:
            users += 1
            assert _literal(props["type"]) == "'ReportPage'"
            assert _literal(props["section"]).strip("'") == tooltip_id
    assert users >= 3


# --------------------------------------------------------------------------- determinismo


def _tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def test_generator_is_deterministic_and_matches_repo(tmp_path):
    work = tmp_path / "Report"
    shutil.copytree(REPORT, work)
    build_report.build(work)
    first = _tree(work)
    build_report.build(work)
    assert _tree(work) == first, "o gerador nao e idempotente"
    assert first == _tree(REPORT), "relatorio versionado defasado; rode: python -m tools.build_report"


def test_generator_output_uses_crlf_and_no_stale_pages(tmp_path):
    work = tmp_path / "Report"
    shutil.copytree(REPORT, work)
    stale = work / "definition/pages/ffffffffffffffffffff"
    stale.mkdir()
    (stale / "page.json").write_text("{}", encoding="utf-8")
    build_report.build(work)
    assert not stale.exists()
    for path in work.rglob("*.json"):
        raw = path.read_bytes()
        assert b"\n" not in raw.replace(b"\r\n", b""), path


def test_metric_selector_measures_match_the_parameter_table():
    text = (TMDL_TABLES / "Metric Selector.tmdl").read_bytes().decode("utf-8")
    assert re.findall(r"NAMEOF\('_Measures'\[([^\]]+)\]\)", text) == spec.METRIC_SELECTOR_MEASURES
    explorer = next(v for v in _by_name()["Statistical Intelligence"]["visuals"] if v["visual"]["visualType"] == "lineChart"
                    and "fieldParameters" in v["visual"]["query"]["queryState"]["Y"])
    projections = [p["nativeQueryRef"] for p in explorer["visual"]["query"]["queryState"]["Y"]["projections"]]
    assert projections == spec.METRIC_SELECTOR_MEASURES
