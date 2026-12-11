"""
Módulo   : relatorio.py
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
Descrição: Exporta o estudo de viabilidade para Excel (resumo, DRE, fluxo
           mensal, sensibilidade e premissas). Nunca sobrescreve um arquivo
           existente: o nome leva data e hora da geração.
"""

from __future__ import annotations

import io
import re
import unicodedata
from datetime import datetime
from pathlib import Path

import pandas as pd

from .formatacao import brl, pct
from .indicadores import Resultado, dre_gerencial
from .premissas import Premissas, premissas_para_dict

FORMATO_BRL = "#,##0;[Red]-#,##0"
FORMATO_PCT = "0.0%"


def tabela_resumo(r: Resultado) -> pd.DataFrame:
    """Indicadores-chave em formato de tabela legível."""
    mes = lambda m: "não ocorre" if m is None else f"mês {m}"  # noqa: E731
    linhas = [
        ("VGV", brl(r.vgv)),
        ("Resultado do projeto", brl(r.resultado_projeto)),
        ("Margem líquida (sobre receita)", pct(r.margem_liquida)),
        ("TIR do projeto (a.a., real)", pct(r.tir_projeto_aa)),
        ("VPL do projeto na TMA", brl(r.vpl_projeto)),
        ("Exposição máxima do projeto", f"{brl(r.exposicao_projeto)} (mês {r.mes_exposicao_projeto})"),
        ("Payback do projeto", mes(r.payback_projeto)),
        ("Juros do financiamento", brl(r.juros_financiamento)),
        ("Resultado do acionista", brl(r.resultado_acionista)),
        ("TIR do acionista (a.a., real)", pct(r.tir_acionista_aa)),
        ("VPL do acionista na TMA", brl(r.vpl_acionista)),
        ("Exposição máxima do acionista", f"{brl(r.exposicao_acionista)} (mês {r.mes_exposicao_acionista})"),
        ("Resultado / exposição (acionista)", pct(r.resultado_sobre_exposicao)),
        ("Último mês com venda", f"mês {r.mes_ultima_venda}"),
        ("Unidades liquidadas no mês-limite", f"{r.unidades_liquidadas_no_limite:.1f}".replace(".", ",")),
    ]
    return pd.DataFrame(linhas, columns=["indicador", "valor"])


def _premissas_planas(p: Premissas) -> pd.DataFrame:
    linhas = []
    for bloco, conteudo in premissas_para_dict(p).items():
        if isinstance(conteudo, dict):
            linhas += [(bloco, campo, valor) for campo, valor in conteudo.items()]
        else:
            linhas.append(("geral", bloco, conteudo))
    return pd.DataFrame(linhas, columns=["bloco", "campo", "valor"])


def gerar_excel_bytes(
    p: Premissas,
    fluxo: pd.DataFrame,
    resultado: Resultado,
    tornado: pd.DataFrame | None = None,
    grade: pd.DataFrame | None = None,
) -> bytes:
    """Monta a planilha em memória e devolve os bytes (usado pelo app e pela CLI)."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        tabela_resumo(resultado).to_excel(writer, sheet_name="Resumo", index=False)
        dre = dre_gerencial(resultado)
        dre.to_excel(writer, sheet_name="DRE gerencial", index=False)
        fluxo.reset_index().to_excel(writer, sheet_name="Fluxo mensal", index=False)
        if tornado is not None:
            tornado.to_excel(writer, sheet_name="Tornado", index=False)
        if grade is not None:
            grade.to_excel(writer, sheet_name="Grade preço x custo")
        _premissas_planas(p).to_excel(writer, sheet_name="Premissas", index=False)

        _formatar(writer.book)
    return buffer.getvalue()


def _formatar(livro) -> None:
    """Formato numérico e largura de colunas (o Excel exibe no padrão regional do usuário)."""
    colunas_pct = {"pct_receita", "tir_base_aa", "tir_pior_aa", "tir_melhor_aa", "margem_pior", "margem_melhor"}
    for aba in livro.worksheets:
        cabecalho = {cel.column: str(cel.value) for cel in aba[1]}
        for coluna, nome in cabecalho.items():
            letra = aba.cell(row=1, column=coluna).column_letter
            aba.column_dimensions[letra].width = max(14, min(40, len(nome) + 4))
            if aba.title in ("Resumo", "Premissas"):
                continue
            formato = FORMATO_PCT if nome in colunas_pct or aba.title == "Grade preço x custo" else FORMATO_BRL
            if nome in {"mes", "data", "linha", "variavel", "choque_pior", "choque_melhor", "preço"}:
                continue
            if nome == "unidades_vendidas" or nome == "estoque_final":
                formato = "0.0"
            for linha in range(2, aba.max_row + 1):
                aba.cell(row=linha, column=coluna).number_format = formato
        aba.freeze_panes = "B2"


def salvar_excel(conteudo: bytes, pasta_saida: str | Path, nome_base: str) -> Path:
    """Grava o arquivo com carimbo de data e hora; não sobrescreve nada existente."""
    pasta = Path(pasta_saida)
    pasta.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d_%H%M%S")
    sem_acento = unicodedata.normalize("NFKD", nome_base).encode("ascii", "ignore").decode()
    seguro = re.sub(r"[^A-Za-z0-9-]+", "_", sem_acento).strip("_") or "estudo"
    caminho = pasta / f"viabilidade_{seguro}_{carimbo}.xlsx"
    contador = 1
    while caminho.exists():
        caminho = pasta / f"viabilidade_{seguro}_{carimbo}_{contador}.xlsx"
        contador += 1
    caminho.write_bytes(conteudo)
    return caminho
