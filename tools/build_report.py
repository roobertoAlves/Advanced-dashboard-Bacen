"""Gera o relatorio PBIR (paginas, visuais, bookmarks, tema registrado) a partir de tools/report_spec.py.

A saida e deterministica: ids derivados de texto, chaves em ordem fixa, CRLF.
Os JSON gerados sao versionados; o Power BI Desktop pode reescreve-los ao salvar.
Uso:

    python -m tools.build_report [--report DIR] [--theme ARQUIVO]
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from tools import report_spec as spec

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT = REPO_ROOT / "powerbi/BacenFinancialIntelligence.Report"
DEFAULT_THEME = REPO_ROOT / "assets/theme/bacen-theme.json"
THEME_FILE = "bacen-theme.json"

SCHEMA_BASE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
VISUAL_SCHEMA = SCHEMA_BASE + "visualContainer/2.9.0/schema.json"
PAGE_SCHEMA = SCHEMA_BASE + "page/2.1.0/schema.json"
PAGES_SCHEMA = SCHEMA_BASE + "pagesMetadata/1.1.0/schema.json"
BOOKMARK_SCHEMA = SCHEMA_BASE + "bookmark/2.1.0/schema.json"
BOOKMARKS_SCHEMA = SCHEMA_BASE + "bookmarksMetadata/1.0.0/schema.json"

FONT = "Segoe UI"
FONT_SEMIBOLD = "Segoe UI Semibold"

# Papeis cujo primeiro campo e eixo (active) por tipo de visual
ACTIVE_ROLES = {
    "lineChart": {"Category"},
    "clusteredColumnChart": {"Category"},
    "scatterChart": {"Category"},
    "pivotTable": {"Rows", "Columns"},
    "slicer": {"Values"},
}
TEXT_STYLES = {
    "title": {"fontFamily": f"'{FONT_SEMIBOLD}', '{FONT}', sans-serif", "fontSize": "22pt", "color": spec.TEXT},
    "subtitle": {"fontFamily": f"'{FONT}', sans-serif", "fontSize": "11pt", "color": spec.TEXT_SECONDARY},
    "heading": {"fontFamily": f"'{FONT_SEMIBOLD}', '{FONT}', sans-serif", "fontSize": "13pt", "color": spec.TEXT},
    "body": {"fontFamily": f"'{FONT}', sans-serif", "fontSize": "12pt", "color": spec.TEXT_SECONDARY},
    "bar": {"fontFamily": f"'{FONT_SEMIBOLD}', '{FONT}', sans-serif", "fontSize": "10pt", "color": spec.TEXT},
}


# --------------------------------------------------------------------------- valores e campos


def _num(value: float):
    return int(value) if float(value).is_integer() else round(float(value), 3)


def lit(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def text(value: str) -> dict:
    return lit("'" + value.replace("'", "''") + "'")


def boolean(value: bool) -> dict:
    return lit("true" if value else "false")


def double(value: float) -> dict:
    return lit(f"{value}D")


def color(hex_color: str) -> dict:
    return {"solid": {"color": lit(f"'{hex_color}'")}}


def field_expr(f: spec.Field, source: dict | None = None) -> dict:
    ref = {"Source": source[f.table]} if source else {"Entity": f.table}
    return {f.kind: {"Expression": {"SourceRef": ref}, "Property": f.name}}


def projection(f: spec.Field, active: bool = False) -> dict:
    result = {"field": field_expr(f), "queryRef": f.ref, "nativeQueryRef": f.name}
    if active:
        result["active"] = True
    return result


def query(visual: spec.Visual) -> dict | None:
    if not visual.roles:
        return None
    active_roles = ACTIVE_ROLES.get(visual.type, set())
    state = {}
    for role, fields in visual.roles.items():
        entry = {"projections": [projection(f, role in active_roles and i == 0) for i, f in enumerate(fields)]}
        if role in visual.parameters:
            entry["fieldParameters"] = [
                {"parameterExpr": field_expr(visual.parameters[role]), "index": 0, "length": len(fields)}
            ]
        state[role] = entry
    result = {"queryState": state}
    if visual.sort:
        sort_field, direction = visual.sort
        result["sortDefinition"] = {
            "sort": [{"field": field_expr(sort_field), "direction": direction}],
            "isDefaultSort": True,
        }
    return result


# --------------------------------------------------------------------------- filtros


def _where(f: spec.Filter, alias: str):
    """Condicao `Where` e tipo do filtro."""
    ref = field_expr(f.field, {f.field.table: alias})
    if f.kind == "codes":
        values = [[{"Literal": {"Value": f"{v}L"}}] for v in f.values]
        return {"In": {"Expressions": [ref], "Values": values}}, "Categorical"
    if f.kind == "not_zero":
        comparison = {"Comparison": {"ComparisonKind": 0, "Left": ref, "Right": {"Literal": {"Value": "0D"}}}}
        return {"Not": {"Expression": comparison}}, "Advanced"
    if f.kind == "is_true":
        return {"Comparison": {"ComparisonKind": 0, "Left": ref, "Right": {"Literal": {"Value": "true"}}}}, "Advanced"
    if f.kind == "last_months":
        months = f.values[0]
        span = lambda amount: {  # noqa: E731
            "DateSpan": {"Expression": {"DateAdd": {"Expression": {"Now": {}}, "Amount": amount, "TimeUnit": 2}},
                         "TimeUnit": 2}
        }
        return {"Between": {"Expression": ref, "LowerBound": span(-(months - 1)), "UpperBound": span(0)}}, "RelativeDate"
    raise ValueError(f"filtro desconhecido: {f.kind}")


def filter_definition(f: spec.Filter) -> tuple[dict, str]:
    condition, kind = _where(f, "t")
    definition = {
        "Version": 2,
        "From": [{"Name": "t", "Entity": f.field.table, "Type": 0}],
        "Where": [{"Condition": condition}],
    }
    return definition, kind


def filter_config(visual_name: str, filters: list[spec.Filter]) -> dict:
    items = []
    for i, f in enumerate(filters):
        definition, kind = filter_definition(f)
        items.append({
            "name": spec.stable_id("filter", visual_name, str(i)),
            "field": field_expr(f.field),
            "type": kind,
            "filter": definition,
            "howCreated": "User",
        })
    return {"filters": items}


def selection_filter(f: spec.Field, value: str) -> dict:
    """Selecao inicial de um slicer de lista: `Name in (valor)`."""
    return {
        "Version": 2,
        "From": [{"Name": "t", "Entity": f.table, "Type": 0}],
        "Where": [{"Condition": {"In": {
            "Expressions": [field_expr(f, {f.table: "t"})],
            "Values": [[{"Literal": {"Value": "'" + value.replace("'", "''") + "'"}}]],
        }}}],
    }


# --------------------------------------------------------------------------- formatacao por tipo


def _title(visual: spec.Visual) -> dict:
    if visual.title and visual.type not in ("actionButton", "textbox"):
        return {"show": boolean(True), "text": text(visual.title), "fontColor": color(spec.TEXT),
                "fontSize": double(13), "bold": boolean(True), "fontFamily": text(FONT_SEMIBOLD)}
    return {"show": boolean(False)}


def _link(visual: spec.Visual, pages_by_name: dict[str, str]) -> dict | None:
    if not visual.action:
        return None
    kind, target = visual.action
    props = {"show": boolean(True), "type": text(kind)}
    if kind == "PageNavigation":
        props["navigationSection"] = text(pages_by_name[target])
        props["tooltip"] = text(target)
    elif kind == "Bookmark":
        props["bookmark"] = text(spec.bookmark_id(target))
        props["tooltip"] = text("Clear the period and indicator selections of this page")
    elif kind == "Back":
        props["tooltip"] = text("Back to the previous page")
    return props


def _container_objects(visual: spec.Visual, pages_by_name: dict[str, str]) -> dict:
    objects: dict = {}
    if visual.type == "textbox":
        objects["title"] = [{"properties": {"show": boolean(False)}}]
        shown = visual.style in ("bar", "panel")
        background = {"show": boolean(shown)}
        if shown:
            background["color"] = color(spec.SURFACE)
            background["transparency"] = double(0)
        objects["background"] = [{"properties": background}]
        objects["border"] = [{"properties": {"show": boolean(False)}}]
    elif visual.type == "actionButton":
        objects["title"] = [{"properties": {"show": boolean(False)}}]
    else:
        objects["title"] = [{"properties": _title(visual)}]
        objects["subTitle"] = [{"properties": {"show": boolean(False)}}]
        objects["border"] = [{"properties": {"show": boolean(True), "color": color(spec.BORDER), "radius": double(8)}}]
        objects["padding"] = [{"properties": {"top": double(8), "bottom": double(8), "left": double(12), "right": double(12)}}]
    link = _link(visual, pages_by_name)
    if link:
        objects["visualLink"] = [{"properties": link}]
    if visual.tooltip:
        objects["visualTooltip"] = [{"properties": {
            "show": boolean(True), "type": text("ReportPage"), "section": text(pages_by_name["Tooltip"]),
        }}]
    return objects


def _button_objects(visual: spec.Visual) -> dict:
    active = visual.style == "nav_active"
    filled = visual.style in ("nav_active", "ghost_button")
    fill_color = spec.BG if active else spec.SURFACE
    label_color = spec.TEXT if visual.style != "nav" else spec.TEXT_SECONDARY
    nav = visual.style.startswith("nav")
    return {
        "icon": [{"properties": {"shapeType": text("blank")}, "selector": {"id": "default"}}],
        "outline": [{"properties": {"show": boolean(False)}}],
        "fill": [
            {"properties": {"show": boolean(filled)}},
            {"properties": {"fillColor": color(fill_color), "transparency": double(0)}, "selector": {"id": "default"}},
        ],
        "text": [
            {"properties": {"show": boolean(True)}},
            {"properties": {
                "text": text(visual.title or ""),
                "fontColor": color(label_color),
                "fontSize": double(8 if nav else 11),
                "fontFamily": text(FONT_SEMIBOLD if active else FONT),
            }, "selector": {"id": "default"}},
        ],
    }


def _textbox_objects(visual: spec.Visual) -> dict:
    paragraphs = [
        {"textRuns": [{"value": value, "textStyle": dict(TEXT_STYLES[style])}]}
        for value, style in visual.paragraphs
    ]
    return {"general": [{"properties": {"paragraphs": paragraphs}}]}


def _card_objects(visual: spec.Visual) -> dict:
    size = {"narrative": 14, "card_small": 18}.get(visual.style, 26)
    return {
        "labels": [{"properties": {"fontSize": double(size), "color": color(spec.TEXT),
                                   "fontFamily": text(FONT_SEMIBOLD)}}],
        "categoryLabels": [{"properties": {"show": boolean(False)}}],
    }


def _slicer_objects(visual: spec.Visual) -> dict:
    objects = {"data": [{"properties": {"mode": text(visual.mode or "Dropdown")}}],
               "header": [{"properties": {"show": boolean(False)}}],
               "items": [{"properties": {"fontSize": double(12), "fontColor": color(spec.TEXT),
                                          "background": color(spec.SURFACE)}}]}
    if visual.mode == "Dropdown":
        objects["selection"] = [{"properties": {
            "singleSelect": boolean(visual.selection is not None),
            "selectAllCheckboxEnabled": boolean(False),
        }}]
    if visual.selection:
        field, value = visual.selection
        objects["general"] = [{"properties": {"filter": {"filter": selection_filter(field, value)}}}]
    return objects


def _chart_objects(visual: spec.Visual) -> dict:
    series = "Series" in visual.roles
    measures = len(visual.roles.get("Y", []))
    objects = {"legend": [{"properties": {
        "show": boolean(series or measures > 1), "position": text("Bottom"),
        "fontSize": double(11), "labelColor": color(spec.TEXT_SECONDARY),
    }}]}
    axis = {"fontSize": double(11), "labelColor": color(spec.TEXT_SECONDARY), "showAxisTitle": boolean(False)}
    category = dict(axis, gridlineShow=boolean(False))
    if any(getattr(ref, "name", None) == "MonthStart" for ref in visual.roles.get("Category", [])):
        category["axisType"] = text("Scalar")
    objects["categoryAxis"] = [{"properties": category}]
    objects["valueAxis"] = [{"properties": dict(axis, gridlineColor=color(spec.GRID))}]
    if visual.type == "lineChart":
        objects["lineStyles"] = [{"properties": {"strokeWidth": double(3), "showMarker": boolean(False)}}]
    return objects


def _table_objects(visual: spec.Visual) -> dict:
    header = {"fontColor": color(spec.TEXT), "backColor": color(spec.BG), "fontSize": double(11),
              "bold": boolean(True), "fontFamily": text(FONT_SEMIBOLD)}
    values = {"fontColor": color(spec.TEXT), "backColor": color(spec.SURFACE),
              "fontSize": double(11), "fontFamily": text(FONT)}
    objects = {"columnHeaders": [{"properties": header}], "values": [{"properties": values}],
               "grid": [{"properties": {"gridHorizontal": boolean(True), "gridVertical": boolean(False),
                                         "gridHorizontalColor": color(spec.GRID), "rowPadding": double(4)}}]}
    if visual.type == "pivotTable":
        objects["rowHeaders"] = [{"properties": dict(header, backColor=color(spec.SURFACE))}]
    return objects


def _other_objects(visual: spec.Visual) -> dict:
    axis = {"fontSize": double(11), "labelColor": color(spec.TEXT_SECONDARY)}
    if visual.type == "scatterChart":
        return {"categoryAxis": [{"properties": dict(axis)}], "valueAxis": [{"properties": dict(axis)}]}
    if visual.type == "multiRowCard":
        return {"dataLabels": [{"properties": {"fontSize": double(16), "color": color(spec.TEXT)}}],
                "cardTitle": [{"properties": {"fontSize": double(11), "color": color(spec.TEXT_SECONDARY)}}]}
    return {}


def _objects(visual: spec.Visual) -> dict | None:
    if visual.type == "actionButton":
        return _button_objects(visual)
    if visual.type == "textbox":
        return _textbox_objects(visual)
    if visual.type == "card":
        return _card_objects(visual)
    if visual.type == "slicer":
        return _slicer_objects(visual)
    if visual.type in ("lineChart", "clusteredColumnChart"):
        return _chart_objects(visual)
    if visual.type in ("tableEx", "pivotTable"):
        return _table_objects(visual)
    return _other_objects(visual) or None


# --------------------------------------------------------------------------- arquivos


def visual_json(page: spec.Page, visual: spec.Visual, z: int, pages_by_name: dict[str, str]) -> dict:
    name = spec.stable_id("visual", page.name, visual.key)
    x, y, w, h = visual.rect
    body: dict = {"visualType": visual.type}
    q = query(visual)
    if q:
        body["query"] = q
    objects = _objects(visual)
    if objects:
        body["objects"] = objects
    body["visualContainerObjects"] = _container_objects(visual, pages_by_name)
    if visual.sync:
        body["syncGroup"] = {"groupName": visual.sync, "fieldChanges": True, "filterChanges": True}
    body["drillFilterOtherVisuals"] = True
    result = {
        "$schema": VISUAL_SCHEMA,
        "name": name,
        "position": {"x": _num(x), "y": _num(y), "z": z, "width": _num(w), "height": _num(h), "tabOrder": z},
        "visual": body,
    }
    if visual.filters:
        result["filterConfig"] = filter_config(name, visual.filters)
    return result


def page_json(page: spec.Page, pages_by_name: dict[str, str]) -> dict:
    result: dict = {
        "$schema": PAGE_SCHEMA,
        "name": pages_by_name[page.name],
        "displayName": page.name,
        "displayOption": "ActualSize" if page.kind == "tooltip" else "FitToPage",
        "height": page.height,
        "width": page.width,
    }
    background = {"color": color(page.background), "transparency": double(0)}
    result["objects"] = {
        "background": [{"properties": background}],
        "outspace": [{"properties": {"color": color(spec.BG), "transparency": double(0)}}],
    }
    if page.kind == "tooltip":
        result["type"] = "Tooltip"
        result["visibility"] = "HiddenInViewMode"
        result["pageBinding"] = {"name": spec.stable_id("binding", page.name), "type": "Tooltip", "parameters": []}
    elif page.kind == "drillthrough":
        indicator = spec.col("DimIndicador", "Name")
        filter_name = spec.stable_id("filter", "page", page.name, "name")
        result["type"] = "Drillthrough"
        result["visibility"] = "HiddenInViewMode"
        result["filterConfig"] = {"filters": [{
            "name": filter_name, "field": field_expr(indicator), "type": "Categorical", "howCreated": "Drillthrough",
        }]}
        result["pageBinding"] = {
            "name": spec.stable_id("binding", page.name),
            "type": "Drillthrough",
            "parameters": [{"name": "Param_IndicatorName", "boundFilter": filter_name,
                            "fieldExpr": field_expr(indicator)}],
        }
    return result


def bookmark_json(page: spec.Page, pages_by_name: dict[str, str]) -> dict:
    """Bookmark `Reset filters`: so dados dos slicers da pagina, sem trocar de pagina."""
    slicers = [v for v in page.visuals if v.type == "slicer"]
    names = [spec.stable_id("visual", page.name, v.key) for v in slicers]
    return {
        "$schema": BOOKMARK_SCHEMA,
        "name": spec.bookmark_id(page.name),
        "displayName": f"Reset filters - {page.name}",
        "options": {
            "applyOnlyToTargetVisuals": True,
            "targetVisualNames": names,
            "suppressActiveSection": True,
            "suppressData": False,
            "suppressDisplay": True,
        },
        "explorationState": {
            "version": "1.3",
            "activeSection": pages_by_name[page.name],
            "sections": {pages_by_name[page.name]: {"visualContainers": {
                name: {"singleVisual": {"visualType": "slicer"}} for name in names
            }}},
        },
    }


def report_json(existing: dict) -> dict:
    """report.json com o tema do projeto registrado como CustomTheme (restante preservado)."""
    report = json.loads(json.dumps(existing))
    base = report["themeCollection"]["baseTheme"]
    report["themeCollection"] = {
        "baseTheme": base,
        "customTheme": {
            "name": THEME_FILE,
            "reportVersionAtImport": dict(base["reportVersionAtImport"]),
            "type": "RegisteredResources",
        },
    }
    packages = [p for p in report["resourcePackages"] if p["type"] != "RegisteredResources"]
    packages.append({
        "name": "RegisteredResources",
        "type": "RegisteredResources",
        "items": [{"name": THEME_FILE, "path": THEME_FILE, "type": "CustomTheme"}],
    })
    report["resourcePackages"] = packages
    return report


def dump(data: dict) -> bytes:
    """JSON com 2 espacos, CRLF e sem quebra final (como o Desktop grava)."""
    return json.dumps(data, indent=2, ensure_ascii=False).replace("\n", "\r\n").encode("utf-8")


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(dump(data))


def build(report_dir: Path = DEFAULT_REPORT, theme: Path = DEFAULT_THEME) -> None:
    report_dir = Path(report_dir)
    definition = report_dir / "definition"
    pages = spec.pages()
    pages_by_name = {p.name: spec.page_id(p.name) for p in pages}
    assert len(set(pages_by_name.values())) == len(pages)

    for folder in (definition / "pages", definition / "bookmarks"):
        if folder.exists():
            shutil.rmtree(folder)
    for page in pages:
        keys = [v.key for v in page.visuals]
        assert len(keys) == len(set(keys)), f"chaves repetidas em {page.name}"
        folder = definition / "pages" / pages_by_name[page.name]
        _write(folder / "page.json", page_json(page, pages_by_name))
        for z, visual in enumerate(page.visuals):
            data = visual_json(page, visual, z, pages_by_name)
            _write(folder / "visuals" / data["name"] / "visual.json", data)

    order = [pages_by_name[p.name] for p in pages]
    _write(definition / "pages/pages.json", {"$schema": PAGES_SCHEMA, "pageOrder": order, "activePageName": order[0]})

    visible = [p for p in pages if p.kind == "visible"]
    _write(definition / "bookmarks/bookmarks.json", {
        "$schema": BOOKMARKS_SCHEMA, "items": [{"name": spec.bookmark_id(p.name)} for p in visible],
    })
    for page in visible:
        _write(definition / f"bookmarks/{spec.bookmark_id(page.name)}.bookmark.json", bookmark_json(page, pages_by_name))

    report_path = definition / "report.json"
    _write(report_path, report_json(json.loads(report_path.read_bytes().decode("utf-8"))))
    _write(report_dir / "StaticResources/RegisteredResources" / THEME_FILE,
           json.loads(Path(theme).read_bytes().decode("utf-8")))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Gera o relatorio PBIR a partir de tools/report_spec.py")
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--theme", type=Path, default=DEFAULT_THEME)
    args = parser.parse_args(argv)
    build(args.report, args.theme)
    print(f"Relatorio gerado em {args.report}")


if __name__ == "__main__":
    main()
