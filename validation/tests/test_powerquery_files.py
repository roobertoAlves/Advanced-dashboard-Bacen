"""Testes estaticos dos arquivos Power Query (M) em powerquery/."""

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
# Codigos SGS da semente (o codigo 1 fica de fora: um digito gera falsos positivos).
SGS_CODE_LITERAL = re.compile(
    r"\b(432|1178|4189|4389|433|13522|189|20539|21082|20714|27790|1835|27805|3546)\b"
)


def _read(name: str) -> str:
    return (PQ_DIR / name).read_text(encoding="utf-8")


def _all_pq() -> str:
    return "\n".join(_read(name) for name in PQ_FILES)


@pytest.mark.parametrize("name", PQ_FILES + ["README.md"])
def test_file_exists(name):
    assert (PQ_DIR / name).is_file()


@pytest.mark.parametrize("param", PARAMETERS)
def test_parameter_referenced(param):
    assert re.search(rf"\b{param}\b", _all_pq())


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


@pytest.mark.parametrize("name", PQ_FILES)
def test_header_declares_creation_type(name):
    assert "Criado no Power BI Desktop como:" in _read(name)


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


def test_dims_read_seed_via_parameter():
    assert 'pCaminhoSeed & "\\dim_indicador.csv"' in _read("20_DimIndicador.pq")
    assert 'pCaminhoSeed & "\\dim_fonte.csv"' in _read("21_DimFonte.pq")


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
