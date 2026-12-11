"""
Testes   : indicadores financeiros (VPL, TIR, exposição, payback, taxas)
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
"""

import math

import pytest

from viabilidade.indicadores import (
    exposicao_maxima,
    payback,
    quantidade_de_tirs,
    taxa_anual_para_mensal,
    taxa_mensal_para_anual,
    tir,
    vpl,
)


def test_vpl_zero_na_propria_taxa():
    # -100 hoje e +110 em um mês: VPL a 10% a.m. é zero
    assert vpl([-100, 110], 0.10) == pytest.approx(0.0, abs=1e-9)


def test_vpl_taxa_zero_e_soma_simples():
    assert vpl([-100, 30, 30, 50], 0.0) == pytest.approx(10.0)


def test_tir_caso_simples():
    assert tir([-100, 110]) == pytest.approx(0.10, abs=1e-9)


def test_tir_zera_o_vpl():
    fluxos = [-1000, 100, 200, 300, 400, 500]
    taxa = tir(fluxos)
    assert vpl(fluxos, taxa) == pytest.approx(0.0, abs=1e-6)


def test_tir_bate_com_numpy_financial():
    npf = pytest.importorskip("numpy_financial")
    fluxos = [-500, -300, 120, 180, 260, 400, -50, 90]
    assert tir(fluxos) == pytest.approx(npf.irr(fluxos), abs=1e-9)


def test_tir_inexistente_sem_troca_de_sinal():
    assert tir([100, 50, 10]) is None
    assert tir([-100, -50]) is None


def test_deteccao_de_multiplas_tirs():
    # (1 + i)^2 com raízes em 10% e 20%: -100 + 230/(1+i) - 132/(1+i)^2 = 0
    assert quantidade_de_tirs([-100, 230, -132]) == 2
    assert quantidade_de_tirs([-100, 110]) == 1


def test_conversao_de_taxas_ida_e_volta():
    mensal = taxa_anual_para_mensal(0.12)
    assert mensal == pytest.approx(0.00948879, abs=1e-8)
    assert taxa_mensal_para_anual(mensal) == pytest.approx(0.12, abs=1e-12)


def test_exposicao_maxima_e_mes():
    valor, mes = exposicao_maxima([-10, -20, 5, -15, 50])
    assert valor == pytest.approx(40.0)
    assert mes == 3


def test_exposicao_zero_quando_nunca_negativo():
    assert exposicao_maxima([10, 5, -3]) == (0.0, 0)


def test_payback_primeiro_mes_sem_volta_ao_negativo():
    assert payback([-100, 60, 50, -20, 30]) == 4  # acumulado: -100, -40, 10, -10, 20
    assert payback([-100, 50]) is None


def test_payback_mes_zero_quando_ja_comeca_positivo():
    assert payback([10, 5]) == 0


def test_vpl_aceita_lista_vazia_de_forma_segura():
    assert math.isclose(vpl([], 0.01), 0.0)
