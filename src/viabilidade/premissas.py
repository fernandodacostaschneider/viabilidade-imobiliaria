"""
Módulo   : premissas.py
Projeto  : viabilidade-imobiliaria
Autor    : Fernando da Costa Schneider
Descrição: Estrutura, carga e validação das premissas de um estudo de
           viabilidade de incorporação imobiliária.

Convenções:
- Valores monetários em R$ de moeda constante da data-base (sem inflação).
- Taxas e percentuais em fração decimal (0,10 = 10%).
- Meses contados a partir de 0 (mês 0 = data-base do estudo).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields, is_dataclass, replace
from pathlib import Path
from typing import Any

import yaml

TOLERANCIA = 1e-6


class PremissaInvalida(ValueError):
    """Erro levantado quando as premissas são inconsistentes ou incompletas."""

    def __init__(self, erros: list[str]):
        self.erros = erros
        super().__init__("Premissas inválidas:\n- " + "\n- ".join(erros))


# --------------------------------------------------------------------------- #
# Blocos de premissas
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Produto:
    nome: str
    unidades: int
    area_privativa_media_m2: float
    preco_m2: float  # R$ por m² de área privativa


@dataclass(frozen=True)
class Cronograma:
    mes_lancamento: int
    mes_inicio_obra: int
    duracao_obra_meses: int
    defasagem_repasse_meses: int  # meses entre a entrega (habite-se) e o repasse bancário
    horizonte_meses: int  # último mês do fluxo de caixa


@dataclass(frozen=True)
class Vendas:
    pct_vendido_lancamento: float  # fração do estoque vendida no mês do lançamento
    vso_mensal_obra: float  # vendas sobre oferta (estoque) por mês até a entrega
    vso_mensal_pos_entrega: float  # vendas sobre oferta por mês após a entrega


@dataclass(frozen=True)
class Recebimento:
    pct_ato: float  # sinal pago no mês da venda
    pct_mensais_obra: float  # parcelas mensais até a entrega (inclui chaves)
    pct_repasse: float  # saldo quitado com financiamento bancário no repasse
    pct_ato_pronto: float  # sinal das unidades vendidas após a entrega


@dataclass(frozen=True)
class Custos:
    terreno: float
    parcelas_terreno: int
    projetos_legalizacao: float  # projetos, aprovações e registro da incorporação
    custo_obra: float  # orçamento total da obra
    pct_comissao_vgv: float  # sobre o valor vendido, pago no mês da venda
    pct_marketing_vgv: float  # sobre o VGV, do pré-lançamento até a entrega
    pct_administracao_receita: float  # sobre a receita recebida
    aliquota_tributos_receita: float  # sobre a receita recebida (ex.: RET)


@dataclass(frozen=True)
class Financiamento:
    ativo: bool
    pct_custo_obra: float  # fração da obra financiada pelo banco
    defasagem_liberacao_meses: int  # meses após o início da obra até a 1ª liberação
    taxa_juros_aa: float  # taxa anual efetiva (real, coerente com a moeda constante)
    capitalizar_juros: bool  # True = juros somam ao saldo; False = juros pagos no mês


@dataclass(frozen=True)
class Premissas:
    data_base: str  # "AAAA-MM"
    tma_aa: float  # taxa mínima de atratividade anual (real)
    produto: Produto
    cronograma: Cronograma
    vendas: Vendas
    recebimento: Recebimento
    custos: Custos
    financiamento: Financiamento

    # ------------------------------------------------------------------ #
    # Grandezas derivadas
    # ------------------------------------------------------------------ #
    @property
    def preco_unidade(self) -> float:
        return self.produto.area_privativa_media_m2 * self.produto.preco_m2

    @property
    def vgv(self) -> float:
        """Valor Geral de Vendas: unidades x preço médio."""
        return self.produto.unidades * self.preco_unidade

    @property
    def mes_entrega(self) -> int:
        """Mês do habite-se: primeiro mês após o término da obra."""
        return self.cronograma.mes_inicio_obra + self.cronograma.duracao_obra_meses

    @property
    def mes_repasse(self) -> int:
        return self.mes_entrega + self.cronograma.defasagem_repasse_meses

    @property
    def mes_limite_vendas(self) -> int:
        """Último mês em que se admite venda, para que todo recebimento caia no horizonte."""
        return self.cronograma.horizonte_meses - self.cronograma.defasagem_repasse_meses

    # ------------------------------------------------------------------ #
    # Validação
    # ------------------------------------------------------------------ #
    def validar(self) -> "Premissas":
        erros: list[str] = []
        p, c, v, r, k, f = (
            self.produto,
            self.cronograma,
            self.vendas,
            self.recebimento,
            self.custos,
            self.financiamento,
        )

        def fracao(nome: str, valor: float, minimo: float = 0.0, maximo: float = 1.0) -> None:
            if not (minimo <= valor <= maximo):
                erros.append(f"{nome} = {valor} fora do intervalo [{minimo}; {maximo}]")

        if not _data_base_valida(self.data_base):
            erros.append(f"data_base = '{self.data_base}' deve estar no formato AAAA-MM")
        if self.tma_aa <= -1:
            erros.append("tma_aa deve ser maior que -100%")

        if p.unidades <= 0:
            erros.append("produto.unidades deve ser maior que zero")
        if p.area_privativa_media_m2 <= 0:
            erros.append("produto.area_privativa_media_m2 deve ser maior que zero")
        if p.preco_m2 <= 0:
            erros.append("produto.preco_m2 deve ser maior que zero")

        if c.mes_lancamento < 0 or c.mes_inicio_obra < 0:
            erros.append("meses de lançamento e de início de obra não podem ser negativos")
        if c.duracao_obra_meses < 1:
            erros.append("cronograma.duracao_obra_meses deve ser pelo menos 1")
        if c.defasagem_repasse_meses < 0:
            erros.append("cronograma.defasagem_repasse_meses não pode ser negativa")
        if c.mes_lancamento >= self.mes_entrega:
            erros.append("o lançamento precisa ocorrer antes da entrega")
        if self.mes_limite_vendas <= self.mes_entrega:
            erros.append(
                f"horizonte_meses = {c.horizonte_meses} curto demais: precisa passar de "
                f"{self.mes_entrega + c.defasagem_repasse_meses} (entrega + defasagem de repasse)"
            )

        fracao("vendas.pct_vendido_lancamento", v.pct_vendido_lancamento)
        fracao("vendas.vso_mensal_obra", v.vso_mensal_obra)
        fracao("vendas.vso_mensal_pos_entrega", v.vso_mensal_pos_entrega)
        if v.vso_mensal_obra == 0 and v.vso_mensal_pos_entrega == 0 and v.pct_vendido_lancamento == 0:
            erros.append("as premissas de vendas zeram todas as vendas")

        for nome in ("pct_ato", "pct_mensais_obra", "pct_repasse", "pct_ato_pronto"):
            fracao(f"recebimento.{nome}", getattr(r, nome))
        soma = r.pct_ato + r.pct_mensais_obra + r.pct_repasse
        if abs(soma - 1.0) > TOLERANCIA:
            erros.append(f"recebimento: ato + mensais + repasse = {soma:.4f}; deve somar 1,0000")

        for nome in ("terreno", "projetos_legalizacao", "custo_obra"):
            if getattr(k, nome) < 0:
                erros.append(f"custos.{nome} não pode ser negativo")
        if k.parcelas_terreno < 1:
            erros.append("custos.parcelas_terreno deve ser pelo menos 1")
        for nome in (
            "pct_comissao_vgv",
            "pct_marketing_vgv",
            "pct_administracao_receita",
            "aliquota_tributos_receita",
        ):
            fracao(f"custos.{nome}", getattr(k, nome))

        if f.ativo:
            fracao("financiamento.pct_custo_obra", f.pct_custo_obra)
            if not (0 <= f.defasagem_liberacao_meses < c.duracao_obra_meses):
                erros.append("financiamento.defasagem_liberacao_meses deve ficar entre 0 e a duração da obra - 1")
            if f.taxa_juros_aa <= -1:
                erros.append("financiamento.taxa_juros_aa deve ser maior que -100%")

        if erros:
            raise PremissaInvalida(erros)
        return self


# --------------------------------------------------------------------------- #
# Carga, exportação e ajustes
# --------------------------------------------------------------------------- #
_BLOCOS = {
    "produto": Produto,
    "cronograma": Cronograma,
    "vendas": Vendas,
    "recebimento": Recebimento,
    "custos": Custos,
    "financiamento": Financiamento,
}


def premissas_de_dict(dados: dict[str, Any]) -> Premissas:
    """Monta e valida as premissas a partir de um dicionário (ex.: YAML lido)."""
    if not isinstance(dados, dict):
        raise PremissaInvalida(["o arquivo de premissas precisa ser um mapeamento chave: valor"])

    erros: list[str] = []
    blocos: dict[str, Any] = {}
    for nome, classe in _BLOCOS.items():
        bruto = dados.get(nome)
        if not isinstance(bruto, dict):
            erros.append(f"bloco ausente ou inválido: {nome}")
            continue
        esperados = {c.name for c in fields(classe)}
        faltando = sorted(esperados - bruto.keys())
        sobrando = sorted(bruto.keys() - esperados)
        erros += [f"campo ausente: {nome}.{campo}" for campo in faltando]
        erros += [f"campo desconhecido: {nome}.{campo}" for campo in sobrando]
        if not faltando and not sobrando:
            blocos[nome] = classe(**bruto)

    for campo in ("data_base", "tma_aa"):
        if campo not in dados:
            erros.append(f"campo ausente: {campo}")
    if erros:
        raise PremissaInvalida(erros)

    premissas = Premissas(data_base=str(dados["data_base"]), tma_aa=float(dados["tma_aa"]), **blocos)
    return premissas.validar()


def carregar_premissas(caminho: str | Path) -> Premissas:
    """Lê um arquivo YAML de premissas e devolve o objeto validado."""
    caminho = Path(caminho)
    if not caminho.is_file():
        raise FileNotFoundError(f"arquivo de premissas não encontrado: {caminho}")
    try:
        with caminho.open(encoding="utf-8") as arquivo:
            dados = yaml.safe_load(arquivo)
    except yaml.YAMLError as erro:
        raise PremissaInvalida([f"YAML mal formado em {caminho.name}: {erro}"]) from erro
    return premissas_de_dict(dados)


def premissas_para_dict(premissas: Premissas) -> dict[str, Any]:
    return asdict(premissas)


def ajustar(premissas: Premissas, caminho: str, valor: Any) -> Premissas:
    """Devolve uma cópia das premissas com um campo alterado.

    Exemplo: ajustar(p, "custos.custo_obra", 40_000_000)
    """
    partes = caminho.split(".")
    return _substituir(premissas, partes, valor).validar()


def _substituir(objeto: Any, partes: list[str], valor: Any) -> Any:
    if not is_dataclass(objeto):
        raise KeyError(f"caminho inválido: {'.'.join(partes)}")
    nome = partes[0]
    if nome not in {c.name for c in fields(objeto)}:
        raise KeyError(f"campo inexistente: {nome}")
    if len(partes) == 1:
        return replace(objeto, **{nome: valor})
    return replace(objeto, **{nome: _substituir(getattr(objeto, nome), partes[1:], valor)})


def _data_base_valida(texto: str) -> bool:
    try:
        ano, mes = texto.split("-")
        return len(ano) == 4 and 1 <= int(mes) <= 12 and int(ano) > 1900
    except (ValueError, AttributeError):
        return False
