"""
Pacote   : viabilidade
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
Descrição: Motor de viabilidade econômico-financeira para incorporação imobiliária.

Uso rápido:
    from viabilidade import carregar_premissas, gerar_fluxo, resumir
    p = carregar_premissas("dados/premissas_exemplo.yaml")
    fluxo = gerar_fluxo(p)
    resultado = resumir(p, fluxo)
"""

from .fluxo import curva_s, gerar_fluxo
from .indicadores import Resultado, dre_gerencial, exposicao_maxima, payback, resumir, tir, vpl
from .premissas import Premissas, PremissaInvalida, ajustar, carregar_premissas, premissas_de_dict
from .sensibilidade import calcular, grade_preco_custo, tornado

__all__ = [
    "Premissas",
    "PremissaInvalida",
    "Resultado",
    "ajustar",
    "calcular",
    "carregar_premissas",
    "curva_s",
    "dre_gerencial",
    "exposicao_maxima",
    "gerar_fluxo",
    "grade_preco_custo",
    "payback",
    "premissas_de_dict",
    "resumir",
    "tir",
    "tornado",
    "vpl",
]

__version__ = "1.0.0"
