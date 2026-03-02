"""
Agente 3 - Revisor Técnico Inteligente
--------------------------------------
Funções:
- Lê o termo de referência (termo_referencia*.pdf) em data/agente3/
- Lê o relatório final do Agente 2 (relatorio.md)
- Compara ambos, analisando aderência, lacunas, inconsistências
- Gera arquivo de revisão: relatorio_revisao.md
"""

import os
import re
from PyPDF2 import PdfReader
from anthropic import Anthropic

# ================================================
# Caminhos
# ================================================

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
AGENTE3_DIR = os.path.join(BASE_DIR, "data", "agente3")
OUTPUT_DIR = os.path.join(BASE_DIR, "data", "outputs")

RELATORIO_FINAL = os.path.join(OUTPUT_DIR, "relatorio.md")
REVISAO_OUTPUT = os.path.join(OUTPUT_DIR, "relatorio_revisao.md")
PROMPT_FILE = os.path.join(os.path.dirname(__file__), "prompt.txt")

# === Carrega prompt-base === #
with open(PROMPT_FILE, "r", encoding="utf-8") as f:
    base_prompt = f.read()

client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

# ================================================
# Localizar termo de referência (flexível)
# ================================================

def find_termo_referencia():
    """
    Aceita QUALQUER arquivo:
        termo_referencia*.pdf
    Ex:
        termo_referencia.pdf
        termo_referencia_programaX.pdf
        termo_referencia_monitoramento2025.pdf
    """
    if not os.path.exists(AGENTE3_DIR):
        raise FileNotFoundError("❌ A pasta data/agente3/ não existe.")

    for f in os.listdir(AGENTE3_DIR):
        if re.match(r"^termo_referencia.*\.pdf$", f, flags=re.IGNORECASE):
            return os.path.join(AGENTE3_DIR, f)

    raise FileNotFoundError(
        "❌ Nenhum arquivo termo_referencia*.pdf encontrado em data/agente3/\n"
        "Exemplos aceitos:\n"
        " - termo_referencia.pdf\n"
        " - termo_referencia_programaX.pdf\n"
        " - termo_referencia_monitoramento2025.pdf\n"
    )

TERMO_PATH = find_termo_referencia()
print(f"📄 Termo de referência encontrado: {os.path.basename(TERMO_PATH)}")

# ================================================
# Ler PDF do termo
# ================================================

def extract_pdf_text(path, max_chars=50000):
    """Extrai texto do termo (sem formatação, para análise do modelo)."""
    try:
        reader = PdfReader(path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() or ""
            if len(text) > max_chars:
                break
        return text
    except Exception as e:
        return f"[ERRO AO LER PDF DO TERMO: {e}]"

termo_text = extract_pdf_text(TERMO_PATH)

# ================================================
# Ler relatório final do Agente 2
# ================================================

if not os.path.exists(RELATORIO_FINAL):
    raise FileNotFoundError(
        "❌ O relatório final (relatorio.md) não foi encontrado em data/outputs/.\n"
        "Execute o Agente 2 antes do Agente 3."
    )

with open(RELATORIO_FINAL, "r", encoding="utf-8") as f:
    relatorio_text = f.read()

# ================================================
# PROMPT DO AGENTE 3
# ================================================

# === Monta prompt final === #
prompt = f"""
{base_prompt}

# DOCUMENTOS DE REFERÊNCIA PARA A REVISÃO

## RELATÓRIO GERADO
{relatorio_text}

## TERMO DE REFERÊNCIA
{termo_text}

# TAREFA
Produza o documento de revisão seguindo estritamente as regras especificadas no prompt-base.
"""

# ================================================
# Gerar revisão (streaming Claude)
# ================================================

print("\n🔍 Gerando análise do revisor...\n")
revisao_text = ""

with client.messages.stream(
    model="claude-sonnet-4-5",
    max_tokens=50000,
    messages=[{"role": "user", "content": prompt}],
) as stream:
    for event in stream:
        if event.type == "content_block_delta":
            revisao_text += event.delta.text

# ================================================
# Salvar arquivo de revisão
# ================================================

with open(REVISAO_OUTPUT, "w", encoding="utf-8") as f:
    f.write(revisao_text)

print(f"✅ Arquivo de revisão gerado: {REVISAO_OUTPUT}")
