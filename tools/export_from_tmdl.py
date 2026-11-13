"""Exporta o modelo semantico TMDL para copias legiveis em powerquery/ e dax/.

O TMDL em powerbi/BacenFinancialIntelligence.SemanticModel/definition e a fonte
da verdade; os arquivos gerados nunca devem ser editados a mao. Uso:

    python -m tools.export_from_tmdl [--definition DIR] [--powerquery DIR] [--dax DIR]
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DEFINITION = REPO_ROOT / "powerbi/BacenFinancialIntelligence.SemanticModel/definition"
DEFAULT_POWERQUERY = REPO_ROOT / "powerquery"
DEFAULT_DAX = REPO_ROOT / "dax"

COMMAND = "python -m tools.export_from_tmdl"
HEADER = (
    "// Gerado a partir do modelo TMDL (powerbi/BacenFinancialIntelligence."
    f"SemanticModel/definition). Nao edite este arquivo; edite o modelo e rode: {COMMAND}"
)

PARAMETER_ORDER = [
    "pBaseUrl",
    "pDataInicio",
    "pDataFim",
    "pUsarFallbackCSV",
    "pCaminhoSnapshot",
    "pCaminhoSeed",
    "qDataFimPadrao",
]
# Arquivo .pq -> expressao do expressions.tmdl
EXPRESSION_FILES = {
    "10_fnGetSGS.pq": "fnGetSGS",
    "11_fnGetSnapshot.pq": "fnGetSnapshot",
    "12_fnGetSerie.pq": "fnGetSerie",
    "13_fnLerSeedIndicador.pq": "fnLerSeedIndicador",
}
# Arquivo .pq -> tabela com particao M
TABLE_FILES = {
    "20_DimIndicador.pq": "DimIndicador",
    "21_DimFonte.pq": "DimFonte",
    "40_FatoIndicadores.pq": "FatoIndicadores",
    "41_LogIngestao.pq": "LogIngestao",
}
MEASURES_FILE = "_Measures.tmdl"
NO_FOLDER = "Sem pasta"


@dataclass(frozen=True)
class Measure:
    name: str
    expression: str
    display_folder: str | None = None
    format_string: str | None = None
    description: str | None = None


# --------------------------------------------------------------------------- parsing


def _read_lines(path: Path) -> list[str]:
    return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n").split("\n")


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip("\t"))


def _is_blank(line: str) -> bool:
    return not line.strip()


def _dedent(lines: list[str]) -> str:
    """Remove a identacao (TABs) comum e as linhas em branco das pontas; LF."""
    while lines and _is_blank(lines[0]):
        lines = lines[1:]
    while lines and _is_blank(lines[-1]):
        lines = lines[:-1]
    indents = [_indent(line) for line in lines if not _is_blank(line)]
    common = min(indents) if indents else 0
    return "\n".join("" if _is_blank(line) else line[common:].rstrip() for line in lines)


def _unquote(name: str) -> str:
    name = name.strip()
    if len(name) >= 2 and name[0] == name[-1] == "'":
        return name[1:-1].replace("''", "'")
    return name


def _split_name(rest: str) -> tuple[str, str]:
    """Separa `<nome> = <resto>` (nome possivelmente entre aspas simples)."""
    match = re.match(r"\s*('(?:[^']|'')*'|[^\s=]+)\s*(?:=(.*))?$", rest)
    if not match:
        return rest.strip(), ""
    return _unquote(match.group(1)), (match.group(2) or "").strip()


def _collect_body(lines: list[str], start: int, min_indent: int) -> tuple[list[str], int]:
    """Linhas a partir de `start` ate a primeira nao vazia com indentacao < min_indent."""
    body: list[str] = []
    i = start
    while i < len(lines) and (_is_blank(lines[i]) or _indent(lines[i]) >= min_indent):
        body.append(lines[i])
        i += 1
    return body, i


def parse_tmdl_expressions(path: Path) -> dict[str, str]:
    """name -> texto M (inclui `meta [...]` dos parametros)."""
    lines = _read_lines(path)
    result: dict[str, str] = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.startswith("expression "):
            continue
        name, inline = _split_name(line[len("expression "):])
        if inline:
            result[name] = inline
        else:
            body, i = _collect_body(lines, i, 2)
            result[name] = _dedent(body)
    return result


def parse_tmdl_partitions(tables_dir: Path) -> dict[str, tuple[str, str]]:
    """tabela -> (tipo 'm'|'calculated', corpo)."""
    result: dict[str, tuple[str, str]] = {}
    for path in sorted(Path(tables_dir).glob("*.tmdl")):
        lines = _read_lines(path)
        table = path.stem
        i = 0
        while i < len(lines):
            line = lines[i]
            i += 1
            if line.startswith("table "):
                table = _unquote(line[len("table "):])
                continue
            match = re.match(r"\tpartition\s+(.+?)\s*=\s*(\w+)\s*$", line)
            if not match:
                continue
            kind = match.group(2)
            while i < len(lines) and (_is_blank(lines[i]) or _indent(lines[i]) >= 2):
                prop = lines[i].strip()
                i += 1
                if _indent(lines[i - 1]) != 2 or not prop.startswith("source"):
                    continue
                inline = prop[len("source"):].strip()
                if inline.startswith("="):
                    inline = inline[1:].strip()
                if inline:
                    result[table] = (kind, inline)
                else:
                    body, i = _collect_body(lines, i, 3)
                    result[table] = (kind, _dedent(body))
                break
    return result


def parse_tmdl_measures(path: Path) -> list[Measure]:
    lines = _read_lines(path)
    measures: list[Measure] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.startswith("\tmeasure "):
            continue
        name, inline = _split_name(line[len("\tmeasure "):])
        doc: list[str] = []
        j = i - 2
        while j >= 0 and lines[j].startswith("\t///"):
            doc.insert(0, lines[j].strip()[3:].strip())
            j -= 1
        if inline:
            expression = inline
        else:
            body, i = _collect_body(lines, i, 3)
            expression = _dedent(body)
        props: dict[str, str] = {}
        while i < len(lines) and (_is_blank(lines[i]) or _indent(lines[i]) >= 2):
            prop = lines[i].strip()
            i += 1
            key, sep, value = prop.partition(":")
            if sep and prop and _indent(lines[i - 1]) == 2:
                props[key.strip()] = value.strip()
        measures.append(
            Measure(
                name=name,
                expression=expression,
                display_folder=props.get("displayFolder"),
                format_string=props.get("formatString"),
                description="\n".join(doc) if doc else None,
            )
        )
    return measures


# --------------------------------------------------------------------------- export


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _generated(text: str) -> str:
    return HEADER + "\n\n" + text.rstrip("\n") + "\n"


def _measure_block(measure: Measure) -> str:
    out = []
    if measure.description:
        out += [f"// {line}".rstrip() for line in measure.description.split("\n")]
    if measure.format_string:
        out.append(f"// formatString: {measure.format_string}")
    out.append(f"{measure.name} =")
    out.append(measure.expression)
    return "\n".join(out)


def _clear_generated(directory: Path, pattern: str) -> None:
    for path in directory.glob(pattern):
        if path.is_file() and path.read_bytes().decode("utf-8").startswith(HEADER):
            path.unlink()


def export(definition_dir: Path, powerquery_dir: Path, dax_dir: Path) -> None:
    definition_dir, powerquery_dir, dax_dir = Path(definition_dir), Path(powerquery_dir), Path(dax_dir)
    expressions = parse_tmdl_expressions(definition_dir / "expressions.tmdl")
    partitions = parse_tmdl_partitions(definition_dir / "tables")

    blocks = []
    for name in PARAMETER_ORDER:
        blocks.append(f"// ---- {name} ----\n{expressions[name]}")
    _write(powerquery_dir / "00_parameters.pq", _generated("\n\n".join(blocks)))
    for filename, name in EXPRESSION_FILES.items():
        _write(powerquery_dir / filename, _generated(expressions[name]))
    for filename, table in TABLE_FILES.items():
        kind, body = partitions[table]
        if kind != "m":
            raise ValueError(f"A particao de {table} nao e M")
        _write(powerquery_dir / filename, _generated(body))

    if dax_dir.is_dir():
        _clear_generated(dax_dir, "*.dax")
        _clear_generated(dax_dir / "tables", "*.dax")
    for table, (kind, body) in partitions.items():
        if kind == "calculated" and table != "_Measures":
            _write(dax_dir / "tables" / f"{table}.dax", _generated(body))

    folders: dict[str, list[Measure]] = {}
    for measure in parse_tmdl_measures(definition_dir / "tables" / MEASURES_FILE):
        folders.setdefault(measure.display_folder or NO_FOLDER, []).append(measure)
    for folder, measures in sorted(folders.items()):
        text = "\n\n".join(_measure_block(m) for m in measures)
        _write(dax_dir / f"{folder}.dax", _generated(text))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Exporta o TMDL para powerquery/ e dax/")
    parser.add_argument("--definition", type=Path, default=DEFAULT_DEFINITION)
    parser.add_argument("--powerquery", type=Path, default=DEFAULT_POWERQUERY)
    parser.add_argument("--dax", type=Path, default=DEFAULT_DAX)
    args = parser.parse_args(argv)
    export(args.definition, args.powerquery, args.dax)
    print(f"Exportado para {args.powerquery} e {args.dax}")


if __name__ == "__main__":
    main()
