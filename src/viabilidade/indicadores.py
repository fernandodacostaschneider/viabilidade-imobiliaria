"""
Módulo   : indicadores.py
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
Descrição: Indicadores de viabilidade: VPL, TIR, exposição máxima de caixa,
           payback e o resumo gerencial do empreendimento.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Sequence

import numpy as np
import pandas as pd

from .premissas import Premissas


# --------------------------------------------------------------------------- #
# Conversão de taxas
# --------------------------------------------------------------------------- #
def taxa_anual_para_mensal(taxa_aa: float) -> float:
    """Taxa efetiva equivalente: (1 + a.a.)^(1/12) - 1."""
    return (1 + taxa_aa) ** (1 / 12) - 1


def taxa_mensal_para_anual(taxa_am: float) -> float:
    """Taxa efetiva equivalente: (1 + a.m.)^12 - 1."""
    return (1 + taxa_am) ** 12 - 1


# --------------------------------------------------------------------------- #
# Indicadores de fluxo de caixa
# --------------------------------------------------------------------------- #
def vpl(fluxos: Sequence[float], taxa_mensal: float) -> float:
    """Valor presente líquido na data-base (mês 0): soma de F_t / (1 + i)^t."""
    fluxos = np.asarray(fluxos, dtype=float)
    t = np.arange(len(fluxos))
    return float(np.sum(fluxos / (1 + taxa_mensal) ** t))


def tir(fluxos: Sequence[float], limite_inferior: float = -0.99, limite_superior: float = 1.0) -> float | None:
    """Taxa interna de retorno mensal, ou None se não houver.

    Método: varredura em malha para achar o primeiro intervalo com troca de
    sinal do VPL e bissecção até precisão de 1e-12. Com mais de uma troca de
    sinal no fluxo pode haver várias TIRs; a função devolve a menor raiz
    encontrada na faixa e o resumo sinaliza o caso.
    """
    fluxos = np.asarray(fluxos, dtype=float)
    if not (np.any(fluxos > 0) and np.any(fluxos < 0)):
        return None

    malha, trocas = _intervalos_com_raiz(fluxos, limite_inferior, limite_superior)
    if len(trocas) == 0:
        return None

    baixo, alto = malha[trocas[0]], malha[trocas[0] + 1]
    vpl_baixo = vpl(fluxos, baixo)
    for _ in range(200):
        meio = (baixo + alto) / 2
        vpl_meio = vpl(fluxos, meio)
        if abs(vpl_meio) < 1e-9 or (alto - baixo) < 1e-12:
            return float(meio)
        if np.sign(vpl_meio) == np.sign(vpl_baixo):
            baixo, vpl_baixo = meio, vpl_meio
        else:
            alto = meio
    return float((baixo + alto) / 2)


def _intervalos_com_raiz(
    fluxos: np.ndarray, limite_inferior: float = -0.99, limite_superior: float = 1.0
) -> tuple[np.ndarray, np.ndarray]:
    """Malha de taxas mensais e índices dos intervalos onde o VPL troca de sinal."""
    malha = np.linspace(limite_inferior, limite_superior, 2_000)
    t = np.arange(len(fluxos))
    valores = np.array([np.sum(fluxos / (1 + taxa) ** t) for taxa in malha])
    trocas = np.where(np.sign(valores[:-1]) * np.sign(valores[1:]) < 0)[0]
    return malha, trocas


def quantidade_de_tirs(fluxos: Sequence[float]) -> int:
    """Quantas TIRs distintas existem entre -99% e +100% ao mês.

    Fluxos com várias trocas de sinal PODEM ter mais de uma TIR (regra de
    sinais de Descartes); esta função verifica se isso de fato ocorre.
    """
    fluxos = np.asarray(fluxos, dtype=float)
    if not (np.any(fluxos > 0) and np.any(fluxos < 0)):
        return 0
    return len(_intervalos_com_raiz(fluxos)[1])


def trocas_de_sinal(fluxos: Sequence[float]) -> int:
    """Quantas vezes o fluxo troca de sinal (ignorando zeros)."""
    sinais = [np.sign(x) for x in fluxos if abs(x) > 1e-9]
    return sum(1 for a, b in zip(sinais, sinais[1:], strict=False) if a != b)


def exposicao_maxima(fluxos: Sequence[float]) -> tuple[float, int]:
    """Maior necessidade de caixa acumulada (valor positivo) e o mês em que ocorre."""
    acumulado = np.cumsum(np.asarray(fluxos, dtype=float))
    mes = int(np.argmin(acumulado))
    return float(max(0.0, -acumulado[mes])), mes


def payback(fluxos: Sequence[float]) -> int | None:
    """Primeiro mês a partir do qual o saldo acumulado fica >= 0 até o fim."""
    acumulado = np.cumsum(np.asarray(fluxos, dtype=float))
    if acumulado[-1] < 0:
        return None
    negativos = np.where(acumulado < -1e-6)[0]
    return 0 if len(negativos) == 0 else int(negativos[-1] + 1)


# --------------------------------------------------------------------------- #
# Resumo gerencial
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Resultado:
    vgv: float
    receita_total: float
    custo_terreno: float
    custo_projetos: float
    custo_obra: float
    despesas_comerciais: float  # comissão + marketing
    despesas_administrativas: float
    tributos: float
    resultado_projeto: float
    margem_liquida: float  # resultado / receita
    tir_projeto_aa: float | None
    vpl_projeto: float
    exposicao_projeto: float
    mes_exposicao_projeto: int
    payback_projeto: int | None
    juros_financiamento: float
    resultado_acionista: float
    tir_acionista_aa: float | None
    vpl_acionista: float
    exposicao_acionista: float
    mes_exposicao_acionista: int
    payback_acionista: int | None
    resultado_sobre_exposicao: float  # resultado do acionista / exposição do acionista
    mes_ultima_venda: int
    unidades_liquidadas_no_limite: float
    tir_com_multiplas_raizes: bool

    def como_dict(self) -> dict:
        return asdict(self)


def resumir(p: Premissas, fluxo: pd.DataFrame) -> Resultado:
    """Calcula os indicadores do empreendimento a partir do fluxo mensal."""
    tma_mensal = taxa_anual_para_mensal(p.tma_aa)
    f_proj = fluxo["fluxo_projeto"].to_numpy()
    f_acio = fluxo["fluxo_acionista"].to_numpy()

    tir_proj_m = tir(f_proj)
    tir_acio_m = tir(f_acio)
    exp_proj, mes_proj = exposicao_maxima(f_proj)
    exp_acio, mes_acio = exposicao_maxima(f_acio)
    receita = float(fluxo["receita_recebida"].sum())
    resultado_proj = float(f_proj.sum())
    resultado_acio = float(f_acio.sum())
    # Juros totais = pagos no mês + capitalizados (embutidos na amortização).
    # Equivale a: resultado do projeto - resultado do acionista.
    juros = float(
        -(
            fluxo["financiamento_liberacao"].sum()
            + fluxo["financiamento_juros"].sum()
            + fluxo["financiamento_amortizacao"].sum()
        )
    )
    meses_com_venda = np.where(fluxo["unidades_vendidas"].to_numpy() > 0)[0]

    return Resultado(
        vgv=p.vgv,
        receita_total=receita,
        custo_terreno=float(-fluxo["terreno"].sum()),
        custo_projetos=float(-fluxo["projetos_legalizacao"].sum()),
        custo_obra=float(-fluxo["obra"].sum()),
        despesas_comerciais=float(-(fluxo["comissao"].sum() + fluxo["marketing"].sum())),
        despesas_administrativas=float(-fluxo["administracao"].sum()),
        tributos=float(-fluxo["tributos"].sum()),
        resultado_projeto=resultado_proj,
        margem_liquida=resultado_proj / receita if receita else math.nan,
        tir_projeto_aa=None if tir_proj_m is None else taxa_mensal_para_anual(tir_proj_m),
        vpl_projeto=vpl(f_proj, tma_mensal),
        exposicao_projeto=exp_proj,
        mes_exposicao_projeto=mes_proj,
        payback_projeto=payback(f_proj),
        juros_financiamento=juros,
        resultado_acionista=resultado_acio,
        tir_acionista_aa=None if tir_acio_m is None else taxa_mensal_para_anual(tir_acio_m),
        vpl_acionista=vpl(f_acio, tma_mensal),
        exposicao_acionista=exp_acio,
        mes_exposicao_acionista=mes_acio,
        payback_acionista=payback(f_acio),
        resultado_sobre_exposicao=resultado_acio / exp_acio if exp_acio else math.nan,
        mes_ultima_venda=int(meses_com_venda[-1]) if len(meses_com_venda) else -1,
        unidades_liquidadas_no_limite=float(fluxo.attrs.get("unidades_liquidadas_no_limite", 0.0)),
        tir_com_multiplas_raizes=quantidade_de_tirs(f_proj) > 1 or quantidade_de_tirs(f_acio) > 1,
    )


def dre_gerencial(r: Resultado) -> pd.DataFrame:
    """Demonstrativo de resultado gerencial (regime de caixa, moeda constante)."""
    linhas = [
        ("Receita recebida", r.receita_total),
        ("(-) Tributos sobre receita", -r.tributos),
        ("(-) Terreno", -r.custo_terreno),
        ("(-) Projetos e legalização", -r.custo_projetos),
        ("(-) Obra", -r.custo_obra),
        ("(-) Comissão e marketing", -r.despesas_comerciais),
        ("(-) Administração", -r.despesas_administrativas),
        ("= Resultado do projeto", r.resultado_projeto),
        ("(-) Juros do financiamento", -r.juros_financiamento),
        ("= Resultado do acionista", r.resultado_acionista),
    ]
    df = pd.DataFrame(linhas, columns=["linha", "valor"])
    df["pct_receita"] = df["valor"] / r.receita_total if r.receita_total else math.nan
    return df
