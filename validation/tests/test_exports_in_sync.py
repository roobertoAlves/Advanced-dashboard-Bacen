"""Os .pq e .dax versionados sao copias geradas do modelo TMDL (fonte da verdade)."""

from pathlib import Path

import pytest

from tools.export_from_tmdl import (
    Measure,
    EXPRESSION_FILES,
    PARAMETER_ORDER,
    TABLE_FILES,
    export,
    parse_tmdl_expressions,
    parse_tmdl_measures,
    parse_tmdl_partitions,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFINITION = REPO_ROOT / "powerbi/BacenFinancialIntelligence.SemanticModel/definition"
PQ_DIR = REPO_ROOT / "powerquery"
DAX_DIR = REPO_ROOT / "dax"
COMMAND = "python -m tools.export_from_tmdl"


def _tmdl(text: str) -> str:
    return text.replace("\n", "\r\n")


EXPRESSIONS = _tmdl(
    'expression pBaseUrl = "https://x/" meta [IsParameterQuery=true, Type="Text"]\n'
    "\tlineageTag: aaa\n"
    "\n"
    "\tannotation PBI_ResultType = Text\n"
    "\n"
    "expression fnDobro =\n"
    "\t\t(n as number) as number =>\n"
    "\t\t\tlet\n"
    "\t\t\t    x = n * 2\n"
    "\t\t\tin\n"
    "\t\t\t    x\n"
    "\t\t\n"
    "\t\t// fim\n"
    "\tlineageTag: bbb\n"
    "\n"
    "\tannotation PBI_ResultType = Function\n"
)

TABLE_M = _tmdl(
    "table T1\n"
    "\tlineageTag: t1\n"
    "\n"
    "\tcolumn A\n"
    "\t\tsourceColumn: A\n"
    "\n"
    "\tpartition T1 = m\n"
    "\t\tmode: import\n"
    "\t\tsource =\n"
    "\t\t\t\tlet\n"
    "\t\t\t\t    S = 1,\n"
    "\t\t\t\t\n"
    "\t\t\t\t    R = S + 1\n"
    "\t\t\t\tin\n"
    "\t\t\t\t    R\n"
    "\n"
    "\tannotation PBI_ResultType = Table\n"
)

TABLE_CALC = _tmdl(
    "table T2\n"
    "\tlineageTag: t2\n"
    "\n"
    "\tpartition T2 = calculated\n"
    "\t\tmode: import\n"
    "\t\tsource =\n"
    "\t\t\t\tVAR _a = 1\n"
    "\t\t\t\tRETURN\n"
    "\t\t\t\t    _a\n"
    "\n"
    "\tannotation PBI_Id = x\n"
)

MEASURES = _tmdl(
    "table _Measures\n"
    "\tlineageTag: m\n"
    "\n"
    "\t/// Conta linhas.\n"
    "\t/// Segunda linha.\n"
    "\tmeasure 'Record Count' = COUNTROWS(Fato)\n"
    "\t\tformatString: #,0\n"
    "\t\tdisplayFolder: 00 Base\n"
    "\t\tlineageTag: m1\n"
    "\n"
    "\tmeasure Soma =\n"
    "\t\t\tVAR _x = 1\n"
    "\t\t\tRETURN\n"
    "\t\t\t    _x + 1\n"
    "\t\tdisplayFolder: 10 Outros\n"
    "\t\tunknownProp: ignorada\n"
    "\t\tlineageTag: m2\n"
    "\n"
    "\tcolumn Dummy\n"
    "\t\tisHidden\n"
)


def _required_filler() -> tuple[str, dict[str, str]]:
    """Expressoes e tabelas M que export() exige alem das usadas nos testes."""
    expressions = "".join(
        f"expression {name} = 1\n\tlineageTag: x\n\n"
        for name in PARAMETER_ORDER
        if name != "pBaseUrl"
    ) + "".join(f"expression {name} =\n\t\t1\n\tlineageTag: x\n\n" for name in EXPRESSION_FILES.values() if name != "fnDobro")
    tables = {
        table: f"table {table}\n\tpartition {table} = m\n\t\tmode: import\n\t\tsource =\n\t\t\t\t{table}\n"
        for table in TABLE_FILES.values()
    }
    return expressions, tables


@pytest.fixture
def synthetic(tmp_path):
    definition = tmp_path / "definition"
    (definition / "tables").mkdir(parents=True)
    filler, filler_tables = _required_filler()
    (definition / "expressions.tmdl").write_bytes((EXPRESSIONS + _tmdl("\n" + filler)).encode())
    for table, text in filler_tables.items():
        (definition / "tables" / f"{table}.tmdl").write_bytes(_tmdl(text).encode())
    (definition / "tables" / "T1.tmdl").write_bytes(TABLE_M.encode())
    (definition / "tables" / "T2.tmdl").write_bytes(TABLE_CALC.encode())
    (definition / "tables" / "_Measures.tmdl").write_bytes(MEASURES.encode())
    return definition


def test_parse_expressions(synthetic):
    result = parse_tmdl_expressions(synthetic / "expressions.tmdl")
    assert list(result)[:2] == ["pBaseUrl", "fnDobro"]
    assert result["pBaseUrl"] == '"https://x/" meta [IsParameterQuery=true, Type="Text"]'
    assert result["fnDobro"] == (
        "(n as number) as number =>\n"
        "\tlet\n"
        "\t    x = n * 2\n"
        "\tin\n"
        "\t    x\n"
        "\n"
        "// fim"
    )


def test_parse_partitions(synthetic):
    result = parse_tmdl_partitions(synthetic / "tables")
    assert result["T1"] == ("m", "let\n    S = 1,\n\n    R = S + 1\nin\n    R")
    assert result["T2"] == ("calculated", "VAR _a = 1\nRETURN\n    _a")
    assert "_Measures" not in result


def test_parse_measures(synthetic):
    first, second = parse_tmdl_measures(synthetic / "tables" / "_Measures.tmdl")
    assert first == Measure(
        name="Record Count",
        expression="COUNTROWS(Fato)",
        display_folder="00 Base",
        format_string="#,0",
        description="Conta linhas.\nSegunda linha.",
    )
    assert second.name == "Soma"
    assert second.expression == "VAR _x = 1\nRETURN\n    _x + 1"
    assert second.display_folder == "10 Outros"
    assert second.format_string is None
    assert second.description is None


def test_export_round_trip(synthetic, tmp_path):
    pq, dax = tmp_path / "pq", tmp_path / "dax"
    export(synthetic, pq, dax)
    assert (dax / "00 Base.dax").read_text(encoding="utf-8") == (
        "// Gerado a partir do modelo TMDL (powerbi/BacenFinancialIntelligence."
        "SemanticModel/definition). Nao edite este arquivo; edite o modelo e rode: "
        f"{COMMAND}\n"
        "\n"
        "// Conta linhas.\n"
        "// Segunda linha.\n"
        "// formatString: #,0\n"
        "Record Count =\n"
        "COUNTROWS(Fato)\n"
    )
    assert "Soma =\nVAR _x = 1" in (dax / "10 Outros.dax").read_text(encoding="utf-8")
    table = (dax / "tables" / "T2.dax").read_text(encoding="utf-8")
    assert table.endswith("VAR _a = 1\nRETURN\n    _a\n")
    # Deterministico: nova exportacao gera os mesmos bytes.
    again = tmp_path / "dax2"
    export(synthetic, tmp_path / "pq2", again)
    for path in dax.rglob("*.dax"):
        assert path.read_bytes() == (again / path.relative_to(dax)).read_bytes()
        assert b"\r" not in path.read_bytes()


def _generated_files(root: Path) -> set[Path]:
    return {p.relative_to(root) for p in root.rglob("*") if p.is_file() and p.suffix in {".pq", ".dax"}}


def test_exports_match_repo(tmp_path):
    pq, dax = tmp_path / "powerquery", tmp_path / "dax"
    export(DEFINITION, pq, dax)
    stale = []
    for generated_root, repo_root in ((pq, PQ_DIR), (dax, DAX_DIR)):
        for rel in sorted(_generated_files(generated_root)):
            committed = repo_root / rel
            expected = (generated_root / rel).read_bytes().decode("utf-8")
            if not committed.is_file() or committed.read_bytes().decode("utf-8").replace("\r\n", "\n") != expected:
                stale.append(str(committed.relative_to(REPO_ROOT)))
        if repo_root == DAX_DIR:
            extra = _generated_files(repo_root) - _generated_files(generated_root)
            stale += [f"dax/{p} (nao gerado pelo modelo)" for p in sorted(extra)]
    assert not stale, f"Arquivos defasados em relacao ao TMDL: {stale}. Rode: {COMMAND}"


def test_hand_maintained_template_is_not_generated(tmp_path):
    export(DEFINITION, tmp_path / "pq", tmp_path / "dax")
    assert not (tmp_path / "pq" / "30_stg_template.pq").exists()
