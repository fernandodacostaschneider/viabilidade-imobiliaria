# Viabilidade de incorporação imobiliária

Motor de viabilidade econômico-financeira para empreendimentos imobiliários: projeta o fluxo de caixa mensal de um lançamento e calcula **TIR, VPL, exposição máxima de caixa, payback e margem**, com e sem financiamento à produção, além da **sensibilidade** às premissas que mais movem o resultado.

**App online:** https://viabilidade-imobiliaria.streamlit.app

> Todos os dados do repositório são **fictícios** e ilustrativos. Não representam nenhuma empresa ou empreendimento real.

![Visão geral do app](docs/img/app_visao_geral.png)

## O problema de negócio

Antes de comprar um terreno ou aprovar um lançamento, o comitê de investimento de uma incorporadora precisa responder a três perguntas:

1. **O projeto remunera o capital?** (TIR acima da taxa mínima de atratividade, VPL positivo)
2. **Quanto caixa ele consome antes de se pagar, e quando?** (exposição máxima)
3. **O que derruba o resultado?** (sensibilidade a preço, custo, prazo e velocidade de vendas)

Na prática, essas respostas costumam viver em planilhas grandes, com fórmulas encadeadas difíceis de auditar. Este projeto separa **premissas** (um arquivo YAML legível), **cálculo** (funções Python testadas) e **apresentação** (app web e Excel), de modo que cada número seja rastreável até a premissa que o gerou.

## O que o caso exemplo mostra

Empreendimento fictício: 120 unidades de 70 m², preço de R$ 8.500/m², VGV de R$ 71,4 milhões, obra de 30 meses.

| Indicador | Resultado |
|---|---|
| Resultado do projeto | R$ 16,5 mi (margem líquida de 23,1%) |
| TIR do projeto (real, a.a.) | 20,6% |
| VPL na TMA de 12% a.a. | R$ 5,0 mi |
| Exposição máxima do projeto | R$ 33,2 mi no mês 35 |
| Exposição máxima com financiamento | R$ 15,6 mi no mês 33 |
| TIR do acionista com financiamento | 26,3% |

![Fluxo de caixa e saldo acumulado](docs/img/fluxo_acumulado.png)

**Leituras para a decisão:**

- **Preço e custo de obra dominam o risco.** Uma queda de 10% no preço do m² leva o VPL de R$ 5,0 mi para R$ 0,7 mi. Um estouro de 10% na obra leva a R$ 2,1 mi.
- **A velocidade de vendas pesa pouco neste caso**, porque 70% da receita entra no repasse bancário, depois da entrega. Vender 30% mais devagar reduz o VPL em cerca de R$ 0,6 mi.
- **O financiamento à produção corta a exposição em 53%** (de R$ 33,2 mi para R$ 15,6 mi), ao custo de R$ 2,2 mi em juros, e eleva a TIR do acionista de 20,6% para 26,3%.
- **Margem de segurança:** em todas as combinações de preço e custo de obra entre −10% e +10%, a margem líquida fica acima de 10%.

![Sensibilidade do VPL](docs/img/tornado.png)

## Como funciona

```
premissas (YAML)
   └─> vendas mês a mês (lançamento + VSO sobre o estoque)
         └─> recebimentos por safra (ato, mensais, repasse)
               └─> custos e despesas (terreno, projetos, obra em curva S, comissão, marketing, administração, tributos)
                     └─> financiamento à produção (liberações, juros, amortização no repasse)
                           └─> indicadores (TIR, VPL, exposição, payback, DRE gerencial)
                                 └─> sensibilidade (tornado e grade preço x custo)
                                       └─> app Streamlit e Excel
```

As fórmulas e convenções estão em [docs/metodologia.md](docs/metodologia.md).

## Como rodar

Requisitos: Python 3.11 ou superior. Baixe ou clone este repositório (botão **Code**, no topo da página) e, dentro da pasta dele:

```bash
python -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**App web** (abre no navegador):

```bash
streamlit run app/streamlit_app.py
```

**Linha de comando** (imprime os indicadores e grava o Excel em `saida/`, sem sobrescrever arquivos):

```bash
python scripts/rodar_viabilidade.py
python scripts/rodar_viabilidade.py --premissas dados/premissas_exemplo.yaml --saida saida
```

**Testes:**

```bash
pytest
```

Para estudar outro empreendimento, copie `dados/premissas_exemplo.yaml`, altere os valores e passe o novo arquivo em `--premissas`.

## Estrutura

```
├── app/streamlit_app.py         interface web
├── dados/premissas_exemplo.yaml premissas do caso fictício
├── docs/metodologia.md          fórmulas, convenções e limitações
├── scripts/
│   ├── rodar_viabilidade.py     execução pela linha de comando
│   └── gerar_graficos.py        gráficos do README
├── src/viabilidade/
│   ├── premissas.py             estrutura e validação das premissas
│   ├── fluxo.py                 vendas, recebimentos, custos e financiamento
│   ├── indicadores.py           TIR, VPL, exposição, payback e DRE
│   ├── sensibilidade.py         tornado e grade de dois fatores
│   ├── relatorio.py             exportação para Excel
│   └── formatacao.py            números no padrão brasileiro
└── tests/                       37 testes automatizados (pytest)
```

## Qualidade

- **Testes de conservação:** a receita recebida soma exatamente o VGV, o custo de obra desembolsado soma exatamente o orçamento, todas as unidades são vendidas e o financiamento liberado é integralmente amortizado.
- **TIR conferida por um segundo caminho:** o teste compara a TIR do motor com a da biblioteca `numpy-financial`.
- **Validação de premissas:** fluxo de pagamento que não soma 100%, horizonte curto demais ou campo ausente geram erro com mensagem clara, em vez de um resultado errado.
- **Integração contínua:** os testes rodam no GitHub Actions a cada push.

## Premissas e limitações

- **Moeda constante:** sem INCC, IPCA ou correção de saldo. Por isso as taxas (TMA, juros, TIR) são reais.
- **Tributos simplificados:** uma alíquota única sobre a receita recebida. O exemplo usa 4% (RET, Lei 10.931/2004, art. 4º, na redação vigente até 31/12/2026). A partir de 2027, a LC 214/2025 reduz o RET para 1,92% (IRPJ e CSLL), e a CBS e o IBS entram pelo regime específico de bens imóveis. Ajuste a carga efetiva do seu caso no YAML.
- **Atraso de obra só desloca o caixa:** o modelo não cria custo indireto adicional por mês de atraso.
- **Sem distratos, inadimplência ou permuta.**
- **Financiamento simplificado:** liberações proporcionais à obra a partir de um mês definido, sem retroativo, e quitação integral no repasse.
- **Regime de caixa:** a DRE é gerencial. Não segue o reconhecimento contábil por evolução de obra (POC).

## Próximos passos

- Correção monetária (INCC na obra, IPCA ou INCC no saldo dos clientes) e fluxo nominal
- Distratos (Lei 13.786/2018) e inadimplência
- Permuta física e financeira do terreno
- Receita contábil pelo POC (OCPC 04 / CPC 47) ao lado do caixa
- Simulação de Monte Carlo para preço, custo e velocidade de vendas

## Autor

**Fernando da Costa Schneider**, economista (mestrado em Economia Financeira pela Universidade de Coimbra), com atuação em controladoria e viabilidade de incorporação imobiliária.
[linkedin.com/in/fernando-schneider](https://www.linkedin.com/in/fernando-schneider)

Licença MIT.
