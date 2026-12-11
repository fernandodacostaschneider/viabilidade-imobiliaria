"""
Módulo   : fluxo.py
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
Descrição: Gera o fluxo de caixa mensal do empreendimento a partir das premissas.

Convenção de sinais: entradas de caixa positivas, saídas negativas.
O fluxo do PROJETO não considera financiamento; o fluxo do ACIONISTA soma
as liberações, os juros e a amortização do financiamento à produção.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .premissas import Premissas

LIMIAR_SOBRA_ESTOQUE = 0.5  # unidades: abaixo disso o resto do estoque é vendido no mês


def curva_s(duracao: int) -> np.ndarray:
    """Pesos mensais da obra em curva S (função smoothstep F(x) = 3x² - 2x³).

    Retorna um vetor de tamanho `duracao` que soma 1. O desembolso é menor no
    início e no fim da obra e maior no meio, como em um cronograma físico típico.
    """
    if duracao < 1:
        raise ValueError("a duração da obra deve ser pelo menos 1 mês")
    x = np.linspace(0.0, 1.0, duracao + 1)
    acumulado = 3 * x**2 - 2 * x**3
    return np.diff(acumulado)


def projetar_vendas(p: Premissas) -> tuple[np.ndarray, float]:
    """Unidades vendidas por mês e unidades liquidadas à força no mês-limite.

    Regra: no lançamento vende-se uma fração do estoque; depois, a cada mês,
    vende-se VSO x estoque remanescente (VSO de obra até a entrega e VSO
    pós-entrega depois). Se sobrar menos de meia unidade, vende-se o resto.
    No mês-limite de vendas, o estoque que restar é vendido de uma vez e
    registrado como liquidação forçada (sinal de premissa otimista de prazo).
    """
    n = p.cronograma.horizonte_meses + 1
    vendidas = np.zeros(n)
    estoque = float(p.produto.unidades)
    liquidado = 0.0

    for mes in range(n):
        if mes < p.cronograma.mes_lancamento or estoque <= 0:
            continue
        if mes == p.cronograma.mes_lancamento:
            venda = p.vendas.pct_vendido_lancamento * estoque
        elif mes < p.mes_entrega:
            venda = p.vendas.vso_mensal_obra * estoque
        else:
            venda = p.vendas.vso_mensal_pos_entrega * estoque

        if estoque - venda < LIMIAR_SOBRA_ESTOQUE:
            venda = estoque
        if mes == p.mes_limite_vendas and estoque - venda > 0:
            liquidado = estoque - venda
            venda = estoque

        vendidas[mes] = venda
        estoque -= venda

    return vendidas, liquidado


def projetar_recebimentos(p: Premissas, valor_vendido: np.ndarray) -> np.ndarray:
    """Distribui o valor de cada safra de vendas conforme o fluxo de pagamento.

    Venda antes da entrega: ato no mês da venda; mensais divididas igualmente
    do mês seguinte até o mês da entrega (inclui a parcela de chaves); repasse
    bancário no mês de repasse.
    Venda após a entrega (unidade pronta): ato no mês da venda e o saldo no
    mês da venda + defasagem de repasse.
    """
    n = len(valor_vendido)
    receb = np.zeros(n)
    r = p.recebimento
    entrega, repasse = p.mes_entrega, p.mes_repasse
    defasagem = p.cronograma.defasagem_repasse_meses

    for mes, valor in enumerate(valor_vendido):
        if valor == 0:
            continue
        if mes < entrega:
            receb[mes] += r.pct_ato * valor
            meses_parcelas = range(mes + 1, entrega + 1)
            parcela = r.pct_mensais_obra * valor / len(meses_parcelas)
            for m in meses_parcelas:
                receb[m] += parcela
            receb[repasse] += r.pct_repasse * valor
        else:
            receb[mes] += r.pct_ato_pronto * valor
            receb[mes + defasagem] += (1 - r.pct_ato_pronto) * valor
    return receb


def _distribuir_linear(n: int, total: float, inicio: int, fim: int) -> np.ndarray:
    """Distribui `total` igualmente entre os meses inicio..fim (inclusive)."""
    vetor = np.zeros(n)
    inicio, fim = max(0, inicio), min(n - 1, fim)
    if fim < inicio:
        fim = inicio
    vetor[inicio : fim + 1] = total / (fim - inicio + 1)
    return vetor


def projetar_financiamento(p: Premissas, obra: np.ndarray) -> dict[str, np.ndarray]:
    """Financiamento à produção (plano empresário), em versão simplificada.

    - Liberações: % financiado x desembolso de obra do mês, a partir de
      (início da obra + defasagem) até o último mês de obra. Sem retroativo.
    - Juros: taxa mensal equivalente x saldo devedor do início do mês;
      pagos no mês ou capitalizados ao saldo, conforme a premissa.
    - Amortização: saldo total quitado no mês do repasse (os repasses dos
      clientes liquidam a dívida).
    """
    n = len(obra)
    zeros = {chave: np.zeros(n) for chave in ("liberacao", "juros_pagos", "amortizacao", "saldo_devedor")}
    f = p.financiamento
    if not f.ativo or f.pct_custo_obra == 0:
        return zeros

    taxa_mensal = (1 + f.taxa_juros_aa) ** (1 / 12) - 1
    primeiro = p.cronograma.mes_inicio_obra + f.defasagem_liberacao_meses
    liberacao, juros_pagos, amortizacao, saldo_fim = (np.zeros(n) for _ in range(4))
    saldo = 0.0

    for mes in range(n):
        juros = saldo * taxa_mensal
        if f.capitalizar_juros:
            saldo += juros
        else:
            juros_pagos[mes] = juros
        if primeiro <= mes < p.mes_entrega:
            liberacao[mes] = -obra[mes] * f.pct_custo_obra  # obra é negativa
            saldo += liberacao[mes]
        if mes == p.mes_repasse:
            amortizacao[mes] = saldo
            saldo = 0.0
        saldo_fim[mes] = saldo

    return {
        "liberacao": liberacao,
        "juros_pagos": -juros_pagos,
        "amortizacao": -amortizacao,
        "saldo_devedor": saldo_fim,
    }


def gerar_fluxo(p: Premissas) -> pd.DataFrame:
    """Monta o fluxo de caixa mensal completo do empreendimento."""
    p.validar()
    n = p.cronograma.horizonte_meses + 1
    k = p.custos

    unidades, liquidado = projetar_vendas(p)
    valor_vendido = unidades * p.preco_unidade
    receita = projetar_recebimentos(p, valor_vendido)

    terreno = -_distribuir_linear(n, k.terreno, 0, k.parcelas_terreno - 1)
    projetos = -_distribuir_linear(n, k.projetos_legalizacao, 0, p.cronograma.mes_inicio_obra - 1)
    obra = np.zeros(n)
    ini, dur = p.cronograma.mes_inicio_obra, p.cronograma.duracao_obra_meses
    obra[ini : ini + dur] = -k.custo_obra * curva_s(dur)
    comissao = -k.pct_comissao_vgv * valor_vendido
    marketing = -_distribuir_linear(n, k.pct_marketing_vgv * p.vgv, p.cronograma.mes_lancamento - 3, p.mes_entrega)
    administracao = -k.pct_administracao_receita * receita
    tributos = -k.aliquota_tributos_receita * receita

    fluxo_projeto = receita + terreno + projetos + obra + comissao + marketing + administracao + tributos
    fin = projetar_financiamento(p, obra)
    fluxo_acionista = fluxo_projeto + fin["liberacao"] + fin["juros_pagos"] + fin["amortizacao"]

    datas = pd.period_range(start=p.data_base, periods=n, freq="M").strftime("%Y-%m")
    df = pd.DataFrame(
        {
            "data": datas,
            "unidades_vendidas": unidades,
            "estoque_final": p.produto.unidades - np.cumsum(unidades),
            "valor_vendido": valor_vendido,
            "receita_recebida": receita,
            "terreno": terreno,
            "projetos_legalizacao": projetos,
            "obra": obra,
            "comissao": comissao,
            "marketing": marketing,
            "administracao": administracao,
            "tributos": tributos,
            "fluxo_projeto": fluxo_projeto,
            "financiamento_liberacao": fin["liberacao"],
            "financiamento_juros": fin["juros_pagos"],
            "financiamento_amortizacao": fin["amortizacao"],
            "saldo_devedor": fin["saldo_devedor"],
            "fluxo_acionista": fluxo_acionista,
        }
    )
    df.index.name = "mes"
    df["saldo_acumulado_projeto"] = df["fluxo_projeto"].cumsum()
    df["saldo_acumulado_acionista"] = df["fluxo_acionista"].cumsum()
    df["estoque_final"] = df["estoque_final"].clip(lower=0).round(6)
    df.attrs["unidades_liquidadas_no_limite"] = float(liquidado)
    return df
