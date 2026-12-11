"""
Script   : rodar_viabilidade.py
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
Descrição: Roda o estudo de viabilidade pela linha de comando: lê as premissas
           em YAML, imprime os indicadores e grava o Excel na pasta de saída
           (nome com data e hora; nunca sobrescreve arquivos).

Uso:
    python scripts/rodar_viabilidade.py
    python scripts/rodar_viabilidade.py --premissas dados/premissas_exemplo.yaml --saida saida
    python scripts/rodar_viabilidade.py --sem-excel
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from viabilidade import (  # noqa: E402
    PremissaInvalida,
    carregar_premissas,
    dre_gerencial,
    gerar_fluxo,
    grade_preco_custo,
    resumir,
    tornado,
)
from viabilidade.formatacao import brl, pct  # noqa: E402
from viabilidade.relatorio import gerar_excel_bytes, salvar_excel, tabela_resumo  # noqa: E402


def argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Estudo de viabilidade de incorporação imobiliária")
    parser.add_argument(
        "--premissas",
        default=str(RAIZ / "dados" / "premissas_exemplo.yaml"),
        help="arquivo YAML de premissas (padrão: dados/premissas_exemplo.yaml)",
    )
    parser.add_argument("--saida", default=str(RAIZ / "saida"), help="pasta onde o Excel será gravado")
    parser.add_argument("--sem-excel", action="store_true", help="só imprime os indicadores")
    return parser.parse_args()


def main() -> int:
    args = argumentos()
    try:
        p = carregar_premissas(args.premissas)
    except FileNotFoundError as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 2
    except PremissaInvalida as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 3

    fluxo = gerar_fluxo(p)
    resultado = resumir(p, fluxo)

    print(f"\n{p.produto.nome} | data-base {p.data_base} | TMA {pct(p.tma_aa)} a.a. real\n")
    print(tabela_resumo(resultado).to_string(index=False))
    print("\nDRE gerencial (regime de caixa)")
    dre = dre_gerencial(resultado)
    for _, linha in dre.iterrows():
        print(f"  {linha['linha']:<32}{brl(linha['valor']):>18}{pct(linha['pct_receita']):>9}")

    if resultado.unidades_liquidadas_no_limite > 0:
        print("\nATENÇÃO: estoque vendido à força no mês-limite; revise VSO ou horizonte.")
    if resultado.tir_com_multiplas_raizes:
        print("\nATENÇÃO: o fluxo admite mais de uma TIR; use o VPL como critério.")

    if not args.sem_excel:
        tor = tornado(p)
        grade = grade_preco_custo(p)
        try:
            conteudo = gerar_excel_bytes(p, fluxo, resultado, tor, grade)
            caminho = salvar_excel(conteudo, args.saida, p.produto.nome)
        except OSError as erro:
            print(f"ERRO ao gravar o Excel: {erro}", file=sys.stderr)
            return 4
        print(f"\nExcel gravado em: {caminho}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
