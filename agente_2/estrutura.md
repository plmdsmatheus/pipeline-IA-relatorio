# data/inputs/
### Entradas obrigatórias do Agente 2:
- template_relatorio_*.pdf (obrigatório) → usado apenas para extrair os títulos principais (seções).
- Imagens citadas no texto: arquivos como .png/.jpg/.jpeg que serão inseridos no PDF quando aparecerem como (ver Figura: nome_do_arquivo.png) no relatório.
- Obs: o script detecta automaticamente o template pelo prefixo template_relatorio e usa o nome dele para definir o nome do projeto.

# data/outputs/insights.json
### Obrigatório (saída do Agente 1).
- É a única fonte de conteúdo para o texto do relatório (o agente é proibido de inventar números/datas/valores fora desse arquivo).

# agente_2/
### Saída do Agente 2:
- agente_2/<project_name>.md
- agente_2/<project_name>.pdf

# data/cache/
### Cache de dependências do PDF:
- data/cache/NotoSans-Regular.ttf (o agente baixa automaticamente se não existir/for inválida)

# agente_2/prompt.txt (ou onde estiver o script)
- Prompt-base para orientar o Claude (tom/estilo).
