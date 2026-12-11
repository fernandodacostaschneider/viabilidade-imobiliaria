# Metodologia

Este documento descreve como o motor transforma as premissas em fluxo de caixa e indicadores. Cada bloco aponta a função que o implementa.

## Convenções

| Item | Convenção |
|---|---|
| Moeda | R$ constantes da data-base (sem inflação) |
| Tempo | meses inteiros; mês 0 = data-base |
| Sinais | entradas de caixa positivas, saídas negativas |
| Taxas | efetivas; conversão mensal ↔ anual por juros compostos |
| Regime | caixa (o que entra e sai no mês) |

**Marcos do cronograma** (`premissas.py`):

- Entrega (habite-se) = início da obra + duração da obra
- Repasse = entrega + defasagem de repasse
- Mês-limite de vendas = horizonte − defasagem de repasse (garante que toda venda seja recebida dentro do horizonte)

## 1. Vendas (`fluxo.projetar_vendas`)

- No mês do lançamento: `vendas = % vendido no lançamento × estoque`
- Depois: `vendas = VSO × estoque remanescente`, com a VSO de obra até a entrega e a VSO pós-entrega depois dela
- Se o estoque remanescente ficar abaixo de meia unidade, o resto é vendido no mês
- Se ainda houver estoque no mês-limite, ele é vendido de uma vez e o resumo registra a **liquidação forçada** (sinal de que a premissa de velocidade é otimista para o horizonte)

VSO (vendas sobre oferta) é a fração do estoque disponível vendida no mês. Como incide sobre o estoque que sobra, as vendas caem ao longo do tempo.

## 2. Recebimentos (`fluxo.projetar_recebimentos`)

Cada mês de vendas forma uma safra com valor `V = unidades vendidas × preço da unidade`.

**Venda antes da entrega:**

| Parcela | Quando entra | Valor |
|---|---|---|
| Ato | mês da venda | `% ato × V` |
| Mensais | do mês seguinte à venda até o mês da entrega, em parcelas iguais | `% mensais × V` |
| Repasse | mês do repasse | `% repasse × V` |

**Venda após a entrega (unidade pronta):** `% ato pronto × V` no mês da venda e o saldo no mês da venda + defasagem de repasse.

Em moeda constante, a soma dos recebimentos é igual ao VGV. O teste `test_receita_recebida_igual_ao_vgv` garante isso.

## 3. Custos e despesas (`fluxo.gerar_fluxo`)

| Item | Base | Distribuição no tempo |
|---|---|---|
| Terreno | valor | parcelas iguais a partir do mês 0 |
| Projetos e legalização | valor | igual do mês 0 até o mês anterior ao início da obra |
| Obra | orçamento | curva S durante a obra |
| Comissão | % do valor vendido | mês da venda |
| Marketing | % do VGV | igual de 3 meses antes do lançamento até a entrega |
| Administração | % da receita recebida | mês do recebimento |
| Tributos | % da receita recebida | mês do recebimento |

**Curva S da obra** (`fluxo.curva_s`): o percentual acumulado da obra segue `F(x) = 3x² − 2x³`, com `x` = fração do prazo decorrido. O desembolso do mês `k` de uma obra de `n` meses é `F((k+1)/n) − F(k/n)`. O formato reproduz o perfil típico de um cronograma físico: ritmo lento na fundação, pico na estrutura e alvenaria, desaceleração no acabamento.

**Tributos:** o exemplo usa 4% sobre a receita recebida, que é o pagamento unificado do RET (IRPJ, CSLL, PIS e Cofins), previsto no art. 4º da Lei 10.931/2004 na redação vigente até 31/12/2026. A LC 214/2025 (art. 510) reduz esse percentual para 1,92% a partir de 01/01/2027, porque PIS e Cofins dão lugar à CBS e ao IBS, que seguem o regime específico de bens imóveis. A carga efetiva depende dos redutores aplicáveis a cada caso e deve ser informada no parâmetro `aliquota_tributos_receita`.

## 4. Financiamento à produção (`fluxo.projetar_financiamento`)

Versão simplificada do plano empresário (SFH):

- **Liberações:** `% financiado × desembolso de obra do mês`, do mês (início da obra + defasagem) até o último mês de obra. Não há liberação retroativa da obra já executada.
- **Juros:** `saldo devedor do início do mês × taxa mensal`, com taxa mensal = `(1 + taxa anual)^(1/12) − 1`. Os juros são pagos no mês ou somados ao saldo (`capitalizar_juros`).
- **Amortização:** o saldo inteiro é quitado no mês do repasse, quando o crédito dos compradores liquida a dívida.

**Fluxo do projeto** = recebimentos − custos − despesas (sem financiamento).
**Fluxo do acionista** = fluxo do projeto + liberações − juros pagos − amortização.

## 5. Indicadores (`indicadores.py`)

| Indicador | Definição |
|---|---|
| VGV | unidades × área privativa média × preço do m² |
| Resultado | soma do fluxo do período |
| Margem líquida | resultado ÷ receita recebida |
| VPL | `Σ Fₜ ÷ (1 + i)ᵗ`, com `i` = TMA mensal equivalente, na data-base |
| TIR | taxa mensal que zera o VPL, anualizada por `(1 + TIR mensal)¹² − 1` |
| Exposição máxima | maior valor negativo do saldo acumulado, em módulo, e o mês em que ocorre |
| Payback | primeiro mês a partir do qual o saldo acumulado fica ≥ 0 até o fim |
| Resultado ÷ exposição | resultado do acionista ÷ exposição máxima do acionista |

**Cálculo da TIR:** varredura do VPL em uma malha de taxas mensais de −99% a +100% para achar o primeiro intervalo com troca de sinal, seguida de bissecção até precisão de 10⁻¹². Fluxos imobiliários trocam de sinal várias vezes (pagamentos de terreno, sinais no lançamento, obra, repasse), e isso pode gerar mais de uma TIR. A função `quantidade_de_tirs` verifica se isso de fato ocorre. Quando ocorre, o resumo marca `tir_com_multiplas_raizes` e o VPL deve ser o critério de decisão.

**Juros do financiamento** = resultado do projeto − resultado do acionista (inclui os juros pagos e os capitalizados).

## 6. Sensibilidade (`sensibilidade.py`)

- **Tornado:** recalcula o VPL e a TIR do projeto mudando uma premissa por vez, nos choques abaixo, e ordena as variáveis pela amplitude do VPL.

| Variável | Pior caso | Melhor caso |
|---|---|---|
| Preço do m² | −10% | +10% |
| Custo de obra | +10% | −10% |
| Velocidade de vendas (VSO de obra e pós-entrega) | −30% | +30% |
| Prazo de obra | +6 meses | −3 meses |
| Terreno | +20% | −20% |

- **Grade de dois fatores:** margem líquida (ou outra métrica do resumo) para cada combinação de variação de preço e de custo de obra.

## 7. Limitações conhecidas

- Moeda constante: sem INCC na obra nem correção do saldo dos compradores
- Atraso de obra só desloca o caixa; não gera custo indireto adicional
- Sem distrato, inadimplência, permuta, assistência técnica pós-obra ou custo de estoque pronto (condomínio e IPTU)
- Tributos por alíquota única sobre a receita
- DRE em regime de caixa, não pelo POC (OCPC 04 / CPC 47)

## Referências

- Lei 10.931/2004: patrimônio de afetação e RET
- Lei Complementar 214/2025: CBS, IBS e regime específico de bens imóveis
- Lei 13.786/2018: distrato de unidades imobiliárias (fora do escopo desta versão)
