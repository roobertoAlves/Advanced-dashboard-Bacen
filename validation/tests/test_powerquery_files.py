"""Testes estaticos dos arquivos Power Query (M) em powerquery/."""

import csv
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
PQ_DIR = REPO_ROOT / "powerquery"

PQ_FILES = [
    "00_parameters.pq",
    "10_fnGetSGS.pq",
    "11_fnGetSnapshot.pq",
    "12_fnGetSerie.pq",
    "13_fnLerSeedIndicador.pq",
    "20_DimIndicador.pq",
    "21_DimFonte.pq",
    "30_stg_template.pq",
    "40_FatoIndicadores.pq",
    "41_LogIngestao.pq",
]
PARAMETERS = [
    "pBaseUrl",
    "pDataInicio",
    "pDataFim",
    "pUsarFallbackCSV",
    "pCaminhoSnapshot",
    "pCaminhoSeed",
]
SEED_PATH = PQ_DIR / "seed/dim_indicador.csv"


def _sgs_code_literal() -> re.Pattern:
    """Regex com os codigos SGS da semente (codigos de um digito ficam de fora:
    geram falsos positivos em datas e indices)."""
    with SEED_PATH.open(encoding="utf-8", newline="") as handle:
        codes = sorted({row["CodigoSGS"] for row in csv.DictReader(handle)}, key=int)
    codes = [code for code in codes if len(code) > 1]
    return re.compile(r"\b(" + "|".join(codes) + r")\b")


SGS_CODE_LITERAL = _sgs_code_literal()


def _read(name: str) -> str:
    return (PQ_DIR / name).read_text(encoding="utf-8")


def _all_pq_except_parameters() -> str:
    return "\n".join(_read(name) for name in PQ_FILES if name != "00_parameters.pq")


@pytest.mark.parametrize("name", PQ_FILES + ["README.md"])
def test_file_exists(name):
    assert (PQ_DIR / name).is_file()


@pytest.mark.parametrize("param", PARAMETERS)
def test_parameter_referenced(param):
    # Usado em ao menos uma funcao/consulta (a declaracao nao conta).
    assert re.search(rf"\b{param}\b", _all_pq_except_parameters())


def test_parameters_declared_as_power_bi_parameters():
    text = _read("00_parameters.pq")
    for param in PARAMETERS:
        assert f"// ---- {param} ----" in text
    assert text.count("IsParameterQuery=true") == len(PARAMETERS)


@pytest.mark.parametrize(
    "name, signature",
    [
        ("10_fnGetSGS.pq", "(codigo as number, inicio as date, fim as date, diaria as logical) as table"),
        ("11_fnGetSnapshot.pq", "(codigo as number) as table"),
        ("12_fnGetSerie.pq", "(indicadorID as number) as table"),
        ("13_fnLerSeedIndicador.pq", "() as table"),
    ],
)
def test_function_signatures(name, signature):
    assert signature in _read(name)


@pytest.mark.parametrize("name", PQ_FILES)
def test_no_sgs_code_literal(name):
    match = SGS_CODE_LITERAL.search(_read(name))
    assert match is None, f"{name} contem codigo SGS literal {match.group(0) if match else ''}"


@pytest.mark.parametrize("name", PQ_FILES + ["README.md"])
def test_file_is_ascii(name):
    (PQ_DIR / name).read_bytes().decode("ascii")


GENERATED_FILES = [name for name in PQ_FILES if name != "30_stg_template.pq"]


@pytest.mark.parametrize("name", GENERATED_FILES)
def test_header_declares_generated_from_tmdl(name):
    # Gerados por tools/export_from_tmdl.py; a sincronia e testada em test_exports_in_sync.py.
    assert _read(name).startswith("// Gerado a partir do modelo TMDL")


def test_template_keeps_hand_written_header():
    assert "Criado no Power BI Desktop como:" in _read("30_stg_template.pq")


def test_fn_get_sgs_uses_relative_path_and_manual_status():
    text = _read("10_fnGetSGS.pq")
    assert re.search(r"Web\.Contents\(\s*pBaseUrl\s*,", text)
    assert "RelativePath" in text
    assert "ManualStatusHandling" in text
    assert "Response.Status" in text


def test_fn_get_serie_error_message_names_series():
    text = _read("12_fnGetSerie.pq")
    assert "API indisponivel e snapshot ausente" in text
    assert "pUsarFallbackCSV" in text


def test_sgs_code_regex_built_from_seed():
    assert SGS_CODE_LITERAL.search("serie 432") and SGS_CODE_LITERAL.search("27805")
    assert not SGS_CODE_LITERAL.search("fnGetSerie(1)")


def test_p_data_fim_ships_empty():
    text = _read("00_parameters.pq")
    block = text.split("// ---- pDataFim ----")[1].split("// ----")[0]
    assert re.search(r"^null meta \[IsParameterQuery=true, Type=\"Date\", IsParameterQueryRequired=false\]", block, re.M)
    assert "qDataFimPadrao" in _read("12_fnGetSerie.pq")


def test_dim_indicador_lookup_avoids_query_reference():
    # Evita Formula.Firewall: a semente e lida pela funcao, nao pela consulta DimIndicador.
    seed_fn = _read("13_fnLerSeedIndicador.pq")
    assert 'pCaminhoSeed & "\\dim_indicador.csv"' in seed_fn
    assert "fnLerSeedIndicador()" in _read("20_DimIndicador.pq")
    for name in ("12_fnGetSerie.pq", "40_FatoIndicadores.pq"):
        code = re.sub(r"//[^\n]*", "", _read(name))
        assert "fnLerSeedIndicador()" in code
        assert not re.search(r"\bDimIndicador\b", code), name


def test_dims_read_seed_via_parameter():
    assert 'pCaminhoSeed & "\\dim_fonte.csv"' in _read("21_DimFonte.pq")


def test_fn_get_sgs_guards_empty_range():
    assert re.search(r"if inicio > fim then\s*\{\}", _read("10_fnGetSGS.pq"))


@pytest.mark.parametrize("name", PQ_FILES)
def test_let_in_balanced(name):
    # Uma passada: literais de texto viram "" e comentarios // sao removidos.
    code = re.sub(
        r'"(?:[^"]|"")*"|//[^\n]*',
        lambda m: '""' if m.group(0).startswith('"') else "",
        _read(name),
    )
    lets = len(re.findall(r"\blet\b", code))
    ins = len(re.findall(r"\bin\b", code))
    assert lets == ins
    for open_, close in ("()", "[]", "{}"):
        assert code.count(open_) == code.count(close), f"{name}: {open_}{close}"


def test_fn_get_sgs_treats_404_as_empty_window():
    # O SGS responde 404 "Value(s) not found" para janela sem dados.
    code = re.sub(r"//[^\n]*", "", _read("10_fnGetSGS.pq"))
    assert re.search(r"if Status = 404 then\s*\{\}", code)
    assert "Status >= 400" in code


def test_log_ingestao_lists_every_indicator():
    # Serie sem linhas (so 404) deve aparecer com Linhas = 0: parte da consulta
    # DimIndicador com juncao externa; ler a semente aqui recriaria o Formula.Firewall.
    code = re.sub(r"//[^\n]*", "", _read("41_LogIngestao.pq"))
    assert re.search(r"\bDimIndicador\b", code)
    assert "JoinKind.LeftOuter" in code or "Table.NestedJoin" in code
    assert "fnLerSeedIndicador" not in code
    assert '"Nenhuma"' in code
