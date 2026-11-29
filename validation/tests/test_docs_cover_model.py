"""Cobertura da documentacao: medidas, colunas e relacoes do TMDL aparecem nos docs."""

import re
from pathlib import Path

import pytest

from tools.export_from_tmdl import parse_tmdl_measures

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFINITION = REPO_ROOT / "powerbi/BacenFinancialIntelligence.SemanticModel/definition"
TABLES_DIR = DEFINITION / "tables"
DOCS = REPO_ROOT / "docs"

# Os documentos .md nao sao versionados; o teste so roda onde eles existem localmente.
pytestmark = pytest.mark.skipif(
    not (DOCS / "dicionario-de-dados.md").exists(), reason="docs locais ausentes"
)


def _read(name: str) -> str:
    return (DOCS / name).read_text(encoding="utf-8")


def _unquote(name: str) -> str:
    name = name.strip()
    if len(name) >= 2 and name[0] == name[-1] == "'":
        return name[1:-1].replace("''", "'")
    return name


def _columns() -> dict[str, list[str]]:
    """tabela -> colunas declaradas no TMDL (inclui ocultas)."""
    result: dict[str, list[str]] = {}
    for path in sorted(TABLES_DIR.glob("*.tmdl")):
        text = path.read_text(encoding="utf-8-sig")
        result[path.stem] = [
            _unquote(m.group(1)) for m in re.finditer(r"^\tcolumn (.+?)\s*$", text, re.M)
        ]
    return result


def _relationships() -> list[tuple[str, str]]:
    text = (DEFINITION / "relationships.tmdl").read_text(encoding="utf-8-sig")
    pairs = re.findall(r"fromColumn: (\w+)\.\w+\s+toColumn: (\w+)\.\w+", text)
    return pairs


def test_every_measure_is_documented():
    doc = _read("biblioteca-dax.md")
    measures = parse_tmdl_measures(TABLES_DIR / "_Measures.tmdl")
    assert len(measures) == 50
    missing = [
        m.name
        for m in measures
        if not re.search(rf"^#{{2,4}} {re.escape(m.name)}\s*$|\*\*{re.escape(m.name)}\*\*", doc, re.M)
    ]
    assert not missing, f"medidas sem secao em biblioteca-dax.md: {missing}"


def test_every_column_is_in_the_data_dictionary():
    doc = _read("dicionario-de-dados.md")
    missing = []
    for table, columns in _columns().items():
        assert columns, f"{table} sem colunas no TMDL"
        for column in columns:
            pattern = rf"^\|\s*`?{re.escape(table)}`?\s*\|\s*`?{re.escape(column)}`?\s*\|"
            if not re.search(pattern, doc, re.M):
                missing.append(f"{table}[{column}]")
    assert not missing, f"colunas ausentes em dicionario-de-dados.md: {missing}"


def test_dimensional_model_mentions_every_relationship():
    doc = _read("modelo-dimensional.md")
    pairs = _relationships()
    assert len(pairs) == 4
    for source, target in pairs:
        pattern = rf"{source}.*{target}|{target}.*{source}"
        assert re.search(pattern, doc), f"relacao {source} -> {target} nao documentada"
    assert "erDiagram" in doc
