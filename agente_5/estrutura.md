# data/template/
### Entrada obrigatória
- Deve conter 1+ templates PDF (*.pdf)
- O script pega o primeiro PDF encontrado e usa somente como referência de estrutura/estilo (não copia texto).

# data/relatorios/
### Entrada obrigatória
- Coloque aqui os relatórios a serem integrados:
- *.md (lido inteiro em UTF-8)
- *.pdf (tenta extrair texto via PyPDF2; sem OCR)
- Se não houver nenhum .md ou .pdf, o script falha.

# outputs/
### Gera:
- outputs/relatorio_integralizado.md

# prompt.txt (na raiz do agente)
- Prompt-base com as regras de escrita (técnico/institucional, sem inventar dados, etc.)
