"""
Testes   : sensibilidade, exportação para Excel e formatação brasileira
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
"""

import io
from pathlib import Path

import pandas as pd
import pytest

from viabilidade import ajustar, calcular, carregar_premissas, gerar_fluxo, grade_preco_custo, resumir, tornado
from viabilidade.formatacao import brl, brl_milhoes, pct
from viabilidade.relatorio import gerar_excel_bytes, salvar_excel

ARQUIVO = Path(__file__).resolve().parents[1] / "dados" / "premissas_exemplo.yaml"


@pytest.fixture(scope="module")
def premissas():
    return carregar_premissas(ARQUIVO)


def test_preco_maior_aumenta_vpl_e_custo_maior_reduz(premissas):
    base = calcular(premissas).vpl_projeto
    assert calcular(ajustar(premissas, "produto.preco_m2", premissas.produto.preco_m2 * 1.1)).vpl_projeto > base
    assert calcular(ajustar(premissas, "custos.custo_obra", premissas.custos.custo_obra * 1.1)).vpl_projeto < base


def test_tornado_ordenado_por_amplitude(premissas):
    tor = tornado(premissas)
    assert list(tor["amplitude_vpl"]) == sorted(tor["amplitude_vpl"], reverse=True)
    assert (tor["vpl_pior"] <= tor["vpl_base"] + 1e-6).all()
    assert (tor["vpl_melhor"] >= tor["vpl_base"] - 1e-6).all()


def test_grade_centro_igual_ao_caso_base(premissas):
    grade = grade_preco_custo(premissas)
    assert grade.loc["+0%", "+0%"] == pytest.approx(calcular(premissas).margem_liquida)
    assert grade.shape == (5, 5)


def test_excel_tem_todas_as_abas(premissas):
    fluxo = gerar_fluxo(premissas)
    r = resumir(premissas, fluxo)
    conteudo = gerar_excel_bytes(premissas, fluxo, r, tornado(premissas), grade_preco_custo(premissas))
    abas = pd.ExcelFile(io.BytesIO(conteudo)).sheet_names
    assert abas == ["Resumo", "DRE gerencial", "Fluxo mensal", "Tornado", "Grade preço x custo", "Premissas"]


def test_salvar_excel_nao_sobrescreve(tmp_path):
    primeiro = salvar_excel(b"a", tmp_path, "teste")
    segundo = salvar_excel(b"b", tmp_path, "teste")
    assert primeiro != segundo
    assert primeiro.read_bytes() == b"a"


def test_formatacao_brasileira():
    assert brl(1234567.891, 2) == "R$ 1.234.567,89"
    assert brl(-1500) == "-R$ 1.500"
    assert brl_milhoes(71_400_000) == "R$ 71,4 mi"
    assert pct(0.125) == "12,5%"
    assert pct(None) == "—"
