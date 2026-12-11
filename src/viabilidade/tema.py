"""
Módulo   : tema.py
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
Descrição: Paleta dos gráficos e ajuste de CSS dos indicadores do app.

Paleta tirada do logotipo e da interface de gplincorporadora.com.br
(verdes #3B5244, #7D8E78 e #AFBCAA; fonte Lato). As cores, a fonte e o fundo
da interface ficam em .streamlit/config.toml. Os verdes da marca são pouco
saturados; por isso a série que precisa se destacar do verde escuro usa um
ocre de apoio (#B08D3E), que não é da marca. As séries também se distinguem
pelo traço (contínuo ou tracejado), pela legenda e pela tabela mensal.
"""

VERDE_ESCURO = "#3B5244"
VERDE_MEDIO = "#7D8E78"
VERDE_CLARO = "#AFBCAA"
OCRE = "#B08D3E"
TEXTO = "#212529"
BRANCO = "#FFFFFF"

# Papel de cada cor nos gráficos
FLUXO_MES = VERDE_CLARO
ACUMULADO_PROJETO = VERDE_ESCURO
ACUMULADO_ACIONISTA = OCRE
VENDAS_MES = VERDE_CLARO
ESTOQUE = VERDE_ESCURO
PIOR_CASO = OCRE
MELHOR_CASO = VERDE_ESCURO

# Indicadores do topo: o valor diminui em telas médias e o rótulo quebra linha,
# em vez de serem cortados com reticências. Vale só dentro do contêiner
# st.container(key="indicadores").
CSS_INDICADORES = """
<style>
.st-key-indicadores [data-testid="stMetricValue"] {
    font-size: clamp(1.15rem, 2.3vw, 2.25rem);
}
.st-key-indicadores [data-testid="stMetricValue"] *,
.st-key-indicadores [data-testid="stMetricLabel"],
.st-key-indicadores [data-testid="stMetricLabel"] * {
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: clip !important;
    height: auto !important;
}
.st-key-indicadores [data-testid="stMetricLabel"] p {
    line-height: 1.3;
}
</style>
"""
