"""
Agente 4 - Integrador de Relatórios (Versão Final)
--------------------------------------------------
Funções:
- Lê o template integrado (MonitoramentoIntegrado_*.pdf)
- Extrai automaticamente as seções 1–3 do template
- Lê relatórios do agente_2 (MD e PDF)
- Para PDF sem texto, emite alerta (fallback manual)
- Gera as seções 4, 5 e 6 via IA (Claude)
- Constrói um relatório integrado final em Markdown e PDF
- Mantém o estilo do template (formal, institucional)
"""

import os
import re
import json
from PyPDF2 import PdfReader
from anthropic import Anthropic
from fpdf import FPDF
import requests
import unicodedata

# ================================================
# CAMINHOS
# ================================================
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
AGENTE2_DIR = os.path.join(BASE_DIR, "agente_2")
AGENTE4_DIR = os.path.join(BASE_DIR, "agente_4")
TEMPLATE_DIR = AGENTE4_DIR

OUTPUT_MD = os.path.join(AGENTE4_DIR, "relatorio_integrado.md")
OUTPUT_PDF = os.path.join(AGENTE4_DIR, "relatorio_integrado.pdf")

PROMPT_FILE = os.path.join(AGENTE4_DIR, "prompt.txt")

FONT_DIR = os.path.join(BASE_DIR, "data", "cache")
os.makedirs(FONT_DIR, exist_ok=True)
FONT_PATH = os.path.join(FONT_DIR, "NotoSans-Regular.ttf")

client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))


# ================================================
# FONTE NOTOSANS
# ================================================
def is_valid_truetype(path):
    try:
        with open(path, "rb") as f:
            header = f.read(4)
        return header in (b"\x00\x01\x00\x00", b"OTTO")
    except:
        return False


def ensure_font_available():
    if not os.path.exists(FONT_PATH):
        print("📥 Baixando fonte NotoSans-Regular.ttf ...")
        url = "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoSans/NotoSans-Regular.ttf"
        resp = requests.get(url, timeout=30)
        with open(FONT_PATH, "wb") as fw:
            fw.write(resp.content)
        print("✔ Fonte baixada.")


ensure_font_available()


# ================================================
# ENCONTRAR TEMPLATE
# ================================================
def find_template():
    for f in os.listdir(TEMPLATE_DIR):
        if re.match(r"MonitoramentoIntegrado_.*\.pdf$", f, re.I):
            return os.path.join(TEMPLATE_DIR, f)
    raise FileNotFoundError("❌ Template integrado não encontrado.")


TEMPLATE_PATH = find_template()
print(f"📄 Template integrado encontrado: {os.path.basename(TEMPLATE_PATH)}")


# ================================================
# EXTRAÇÃO DE TEXTO DE PDF (OPÇÃO C)
# ================================================
def extract_text_from_pdf(pdf_path, max_pages=None):
    """
    Extração híbrida:
    - Tenta extrair texto com PyPDF2
    - Se não retornar texto, avisa que PDF pode ser digitalizado
    - Sem OCR automático
    """
    try:
        reader = PdfReader(pdf_path)
    except Exception as e:
        print(f"⚠️ Erro ao abrir PDF '{pdf_path}': {e}")
        return ""

    text_parts = []
    num_pages = len(reader.pages)
    pages_to_read = num_pages if max_pages is None else min(num_pages, max_pages)

    for i in range(pages_to_read):
        try:
            page = reader.pages[i]
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
        except Exception as e:
            print(f"⚠️ Falha extraindo página {i} de {os.path.basename(pdf_path)}: {e}")
            continue

    full_text = "\n".join(text_parts).strip()

    if not full_text:
        print(f"⚠️ Aviso: PDF '{os.path.basename(pdf_path)}' parece não conter texto (possível digitalização).")
        print("   ➤ É necessário OCR manual para obter o conteúdo deste arquivo.")

    return full_text


