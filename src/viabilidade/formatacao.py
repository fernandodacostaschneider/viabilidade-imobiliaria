"""
Módulo   : formatacao.py
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
Descrição: Formatação de números no padrão brasileiro (R$ 1.234.567,89 · 12,5%).
"""

from __future__ import annotations

import math


def _trocar_separadores(texto: str) -> str:
    return texto.replace(",", "§").replace(".", ",").replace("§", ".")


def brl(valor: float | None, casas: int = 0) -> str:
    """R$ no formato brasileiro. Ex.: brl(1234567.8, 2) -> 'R$ 1.234.567,80'."""
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return "—"
    sinal = "-" if valor < 0 else ""
    return f"{sinal}R$ {_trocar_separadores(f'{abs(valor):,.{casas}f}')}"


def brl_milhoes(valor: float | None, casas: int = 1) -> str:
    """R$ em milhões. Ex.: brl_milhoes(71_400_000) -> 'R$ 71,4 mi'."""
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return "—"
    sinal = "-" if valor < 0 else ""
    return f"{sinal}R$ {_trocar_separadores(f'{abs(valor) / 1e6:,.{casas}f}')} mi"


def pct(valor: float | None, casas: int = 1) -> str:
    """Percentual no formato brasileiro. Ex.: pct(0.125) -> '12,5%'."""
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return "—"
    return f"{_trocar_separadores(f'{valor * 100:,.{casas}f}')}%"


def numero(valor: float | None, casas: int = 0) -> str:
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return "—"
    return _trocar_separadores(f"{valor:,.{casas}f}")
