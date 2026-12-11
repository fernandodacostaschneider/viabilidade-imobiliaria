"""
Testes   : fluxo de caixa mensal e premissas
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider

Testes de conservação: o que entra nas premissas precisa sair inteiro no
fluxo (unidades, VGV, custo de obra, financiamento, tributos).
"""

from pathlib import Path

import numpy as np
import pytest

from viabilidade import PremissaInvalida, ajustar, carregar_premissas, curva_s, gerar_fluxo, resumir
from viabilidade.premissas import premissas_de_dict, premissas_para_dict

ARQUIVO = Path(__file__).resolve().parents[1] / "dados" / "premissas_exemplo.yaml"


@pytest.fixture(scope="module")
def premissas():
    return carregar_premissas(ARQUIVO)


@pytest.fixture(scope="module")
def fluxo(premissas):
    return gerar_fluxo(premissas)


def test_curva_s_soma_um_e_tem_pico_no_meio():
    pesos = curva_s(30)
    assert pesos.sum() == pytest.approx(1.0)
    assert len(pesos) == 30
    assert pesos.argmax() in (14, 15)
    assert (pesos > 0).all()


def test_todas_as_unidades_sao_vendidas(premissas, fluxo):
    assert fluxo["unidades_vendidas"].sum() == pytest.approx(premissas.produto.unidades)
    assert fluxo["estoque_final"].iloc[-1] == pytest.approx(0.0)


def test_nada_vendido_antes_do_lancamento(premissas, fluxo):
    assert fluxo["unidades_vendidas"].iloc[: premissas.cronograma.mes_lancamento].sum() == 0


def test_receita_recebida_igual_ao_vgv(premissas, fluxo):
    # Moeda constante e todas as safras quitadas dentro do horizonte
    assert fluxo["receita_recebida"].sum() == pytest.approx(premissas.vgv, rel=1e-12)


def test_custo_de_obra_integral_e_dentro_do_prazo(premissas, fluxo):
    assert -fluxo["obra"].sum() == pytest.approx(premissas.custos.custo_obra)
    ini = premissas.cronograma.mes_inicio_obra
    fim = premissas.mes_entrega
    assert fluxo["obra"].iloc[:ini].sum() == 0
    assert fluxo["obra"].iloc[fim:].sum() == 0


def test_tributos_e_administracao_proporcionais_a_receita(premissas, fluxo):
    receita = fluxo["receita_recebida"]
    np.testing.assert_allclose(-fluxo["tributos"], premissas.custos.aliquota_tributos_receita * receita)
    np.testing.assert_allclose(-fluxo["administracao"], premissas.custos.pct_administracao_receita * receita)


def test_financiamento_libera_e_quita_tudo(premissas, fluxo):
    liberado = fluxo["financiamento_liberacao"].sum()
    amortizado = -fluxo["financiamento_amortizacao"].sum()
    assert liberado > 0
    assert amortizado == pytest.approx(liberado)  # juros pagos no mês: saldo = principal
    assert fluxo["saldo_devedor"].iloc[-1] == pytest.approx(0.0)
    assert fluxo["financiamento_amortizacao"].iloc[premissas.mes_repasse] < 0


def test_juros_capitalizados_aumentam_a_amortizacao(premissas):
    capitalizado = ajustar(premissas, "financiamento.capitalizar_juros", True)
    f = gerar_fluxo(capitalizado)
    assert f["financiamento_juros"].sum() == 0
    assert -f["financiamento_amortizacao"].sum() > f["financiamento_liberacao"].sum()


def test_sem_financiamento_fluxos_iguais(premissas):
    sem = ajustar(premissas, "financiamento.ativo", False)
    f = gerar_fluxo(sem)
    np.testing.assert_allclose(f["fluxo_projeto"], f["fluxo_acionista"])


def test_resultado_e_soma_do_fluxo(premissas, fluxo):
    r = resumir(premissas, fluxo)
    assert r.resultado_projeto == pytest.approx(fluxo["fluxo_projeto"].sum())
    assert r.resultado_projeto - r.resultado_acionista == pytest.approx(r.juros_financiamento)
    assert r.exposicao_acionista < r.exposicao_projeto  # o financiamento reduz a exposição


def test_premissas_ida_e_volta_por_dicionario(premissas):
    assert premissas_de_dict(premissas_para_dict(premissas)) == premissas


def test_recebimento_que_nao_soma_100_e_rejeitado(premissas):
    with pytest.raises(PremissaInvalida, match="deve somar"):
        ajustar(premissas, "recebimento.pct_repasse", 0.50)


def test_campo_ausente_e_apontado(premissas):
    dados = premissas_para_dict(premissas)
    del dados["custos"]["custo_obra"]
    with pytest.raises(PremissaInvalida, match="custos.custo_obra"):
        premissas_de_dict(dados)


def test_horizonte_curto_e_rejeitado(premissas):
    with pytest.raises(PremissaInvalida, match="horizonte"):
        ajustar(premissas, "cronograma.horizonte_meses", premissas.mes_repasse)


def test_vendas_lentas_geram_liquidacao_no_limite(premissas):
    lenta = ajustar(premissas, "vendas.vso_mensal_pos_entrega", 0.01)
    lenta = ajustar(lenta, "vendas.vso_mensal_obra", 0.01)
    f = gerar_fluxo(lenta)
    r = resumir(lenta, f)
    assert r.unidades_liquidadas_no_limite > 0
    assert f["receita_recebida"].sum() == pytest.approx(lenta.vgv)


def test_arquivo_inexistente(tmp_path):
    with pytest.raises(FileNotFoundError):
        carregar_premissas(tmp_path / "nao_existe.yaml")
