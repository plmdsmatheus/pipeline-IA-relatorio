# Pipeline de IA para Relatórios Técnicos

Pipeline de **5 agentes de IA** que transforma dados brutos de projetos (tabelas CSV, PDFs, textos e figuras) em **relatórios técnicos formais**, revisa esses relatórios contra um termo de referência e, por fim, consolida vários projetos num único relatório integrado.

Cada agente é um script Python independente que usa o **Claude Sonnet 4.5** (API da Anthropic), com um prompt próprio e uma tarefa bem delimitada. A saída de um agente é a entrada do próximo.

> Regra central de todos os prompts: **o modelo não pode inventar dados**. Todo número, data ou conclusão precisa vir dos arquivos de entrada.

## Como o pipeline funciona

```
 data/inputs/ (CSV, PDF, MD, TXT, figuras)
        │
        ▼
 ┌──────────────┐   insights.json   ┌──────────────┐   relatório .md + .pdf
 │  Agente 1    │ ────────────────▶ │  Agente 2    │ ─────────────────────┐
 │  Insights    │                   │  Redator     │                      │
 └──────────────┘                   └──────────────┘                      │
                                                                          ▼
                             ┌──────────────┐               ┌──────────────────┐
  termo de referência ─────▶ │  Agente 3    │               │  Agente 4        │
                             │  Revisor     │               │  Consolidador    │
                             └──────────────┘               └──────────────────┘
                              relatorio_revisao.md            relatorio_integrado.md + .pdf
                                                                          │
                                                                          ▼
                                                            ┌──────────────────┐
                                                            │  Agente 5        │
                                                            │  Integrador      │
                                                            └──────────────────┘
                                                             relatorio_integralizado.md
```

| Agente | Papel | Entrada | Saída |
|---|---|---|---|
| **1. Insights** | Lê cada arquivo de entrada e extrai insights interpretativos (padrões, tendências, anomalias) em JSON | `data/inputs/` | `data/outputs/insights.json` |
| **2. Redator** | Escreve um relatório técnico contínuo a partir dos insights, seguindo as seções de um template em PDF, e insere figuras e tabelas no ponto certo do texto | `insights.json` + `template_relatorio_*.pdf` + figuras | `agente_2/<projeto>.md` e `.pdf` |
| **3. Revisor** | Compara o relatório com o termo de referência e aponta conformidades, lacunas, problemas e recomendações | relatório + `termo_referencia*.pdf` | `data/outputs/relatorio_revisao.md` |
| **4. Consolidador** | Reescreve os relatórios de projeto num relatório técnico completo (apresentação, introdução, objetivos, metodologia, resultados, discussão, conclusões) | relatórios do Agente 2 + template `MonitoramentoIntegrado_*.pdf` | `agente_4/relatorio_integrado.md` e `.pdf` |
| **5. Integrador** | Junta vários projetos numa única seção narrativa ("Integração do Meio Físico"), comparando achados entre eles | relatórios `.md`/`.pdf` + template | `agente_5/outputs/relatorio_integralizado.md` |

## Destaques técnicos

- **Saída estruturada e tolerante a falhas:** o Agente 1 exige JSON do modelo e extrai o objeto com regex. Se o JSON vier inválido ou a chamada falhar, o arquivo é registrado com o erro e o pipeline segue.
- **Respostas por streaming:** as chamadas usam `client.messages.stream`, o que permite respostas longas (até 50–60 mil tokens) sem estourar o tempo limite.
- **Relatório organizado pelo template:** o Agente 2 extrai os títulos das seções do PDF de template e reorganiza o texto do modelo nessa ordem, com correspondência aproximada de títulos (`difflib`).
- **Marcações de figuras e tabelas:** o texto gerado usa marcações como `(ver Figura: grafico.png)` e `(ver Tabela: dados.csv)`. O script troca cada uma pela imagem real e numera as legendas no PDF. Marcações repetidas são removidas.
- **Geração de PDF:** feita com `fpdf2`, usando a fonte Noto Sans (baixada e validada automaticamente na primeira execução) para os acentos saírem corretos.
- **Prompts versionados:** cada agente tem seu `prompt.txt`, com regras de tom, formato e proibições, separado do código.

## Stack

Python · Anthropic API (Claude Sonnet 4.5) · PyPDF2 · fpdf2 · pandas · matplotlib · tqdm

## Como rodar

**Pré-requisitos:** Python 3.10+ e uma chave da API da Anthropic.

```bash
git clone https://github.com/plmdsmatheus/pipeline-IA-relatorio.git
cd pipeline-IA-relatorio

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

export ANTHROPIC_API_KEY="sua_chave_aqui"   # Windows (PowerShell): $env:ANTHROPIC_API_KEY="..."
```

Coloque os arquivos de entrada nas pastas esperadas (veja o `estrutura.md` de cada agente) e rode os agentes em ordem:

```bash
python agente_1/main.py   # gera data/outputs/insights.json
python agente_2/main.py   # gera o relatório do projeto (.md e .pdf)
python agente_3/main.py   # gera a revisão do relatório
python agente_4/main.py   # gera o relatório consolidado
python agente_5/main.py   # gera o relatório integrado de vários projetos
```

### Estrutura de pastas

```
pipeline-IA-relatorio/
├── agente_1/ … agente_5/      # main.py, prompt.txt e estrutura.md de cada agente
├── data/
│   ├── inputs/                # dados do projeto + template_relatorio_*.pdf + figuras
│   ├── outputs/               # insights.json, relatorio_revisao.md
│   ├── agente3/               # termo_referencia*.pdf
│   └── cache/                 # fonte NotoSans usada nos PDFs
└── requirements.txt
```

Os documentos de entrada (dados, templates e termos de referência) não estão no repositório, porque eram materiais de projetos reais.

## Limitações conhecidas

- **Figuras não são analisadas pelo modelo.** O Agente 1 envia só o nome da imagem, não a imagem. Os insights sobre gráficos dependem dos outros arquivos.
- **Entradas resumidas.** Para caber no contexto, CSVs são enviados como prévia das 10 primeiras linhas, e PDFs e textos são cortados em 8 mil caracteres.
- **Caminhos entre agentes.** O Agente 3 espera o relatório em `data/outputs/relatorio.md`, mas o Agente 2 salva em `agente_2/<projeto>.md`. Hoje é preciso copiar o arquivo manualmente. O Agente 5 lê as pastas relativas à própria pasta (`agente_5/data/...`).
- **Sem OCR.** PDFs digitalizados como imagem não têm texto extraído.

## Próximos passos

- [ ] Um orquestrador único (`run_pipeline.py`) que rode os 5 agentes em sequência e padronize os caminhos
- [ ] Enviar as figuras ao modelo como imagem (visão) no Agente 1
- [ ] Usar *structured outputs* / *tool use* no lugar da extração de JSON por regex
- [ ] Testes automatizados com respostas do modelo simuladas (mock)
- [ ] Um exemplo de entrada e saída fictício no repositório, para quem quiser testar
