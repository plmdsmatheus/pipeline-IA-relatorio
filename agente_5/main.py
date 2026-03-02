"""
Agente Integrador Final
-----------------------
- Lê um template PDF apenas como referência estrutural
- Lê múltiplos relatórios (.md e .pdf)
- Integra, sintetiza e interpreta os conteúdos
- NÃO copia texto do template
- NÃO inventa dados
- Produz texto corrido, técnico e institucional
- Gera um relatório integralizado em Markdown
"""

import os
import re
from PyPDF2 import PdfReader
from anthropic import Anthropic

# =====================================================
# Caminhos
# =====================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

TEMPLATE_DIR = os.path.join(BASE_DIR, "data", "template")
RELATORIOS_DIR = os.path.join(BASE_DIR, "data", "relatorios")
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")

PROMPT_FILE = os.path.join(BASE_DIR, "prompt.txt")
OUTPUT_MD = os.path.join(OUTPUT_DIR, "relatorio_integralizado.md")

os.makedirs(OUTPUT_DIR, exist_ok=True)

client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

# =====================================================
# Utilitários
# =====================================================

def extract_pdf_text(path, max_chars=60000):
    """Extrai texto bruto de PDF."""
    try:
        reader = PdfReader(path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() or ""
            if len(text) >= max_chars:
                break
        return text
    except Exception as e:
        return f"[ERRO AO LER PDF {os.path.basename(path)}: {e}]"

def read_md(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

# =====================================================
# Carregar Template
# =====================================================

template_files = [
    f for f in os.listdir(TEMPLATE_DIR)
    if f.lower().endswith(".pdf")
]

if not template_files:
    raise FileNotFoundError("❌ Nenhum template PDF encontrado em data/template/")

template_path = os.path.join(TEMPLATE_DIR, template_files[0])
print(f"📄 Template encontrado: {template_files[0]}")

template_text = extract_pdf_text(template_path)

# =====================================================
# Carregar Relatórios
# =====================================================

relatorios_texto = []

for file in os.listdir(RELATORIOS_DIR):
    path = os.path.join(RELATORIOS_DIR, file)

    if file.lower().endswith(".md"):
        print(f"📘 Relatório MD carregado: {file}")
        content = read_md(path)
    elif file.lower().endswith(".pdf"):
        print(f"📕 Relatório PDF carregado: {file}")
        content = extract_pdf_text(path)
    else:
        continue

    relatorios_texto.append(
        f"\n### RELATÓRIO: {file}\n{content}\n"
    )

if not relatorios_texto:
    raise FileNotFoundError("❌ Nenhum relatório encontrado em data/relatorios/")

print(f"📚 Total de relatórios carregados: {len(relatorios_texto)}")

# =====================================================
# Prompt
# =====================================================

with open(PROMPT_FILE, "r", encoding="utf-8") as f:
    base_prompt = f.read()

prompt = f"""
{base_prompt}

# TEMPLATE DE REFERÊNCIA (APENAS PARA ESTRUTURA E ESTILO)
{template_text}

# RELATÓRIOS DE PROJETOS (FONTE ÚNICA DE CONTEÚDO)
{''.join(relatorios_texto)}

# TAREFA
Produza um relatório técnico integralizado seguindo rigorosamente as instruções.
"""

# =====================================================
# Geração com Claude (stream)
# =====================================================

print("\n🚀 Gerando relatório integralizado...\n")

final_text = ""

with client.messages.stream(
    model="claude-sonnet-4-5",
    max_tokens=60000,
    messages=[{"role": "user", "content": prompt}],
) as stream:
    for event in stream:
        if event.type == "content_block_delta":
            final_text += event.delta.text

# =====================================================
# Salvar saída
# =====================================================

with open(OUTPUT_MD, "w", encoding="utf-8") as f:
    f.write(final_text)

print(f"✅ Relatório integralizado salvo em: {OUTPUT_MD}")