# ================================================
# EXTRAIR SEÇÕES 1,2,3 DO TEMPLATE
# ================================================
def extract_section(pdf_path, section_number):
    reader = PdfReader(pdf_path)
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text

    pattern = rf"{section_number}\.\s+[A-ZÇÃÕÁÉÍÓÚ ]+"
    sections = re.findall(pattern, text)

    if not sections:
        return ""

    start_title = sections[0]
    start_idx = text.index(start_title)

    try:
        next_pattern = rf"{section_number+1}\.\s+[A-ZÇÃÕÁÉÍÓÚ ]+"
        next_title = re.findall(next_pattern, text)[0]
        end_idx = text.index(next_title)
        return text[start_idx:end_idx].strip()

    except Exception:
        return text[start_idx:].strip()


sec1 = extract_section(TEMPLATE_PATH, 1)
sec2 = extract_section(TEMPLATE_PATH, 2)
sec3 = extract_section(TEMPLATE_PATH, 3)


# ================================================
# CARREGAR RELATÓRIOS (PDF + MD)
# ================================================
def load_project_reports(max_pdf_pages=None):
    reports = {}

    for f in sorted(os.listdir(AGENTE2_DIR)):
        path = os.path.join(AGENTE2_DIR, f)
        name, ext = os.path.splitext(f)
        ext = ext.lower()

        # MD
        if ext == ".md":
            try:
                with open(path, "r", encoding="utf-8") as fp:
                    reports[name] = fp.read()
            except UnicodeDecodeError:
                with open(path, "r", encoding="latin-1") as fp:
                    reports[name] = fp.read()

        # PDF
        elif ext == ".pdf":
            txt = extract_text_from_pdf(path, max_pages=max_pdf_pages)
            reports[name] = txt

    return reports


project_reports = load_project_reports()
print(f"📘 {len(project_reports)} relatórios de projeto carregados (PDF + MD).")


# ================================================
# MONTAGEM DO PROMPT FINAL
# ================================================
with open(PROMPT_FILE, "r", encoding="utf-8") as f:
    base_prompt = f.read()

prompt = f"""
{base_prompt}

# SEÇÕES DO TEMPLATE (copiadas)
## 1. INTRODUÇÃO
{sec1}

## 2. OBJETIVOS
{sec2}

## 3. MATERIAL E MÉTODOS
{sec3}

# RELATÓRIOS DE PROJETO (Entradas do Agente 2)
{json.dumps(project_reports, indent=2, ensure_ascii=False)}

# TAREFA
Escreva as seções:
4. SÍNTESE DOS RESULTADOS OBTIDOS NO PERÍODO
5. SÍNTESE DOS RESULTADOS POR PROJETO
6. CONSIDERAÇÕES FINAIS

Seguindo rigorosamente a linguagem, tom e formato do template.
"""


# ================================================
# GERAÇÃO DO RELATÓRIO FINAL VIA CLAUDE
# ================================================
print("\n🚀 Gerando relatório integrado...\n")
final_sections = ""

with client.messages.stream(
    model="claude-sonnet-4-5",
    max_tokens=50000,
    messages=[{"role": "user", "content": prompt}]
) as stream:
    for event in stream:
        if event.type == "content_block_delta":
            final_sections += event.delta.text


# MONTA DOCUMENTO COMPLETO
relatorio_final = (
    sec1 + "\n\n" +
    sec2 + "\n\n" +
    sec3 + "\n\n" +
    final_sections
)

# SALVA MD
with open(OUTPUT_MD, "w", encoding="utf-8") as f:
    f.write(relatorio_final)

print(f"📄 Markdown salvo em: {OUTPUT_MD}")


# ================================================
# GERAÇÃO DO PDF FINAL
# ================================================
class PDF(FPDF):
    def footer(self):
        self.set_y(-15)
        self.set_font("NotoSans", "I", 8)
        self.cell(0, 10, f"Página {self.page_no()}", align="C")


pdf = PDF()
pdf.add_page()

pdf.add_font("NotoSans", "", FONT_PATH)
pdf.add_font("NotoSans", "B", FONT_PATH)
pdf.add_font("NotoSans", "I", FONT_PATH)

pdf.set_font("NotoSans", "", 11)

for line in relatorio_final.split("\n"):
    pdf.multi_cell(0, 7, line)
    pdf.ln(1)

pdf.output(OUTPUT_PDF)
print(f"📘 PDF final salvo em: {OUTPUT_PDF}")
