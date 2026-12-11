"""
Módulo   : sensibilidade.py
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
Descrição: Análises de sensibilidade: gráfico de tornado (uma variável por vez)
           e grade de dois fatores (preço x custo de obra).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from .fluxo import gerar_fluxo
from .indicadores import Resultado, resumir
from .premissas import Premissas, ajustar

Choque = Callable[[Premissas], Premissas]


def calcular(p: Premissas) -> Resultado:
    """Atalho: premissas -> fluxo -> indicadores."""
    return resumir(p, gerar_fluxo(p))


@dataclass(frozen=True)
class Variavel:
    nome: str
    rotulo_pior: str
    rotulo_melhor: str
    pior: Choque
    melhor: Choque


def _fator(caminho: str, fator: float) -> Choque:
    def aplicar(p: Premissas) -> Premissas:
        partes = caminho.split(".")
        atual = p
        for parte in partes:
            atual = getattr(atual, parte)
        return ajustar(p, caminho, atual * fator)

    return aplicar


def _vso(fator: float) -> Choque:
    def aplicar(p: Premissas) -> Premissas:
        v = p.vendas
        p = ajustar(p, "vendas.vso_mensal_obra", min(1.0, v.vso_mensal_obra * fator))
        return ajustar(p, "vendas.vso_mensal_pos_entrega", min(1.0, v.vso_mensal_pos_entrega * fator))

    return aplicar


def _prazo_obra(meses: int) -> Choque:
    def aplicar(p: Premissas) -> Premissas:
        return ajustar(p, "cronograma.duracao_obra_meses", p.cronograma.duracao_obra_meses + meses)

    return aplicar


def variaveis_padrao() -> list[Variavel]:
    """Choques usados no tornado. Pior e melhor caso de cada variável."""
    return [
        Variavel("Preço do m²", "-10%", "+10%", _fator("produto.preco_m2", 0.90), _fator("produto.preco_m2", 1.10)),
        Variavel("Custo de obra", "+10%", "-10%", _fator("custos.custo_obra", 1.10), _fator("custos.custo_obra", 0.90)),
        Variavel("Velocidade de vendas (VSO)", "-30%", "+30%", _vso(0.70), _vso(1.30)),
        Variavel("Prazo de obra", "+6 meses", "-3 meses", _prazo_obra(6), _prazo_obra(-3)),
        Variavel("Terreno", "+20%", "-20%", _fator("custos.terreno", 1.20), _fator("custos.terreno", 0.80)),
    ]


def tornado(p: Premissas, variaveis: list[Variavel] | None = None) -> pd.DataFrame:
    """Recalcula VPL e TIR do projeto choque a choque, uma variável por vez.

    Retorna uma linha por variável, ordenada da maior para a menor amplitude
    de VPL (a variável que mais mexe no resultado aparece primeiro).
    """
    base = calcular(p)
    linhas = []
    for var in variaveis or variaveis_padrao():
        pior, melhor = calcular(var.pior(p)), calcular(var.melhor(p))
        linhas.append(
            {
                "variavel": var.nome,
                "choque_pior": var.rotulo_pior,
                "choque_melhor": var.rotulo_melhor,
                "vpl_base": base.vpl_projeto,
                "vpl_pior": pior.vpl_projeto,
                "vpl_melhor": melhor.vpl_projeto,
                "tir_base_aa": base.tir_projeto_aa,
                "tir_pior_aa": pior.tir_projeto_aa,
                "tir_melhor_aa": melhor.tir_projeto_aa,
                "margem_pior": pior.margem_liquida,
                "margem_melhor": melhor.margem_liquida,
                "amplitude_vpl": abs(melhor.vpl_projeto - pior.vpl_projeto),
            }
        )
    return pd.DataFrame(linhas).sort_values("amplitude_vpl", ascending=False).reset_index(drop=True)


def grade_preco_custo(
    p: Premissas,
    variacoes_preco: tuple[float, ...] = (-0.10, -0.05, 0.0, 0.05, 0.10),
    variacoes_custo: tuple[float, ...] = (-0.10, -0.05, 0.0, 0.05, 0.10),
    metrica: str = "margem_liquida",
) -> pd.DataFrame:
    """Tabela de dois fatores: linhas = variação de preço, colunas = variação de custo."""
    if metrica not in Resultado.__dataclass_fields__:
        raise KeyError(f"métrica desconhecida: {metrica}")
    tabela = np.empty((len(variacoes_preco), len(variacoes_custo)))
    for i, dp in enumerate(variacoes_preco):
        p_preco = ajustar(p, "produto.preco_m2", p.produto.preco_m2 * (1 + dp))
        for j, dc in enumerate(variacoes_custo):
            cenario = ajustar(p_preco, "custos.custo_obra", p.custos.custo_obra * (1 + dc))
            valor = getattr(calcular(cenario), metrica)
            tabela[i, j] = np.nan if valor is None else valor
    return pd.DataFrame(
        tabela,
        index=pd.Index([f"{v:+.0%}" for v in variacoes_preco], name="preço"),
        columns=pd.Index([f"{v:+.0%}" for v in variacoes_custo], name="custo de obra"),
    )
