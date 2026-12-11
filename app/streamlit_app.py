"""
Arquivo  : streamlit_app.py
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
Descrição: Interface web do motor de viabilidade. Permite alterar as premissas
           na barra lateral e ver na hora o fluxo de caixa, os indicadores, a
           DRE gerencial e a sensibilidade, com exportação para Excel.

Execução : streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from viabilidade import (  # noqa: E402
    PremissaInvalida,
    carregar_premissas,
    dre_gerencial,
    gerar_fluxo,
    grade_preco_custo,
    premissas_de_dict,
    resumir,
    tornado,
)
from viabilidade.formatacao import brl, brl_milhoes, pct  # noqa: E402
from viabilidade.premissas import premissas_para_dict  # noqa: E402
from viabilidade.relatorio import gerar_excel_bytes  # noqa: E402
from viabilidade import tema  # noqa: E402

ARQUIVO_PADRAO = RAIZ / "dados" / "premissas_exemplo.yaml"

st.set_page_config(page_title="Viabilidade imobiliária", page_icon="🏗️", layout="wide")
st.html(tema.CSS_INDICADORES)


# --------------------------------------------------------------------------- #
# Cálculo (em cache: só recalcula quando as premissas mudam)
# --------------------------------------------------------------------------- #
@st.cache_data(show_spinner=False)
def calcular_tudo(dados: dict):
    p = premissas_de_dict(dados)
    fluxo = gerar_fluxo(p)
    resultado = resumir(p, fluxo)
    tor = tornado(p)
    grade = grade_preco_custo(p)
    excel = gerar_excel_bytes(p, fluxo, resultado, tor, grade)
    return p, fluxo, resultado, tor, grade, excel


@st.cache_data(show_spinner=False)
def premissas_padrao() -> dict:
    return premissas_para_dict(carregar_premissas(ARQUIVO_PADRAO))


# --------------------------------------------------------------------------- #
# Barra lateral: premissas
# --------------------------------------------------------------------------- #
def campo_pct(rotulo: str, valor: float, chave: str, ajuda: str | None = None, maximo: float = 100.0) -> float:
    """Entrada em % (0-100) e devolve fração decimal."""
    return (
        st.number_input(
            rotulo,
            min_value=0.0,
            max_value=maximo,
            value=round(valor * 100, 2),
            step=0.5,
            format="%.1f",
            key=chave,
            help=ajuda,
        )
        / 100
    )


def barra_lateral(base: dict) -> dict:
    d = {bloco: (dict(conteudo) if isinstance(conteudo, dict) else conteudo) for bloco, conteudo in base.items()}
    st.sidebar.header("Premissas")
    st.sidebar.caption("Valores em R$ de moeda constante da data-base. Caso exemplo fictício.")

    with st.sidebar.expander("Produto", expanded=True):
        d["produto"]["unidades"] = st.number_input("Unidades", 1, 5_000, d["produto"]["unidades"], key="unidades")
        d["produto"]["area_privativa_media_m2"] = st.number_input(
            "Área privativa média (m²)",
            10.0,
            1_000.0,
            float(d["produto"]["area_privativa_media_m2"]),
            format="%.1f",
            key="area",
        )
        d["produto"]["preco_m2"] = st.number_input(
            "Preço por m² (R$)",
            500.0,
            100_000.0,
            float(d["produto"]["preco_m2"]),
            step=100.0,
            format="%.0f",
            key="preco_m2",
        )

    with st.sidebar.expander("Cronograma (meses a partir da data-base)"):
        c = d["cronograma"]
        c["mes_lancamento"] = st.number_input("Mês do lançamento", 0, 120, c["mes_lancamento"], key="lanc")
        c["mes_inicio_obra"] = st.number_input("Mês de início da obra", 0, 120, c["mes_inicio_obra"], key="ini_obra")
        c["duracao_obra_meses"] = st.number_input("Duração da obra (meses)", 1, 96, c["duracao_obra_meses"], key="dur")
        c["defasagem_repasse_meses"] = st.number_input(
            "Meses entre habite-se e repasse", 0, 24, c["defasagem_repasse_meses"], key="def_rep"
        )
        c["horizonte_meses"] = st.number_input("Horizonte do fluxo (meses)", 12, 240, c["horizonte_meses"], key="hor")

    with st.sidebar.expander("Vendas"):
        v = d["vendas"]
        v["pct_vendido_lancamento"] = campo_pct("Vendido no lançamento (%)", v["pct_vendido_lancamento"], "v_lanc")
        v["vso_mensal_obra"] = campo_pct(
            "VSO mensal na obra (%)", v["vso_mensal_obra"], "vso_obra", "Vendas do mês / estoque disponível"
        )
        v["vso_mensal_pos_entrega"] = campo_pct("VSO mensal pós-entrega (%)", v["vso_mensal_pos_entrega"], "vso_pos")

    with st.sidebar.expander("Fluxo de pagamento do cliente"):
        r = d["recebimento"]
        r["pct_ato"] = campo_pct("Ato / sinal (%)", r["pct_ato"], "ato")
        r["pct_mensais_obra"] = campo_pct("Mensais até a entrega (%)", r["pct_mensais_obra"], "mensais")
        r["pct_repasse"] = round(1 - r["pct_ato"] - r["pct_mensais_obra"], 6)
        st.caption(f"Repasse bancário (calculado): **{pct(r['pct_repasse'])}**")
        r["pct_ato_pronto"] = campo_pct("Sinal de unidade pronta (%)", r["pct_ato_pronto"], "ato_pronto")

    with st.sidebar.expander("Custos e despesas"):
        k = d["custos"]
        k["terreno"] = st.number_input(
            "Terreno (R$)", 0.0, 1e10, float(k["terreno"]), step=100_000.0, format="%.0f", key="terreno"
        )
        k["parcelas_terreno"] = st.number_input("Parcelas do terreno", 1, 60, k["parcelas_terreno"], key="parc_ter")
        k["projetos_legalizacao"] = st.number_input(
            "Projetos e legalização (R$)",
            0.0,
            1e10,
            float(k["projetos_legalizacao"]),
            step=50_000.0,
            format="%.0f",
            key="projetos",
        )
        k["custo_obra"] = st.number_input(
            "Custo de obra (R$)", 0.0, 1e11, float(k["custo_obra"]), step=500_000.0, format="%.0f", key="obra"
        )
        k["pct_comissao_vgv"] = campo_pct("Comissão (% do vendido)", k["pct_comissao_vgv"], "comissao")
        k["pct_marketing_vgv"] = campo_pct("Marketing (% do VGV)", k["pct_marketing_vgv"], "marketing")
        k["pct_administracao_receita"] = campo_pct(
            "Administração (% da receita)", k["pct_administracao_receita"], "adm"
        )
        k["aliquota_tributos_receita"] = campo_pct(
            "Tributos sobre receita (%)",
            k["aliquota_tributos_receita"],
            "tributos",
            "4% = RET na redação vigente até 2026. A partir de 2027 a LC 214/2025 muda a regra; "
            "ajuste para a carga efetiva do seu caso.",
        )

    with st.sidebar.expander("Financiamento à produção"):
        f = d["financiamento"]
        f["ativo"] = st.toggle("Usar financiamento", f["ativo"], key="fin_ativo")
        f["pct_custo_obra"] = campo_pct("Obra financiada (%)", f["pct_custo_obra"], "fin_pct")
        f["defasagem_liberacao_meses"] = st.number_input(
            "1ª liberação: meses após início da obra", 0, 95, f["defasagem_liberacao_meses"], key="fin_def"
        )
        f["taxa_juros_aa"] = campo_pct("Juros reais (% a.a.)", f["taxa_juros_aa"], "fin_tx")
        f["capitalizar_juros"] = st.toggle("Capitalizar juros", f["capitalizar_juros"], key="fin_cap")

    with st.sidebar:
        d["tma_aa"] = campo_pct("TMA real (% a.a.)", d["tma_aa"], "tma", "Taxa mínima de atratividade, real")
    return d


# --------------------------------------------------------------------------- #
# Gráficos
# --------------------------------------------------------------------------- #
def grafico_fluxo(fluxo: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(
        x=fluxo.index,
        y=fluxo["fluxo_projeto"] / 1e6,
        name="Fluxo do mês (projeto)",
        marker_color=tema.FLUXO_MES,
    )
    fig.add_scatter(
        x=fluxo.index,
        y=fluxo["saldo_acumulado_projeto"] / 1e6,
        name="Acumulado projeto",
        line=dict(color=tema.ACUMULADO_PROJETO, width=2),
    )
    fig.add_scatter(
        x=fluxo.index,
        y=fluxo["saldo_acumulado_acionista"] / 1e6,
        name="Acumulado acionista",
        line=dict(color=tema.ACUMULADO_ACIONISTA, width=2, dash="dash"),
    )
    fig.update_layout(
        xaxis_title="Mês", yaxis_title="R$ milhões", hovermode="x unified", legend=dict(orientation="h", y=-0.2)
    )
    return fig


def grafico_vendas(fluxo: pd.DataFrame) -> go.Figure:
    """Vendas do mês e estoque no mesmo eixo, os dois em unidades."""
    fig = go.Figure()
    fig.add_bar(
        x=fluxo.index,
        y=fluxo["unidades_vendidas"],
        name="Unidades vendidas no mês",
        marker_color=tema.VENDAS_MES,
    )
    fig.add_scatter(
        x=fluxo.index,
        y=fluxo["estoque_final"],
        name="Estoque no fim do mês",
        line=dict(color=tema.ESTOQUE, width=2),
    )
    fig.update_layout(xaxis_title="Mês", yaxis_title="Unidades", legend=dict(orientation="h", y=-0.2))
    return fig


def grafico_tornado(tor: pd.DataFrame) -> go.Figure:
    tor = tor.iloc[::-1]
    base = tor["vpl_base"].iloc[0] / 1e6
    fig = go.Figure()
    fig.add_bar(
        y=tor["variavel"],
        x=tor["vpl_pior"] / 1e6 - base,
        base=base,
        orientation="h",
        name="Pior caso",
        marker_color=tema.PIOR_CASO,
        text=tor["choque_pior"],
        textposition="inside",
        textangle=0,
        insidetextfont=dict(color=tema.TEXTO),
    )
    fig.add_bar(
        y=tor["variavel"],
        x=tor["vpl_melhor"] / 1e6 - base,
        base=base,
        orientation="h",
        name="Melhor caso",
        marker_color=tema.MELHOR_CASO,
        text=tor["choque_melhor"],
        textposition="inside",
        textangle=0,
        insidetextfont=dict(color=tema.BRANCO),
    )
    fig.add_vline(x=base, line_dash="dot")
    fig.update_layout(
        barmode="overlay", xaxis_title="VPL do projeto (R$ milhões)", legend=dict(orientation="h", y=-0.2)
    )
    return fig


# --------------------------------------------------------------------------- #
# Página
# --------------------------------------------------------------------------- #
def main() -> None:
    st.title("Viabilidade de incorporação imobiliária")
    st.caption(
        "Fluxo de caixa mensal, TIR, VPL, exposição máxima e sensibilidade. "
        "Dados fictícios, em moeda constante. Autor: Fernando da Costa Schneider."
    )

    try:
        dados = barra_lateral(premissas_padrao())
        p, fluxo, r, tor, grade, excel = calcular_tudo(dados)
    except PremissaInvalida as erro:
        st.error("Premissas inconsistentes. Corrija na barra lateral:\n\n- " + "\n- ".join(erro.erros))
        st.stop()
    except FileNotFoundError as erro:
        st.error(f"Arquivo de premissas padrão não encontrado: {erro}")
        st.stop()

    st.subheader(p.produto.nome)
    with st.container(key="indicadores"):
        l1 = st.columns(4)
        l1[0].metric("VGV", brl_milhoes(r.vgv))
        l1[1].metric("Resultado do projeto", brl_milhoes(r.resultado_projeto))
        l1[2].metric("Margem líquida", pct(r.margem_liquida))
        l1[3].metric("TIR do projeto (real a.a.)", pct(r.tir_projeto_aa))
        l2 = st.columns(4)
        l2[0].metric(f"VPL na TMA de {pct(p.tma_aa, 0)}", brl_milhoes(r.vpl_projeto))
        l2[1].metric(f"Exposição máxima do projeto (mês {r.mes_exposicao_projeto})", brl_milhoes(r.exposicao_projeto))
        l2[2].metric(
            f"Exposição com financiamento (mês {r.mes_exposicao_acionista})", brl_milhoes(r.exposicao_acionista)
        )
        l2[3].metric("TIR do acionista (real a.a.)", pct(r.tir_acionista_aa))

    if r.vpl_projeto < 0:
        st.error("VPL negativo: nas premissas atuais o projeto não remunera a TMA.")
    if r.unidades_liquidadas_no_limite > 0:
        st.warning(
            f"{r.unidades_liquidadas_no_limite:.1f} unidades foram vendidas à força no mês-limite. "
            "A velocidade de vendas não esgota o estoque no horizonte: revise VSO ou horizonte."
        )
    if r.tir_com_multiplas_raizes:
        st.warning("O fluxo tem mais de uma TIR possível. Use o VPL como critério principal.")

    abas = st.tabs(["Fluxo de caixa", "Vendas", "DRE gerencial", "Sensibilidade", "Tabela mensal"])
    with abas[0]:
        st.plotly_chart(grafico_fluxo(fluxo))
        st.caption(
            "A exposição máxima é o ponto mais baixo do saldo acumulado: o capital que o projeto "
            "consome antes de se pagar. O financiamento à produção reduz essa necessidade."
        )
    with abas[1]:
        st.plotly_chart(grafico_vendas(fluxo))
    with abas[2]:
        dre = dre_gerencial(r)
        st.dataframe(
            pd.DataFrame(
                {"Linha": dre["linha"], "R$": dre["valor"].map(brl), "% receita": dre["pct_receita"].map(pct)}
            ),
            hide_index=True,
        )
    with abas[3]:
        st.markdown("**Tornado: VPL do projeto variando uma premissa por vez**")
        st.plotly_chart(grafico_tornado(tor))
        st.markdown("**Margem líquida por variação de preço (linhas) e custo de obra (colunas)**")
        st.dataframe(grade.map(pct))
    with abas[4]:
        st.dataframe(fluxo.round(0))

    st.download_button(
        "Baixar estudo em Excel",
        data=excel,
        file_name="estudo_viabilidade.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


main()
