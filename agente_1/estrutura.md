# Estrutura de pastas (Agente 1)

## data/inputs/
- Entrada do agente.
- Coloque aqui os arquivos que serão lidos/analisados: csv, md, txt, pdf, png/jpg/jpeg, etc.
- Regra importante: arquivos cujo nome contenha “termo” ou “template” (case-insensitive) são ignorados pelo script.

## data/outputs/
- Saída do agente.
- O agente gera data/outputs/insights.json com os insights interpretativos por arquivo.

## agent1/prompt.txt (ou onde estiver o script)
- Prompt-base usado para montar o prompt final enviado ao Claude.
- O script lê esse arquivo para orientar o modelo.
