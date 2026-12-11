"""
Script   : gerar_graficos.py
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
Descrição: Gera os gráficos estáticos do README (docs/img) a partir do caso
           exemplo. Rode de novo sempre que mudar as premissas do exemplo.

Uso:
    python scripts/gerar_graficos.py
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from viabilidade import carregar_premissas, gerar_fluxo, resumir, tornado  # noqa: E402
from viabilidade.formatacao import brl_milhoes, numero  # noqa: E402

AZUL, VERMELHO, CINZA = "#1F4E79", "#C0504D", "#9DB4C0"
MILHOES = FuncFormatter(lambda v, _: numero(v, 0))


def grafico_saldo(fluxo, r, p, destino: Path) -> None:
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=150)
    meses = fluxo.index
    ax.bar(meses, fluxo["fluxo_projeto"] / 1e6, color=CINZA, label="Fluxo do mês (projeto)")
    ax.plot(meses, fluxo["saldo_acumulado_projeto"] / 1e6, color=AZUL, lw=2.2, label="Acumulado do projeto")
    ax.plot(
        meses,
        fluxo["saldo_acumulado_acionista"] / 1e6,
        color=VERMELHO,
        lw=2,
        ls="--",
        label="Acumulado do acionista (com financiamento)",
    )
    ax.axhline(0, color="black", lw=0.8)

    m = r.mes_exposicao_projeto
    ax.annotate(
        f"Exposição máxima\n{brl_milhoes(r.exposicao_projeto)} no mês {m}",
        xy=(m, -r.exposicao_projeto / 1e6),
        xytext=(m - 26, -r.exposicao_projeto / 1e6 + 4),
        arrowprops=dict(arrowstyle="->", color=AZUL),
        color=AZUL,
        fontsize=9,
    )
    ax.annotate(
        f"Repasse bancário (mês {p.mes_repasse})",
        xy=(p.mes_repasse, 12),
        xytext=(p.mes_repasse + 4, 30),
        arrowprops=dict(arrowstyle="->", color="black"),
        fontsize=9,
    )
    ax.set_xlabel("Mês")
    ax.set_ylabel("R$ milhões")
    ax.yaxis.set_major_formatter(MILHOES)
    ax.set_title(f"{p.produto.nome}: fluxo de caixa e saldo acumulado", loc="left", fontsize=11)
    ax.legend(loc="upper left", fontsize=8, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(destino)
    plt.close(fig)


def grafico_tornado(tor, destino: Path) -> None:
    tor = tor.iloc[::-1]
    base = tor["vpl_base"].iloc[0] / 1e6
    fig, ax = plt.subplots(figsize=(10, 4), dpi=150)
    y = range(len(tor))
    ax.barh(y, tor["vpl_pior"] / 1e6 - base, left=base, color=VERMELHO, label="Pior caso")
    ax.barh(y, tor["vpl_melhor"] / 1e6 - base, left=base, color="#4F81BD", label="Melhor caso")
    for i, (_, linha) in enumerate(tor.iterrows()):
        ax.text(linha["vpl_pior"] / 1e6 - 0.1, i, linha["choque_pior"], ha="right", va="center", fontsize=8)
        ax.text(linha["vpl_melhor"] / 1e6 + 0.1, i, linha["choque_melhor"], ha="left", va="center", fontsize=8)
    minimo, maximo = tor["vpl_pior"].min() / 1e6, tor["vpl_melhor"].max() / 1e6
    folga = (maximo - minimo) * 0.12
    ax.set_xlim(minimo - folga, maximo + folga)
    ax.axvline(base, color="black", lw=1, ls=":")
    ax.set_yticks(list(y), tor["variavel"])
    ax.set_xlabel(f"VPL do projeto (R$ milhões) | caso base = {numero(base, 1)}")
    ax.xaxis.set_major_formatter(MILHOES)
    ax.set_title("Sensibilidade do VPL: uma premissa por vez", loc="left", fontsize=11)
    ax.legend(loc="lower right", fontsize=8, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(destino)
    plt.close(fig)


def main() -> int:
    pasta = RAIZ / "docs" / "img"
    pasta.mkdir(parents=True, exist_ok=True)
    p = carregar_premissas(RAIZ / "dados" / "premissas_exemplo.yaml")
    fluxo = gerar_fluxo(p)
    r = resumir(p, fluxo)
    grafico_saldo(fluxo, r, p, pasta / "fluxo_acumulado.png")
    grafico_tornado(tornado(p), pasta / "tornado.png")
    print(f"Gráficos gravados em {pasta}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
