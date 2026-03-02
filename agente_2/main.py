"""
Agente 2 - Report Writer Agent (versão final com deduplicação e ordem de citação)
---------------------------------------------------------------------------------
- Usa o template_relatorio*.pdf apenas para extrair os títulos principais
- REMOVE a seção "MATERIAIS E MÉTODOS" do escopo (não cria e não escreve)
- Redige texto somente para as demais seções (na ordem do template)
- Deduplica tags (ver Figura / ver Tabela)
- Insere figuras imediatamente após o parágrafo onde foram citadas
- Cada figura inserida uma única vez, respeitando a ordem real no texto
- Fonte Noto Sans (Unicode completo, Google Fonts)
"""

import os, re, json, pandas as pd, unicodedata, requests
from tqdm import tqdm
from PyPDF2 import PdfReader
from anthropic import Anthropic
from fpdf import FPDF

# === Caminhos === #
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
INPUT_DIR = os.path.join(BASE_DIR, "data", "inputs")
INSIGHTS_FILE = os.path.join(BASE_DIR, "data", "outputs", "insights.json")
PROMPT_FILE = os.path.join(os.path.dirname(__file__), "prompt.txt")
FONT_DIR = os.path.join(BASE_DIR, "data", "cache")
os.makedirs(FONT_DIR, exist_ok=True)
FONT_PATH = os.path.join(FONT_DIR, "NotoSans-Regular.ttf")

# === Detectar template e nome do projeto (FAZER APENAS UMA VEZ) === #
template_file = next(
    (f for f in os.listdir(INPUT_DIR) 
     if f.lower().startswith("template_relatorio") and f.endswith(".pdf")),
    None
)

if not template_file:
    raise FileNotFoundError("❌ Nenhum template_relatorio_*.pdf encontrado em data/inputs")

template_path = os.path.join(INPUT_DIR, template_file)

# Extrair nome do projeto:
# Ex -> template_relatorio_ictiofauna.pdf → ictiofauna
project_name = (
    template_file.replace("template_relatorio_", "")
                .replace(".pdf", "")
                .strip()
)

# Caminhos finais de saída
OUTPUT_MD = os.path.join(BASE_DIR, "agente_2", f"{project_name}.md")
OUTPUT_PDF = os.path.join(BASE_DIR, "agente_2", f"{project_name}.pdf")

print(f"📄 Template detectado: {template_file}")
print(f"📘 Projeto: {project_name}")
print(f"📦 Output: agente_2/{project_name}.md/pdf")


client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

# === Utilitários === #
def is_valid_truetype(path: str) -> bool:
    try:
        with open(path, "rb") as f:
            header = f.read(4)
        return header in (b"\x00\x01\x00\x00", b"OTTO")
    except Exception:
        return False

def ensure_font_available():
    """Baixa a fonte NotoSans-Regular.ttf se necessário."""
    if not os.path.exists(FONT_PATH) or not is_valid_truetype(FONT_PATH):
        print("📥 Baixando fonte NotoSans-Regular.ttf (Unicode)...")
        url = "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoSans/NotoSans-Regular.ttf"
        try:
            resp = requests.get(url, timeout=30, allow_redirects=True)
            if resp.status_code == 200 and len(resp.content) > 10000:
                with open(FONT_PATH, "wb") as fw:
                    fw.write(resp.content)
                if is_valid_truetype(FONT_PATH):
                    print("✔ Fonte NotoSans-Regular.ttf baixada com sucesso.")
                else:
                    raise RuntimeError("Arquivo inválido (não é TTF/OTF).")
            else:
                raise RuntimeError(f"Download falhou: status {resp.status_code}")
        except Exception as e:
            print("⚠️ Erro ao baixar fonte:", e)
            print("Baixe manualmente de:")
            print("https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoSans/NotoSans-Regular.ttf")
            print("E coloque em:", FONT_PATH)

def sanitize_text_for_latin1(text: str) -> str:
    subs = {"μ": "u", "µ": "u", "°": " deg", "–": "-", "—": "-", "…": "..."}
    for k, v in subs.items():
        text = text.replace(k, v)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if ord(ch) >= 32)
    return text

def safe_text(text: str, max_chunk=100) -> str:
    """Evita FPDFException por 'palavras' gigantes sem espaços."""
    text = re.sub(r"[\x00-\x1f\x7f]", "", text)
    return re.sub(r"(\S{" + str(max_chunk) + r",})", r"\1 ", text)

ensure_font_available()


template_path = os.path.join(INPUT_DIR, template_file)
print(f"📄 Template de Relatório encontrado: {template_file}")

def extract_template_sections(pdf_path: str):
    """
    Extrai APENAS os títulos principais do template (numeração + caixa alta),
    e REMOVE qualquer seção que contenha 'MATERIAL' ou 'MÉTODO'.
    Ex.: "3. MATERIAIS E MÉTODOS", "4. RESULTADOS E DISCUSSÃO", "5. CONSIDERAÇÕES FINAIS"
    """
    reader = PdfReader(pdf_path)
    text = ""
    # lê as primeiras páginas onde os títulos costumam estar
    for page in reader.pages[:10]:
        text += page.extract_text() or ""

    # Normalização do texto para reconstruir títulos quebrados
    text = re.sub(r"(?<=\S)-\s*\n\s*", "", text)     # junta hífens de quebra
    text = re.sub(r"\n(?=[A-ZÁ-Ú])", " ", text)      # junta linhas iniciando com MAIÚSCULA
    text = re.sub(r"\s{2,}", " ", text)              # espaços duplicados
    text = text.replace("ﬂ", "fl").replace("ﬁ", "fi")# ligaduras comuns em PDFs

    # Padrão dos títulos principais: número + bloco em caps com >=2 palavras
    pattern = r"\b\d+\.\s+[A-ZÁ-Ú]{3,}(?:\s+[A-ZÁ-Ú]{3,}){1,6}\b"
    matches = re.findall(pattern, text)

    sections = []
    for m in matches:
        titulo_caps = m.split(". ", 1)[1].strip()
        # precisa ter duas+ palavras
        if len(titulo_caps.split()) < 2:
            continue
        # ignora metas/objetivos
        if re.search(r"\b(AVALIAR|CRIAR|ELABORAR|REALIZAR|GERAR|OBTER|ANALISAR|OBSERVAR)\b", titulo_caps, re.I):
            continue
        # adiciona título completo (com numeração)
        sections.append(m.strip())

    # dedup preservando ordem
    seen, result = set(), []
    for s in sections:
        if s not in seen:
            seen.add(s)
            result.append(s)

    # REMOVE Materiais e Métodos do escopo
    result = [s for s in result if ("MATERIAL" not in s.upper() and "MÉTODO" not in s.upper())]

    # fallback mínimo
    if not result:
        result = [
            "4. RESULTADOS E DISCUSSÃO",
            "5. CONSIDERAÇÕES FINAIS"
        ]

    return result

template_sections = extract_template_sections(template_path)

print("\n📌 Seções consideradas para geração (Materiais e Métodos removido):")
for s in template_sections:
    print(f" - {s}")

# === Carrega insights === #
with open(INSIGHTS_FILE, "r", encoding="utf-8") as f:
    insights_data = json.load(f)

def limpar_insight(texto: str) -> str:
    padroes = [
        r"relat[óo]rio anterior", r"relat[óo]rio antigo", r"campanha passada",
        r"no ciclo anterior", r"referente ao semestre anterior", r"resultados anteriores",
        r"histórico", r"dados antigos", r"ano anterior"
    ]
    for p in padroes:
        texto = re.sub(p, "", texto, flags=re.IGNORECASE)
    return texto.strip()

contexto_geral = ""
for item in insights_data:
    arquivo = item.get("arquivo")
    tipo = item.get("tipo")
    for insight in item.get("insights", []):
        contexto_geral += f"\n[Arquivo: {arquivo} | Tipo: {tipo}]\n{limpar_insight(insight)}\n"

# === Prompt-base === #
with open(PROMPT_FILE, "r", encoding="utf-8") as f:
    base_prompt = f.read()

estrutura_textual = "\n".join([f"- {s}" for s in template_sections])

prompt = f"""
{base_prompt}

# INSTRUÇÕES ABSOLUTAS
Você deve redigir o relatório técnico NOVO utilizando EXATAMENTE E SOMENTE os títulos abaixo como seções.
É PROIBIDO criar qualquer outra seção, título, subtítulo, divisão, numeração ou cabeçalho adicional.
Todo o conteúdo deve aparecer DENTRO das seções abaixo, respeitando os títulos originais (com numeração).
Cada seção deve começar exatamente com o título mostrado, sem alterar letras, pontuação ou ordem.
NÃO crie, renomeie ou adicione seções.
Se alguma seção não tiver conteúdo, mantenha apenas o título e um breve texto introdutório genérico.
Você está PROIBIDO de criar números, proporções, médias, datas ou qualquer valor quantitativo que NÃO esteja explicitamente em insights.json.
Se não houver valores numéricos nos insights, escreva de forma qualitativa.

⚠️ PROIBIÇÃO ABSOLUTA:
- NÃO crie nenhuma seção chamada “MATERIAIS E MÉTODOS” (nem variações).
- Gere conteúdo APENAS para as seções listadas abaixo.

Seções obrigatórias:
{estrutura_textual}

# ESTILO DE REFERÊNCIA
O arquivo template_relatorio.pdf serve apenas para aprendizado de estilo (tom, vocabulário e estrutura).
NÃO copie ou use dados antigos (anos, locais, nomes, números, valores ou citações).

# DADOS ATUAIS (única fonte de conteúdo)
{contexto_geral}

# TAREFA
Redija o novo relatório técnico com base nos dados acima, mantendo exatamente as seções obrigatórias.
Use o estilo e tom do template, mas apenas informações dos insights atuais.
"""

# === Geração com Claude (stream) === #
print("\n🚀 Gerando relatório técnico (stream)...\n")
final_text = ""
with client.messages.stream(
    model="claude-sonnet-4-5",
    max_tokens=50000,
    messages=[{"role": "user", "content": prompt}],
) as stream:
    for event in tqdm(stream, desc="📝 Redigindo relatório", ncols=100):
        if event.type == "content_block_delta":
            final_text += event.delta.text

# === Deduplicação de tags (Figura/Tabela) === #
def clean_repeated_tags(text: str) -> str:
    text = re.sub(r'(\(ver Figura: [^)]+\))(\s*\1)+', r'\1', text)
    text = re.sub(r'(\(ver Tabela: [^)]+\))(\s*\1)+', r'\1', text)
    seen = set()
    def unique_tag(match):
        tag = match.group(0)
        if tag in seen:
            return ""
        seen.add(tag)
        return tag
    text = re.sub(r'\(ver Figura: [^)]+\)', unique_tag, text)
    text = re.sub(r'\(ver Tabela: [^)]+\)', unique_tag, text)
    return text

final_text = clean_repeated_tags(final_text)

# === Pós-processamento: reordenação por seções do template === #
import difflib

def find_model_headings(text: str):
    """Detecta apenas headings que sejam EXACT matches dos títulos do template (com numeração)."""
    headings = []
    for sec in template_sections:
        normalized = re.escape(sec).replace("\\ ", "\\s+")
        pattern = rf"(?<!\w){normalized}(?!\w)"
        for m in re.finditer(pattern, text, flags=re.IGNORECASE):
            headings.append((sec, m.start()))
    return headings

def map_headings_to_template(found_headings, template_sections, cutoff=0.6):
    mapping = {}
    for h, _ in found_headings:
        candidates = difflib.get_close_matches(h, template_sections, n=1, cutoff=cutoff)
        mapping[h] = candidates[0] if candidates else None
    return mapping

def build_ordered_report_from_model_output(model_text: str, template_sections):
    """Monta um texto com EXATAMENTE as seções do template (sem Materiais e Métodos)."""
    found = find_model_headings(model_text)
    mapping = map_headings_to_template(found, template_sections, cutoff=0.6)

    heading_positions = [(idx, h) for (h, idx) in found]
    heading_positions.sort()

    # Conteúdo entre headings
    segments = {}
    if heading_positions:
        for i, (pos, h) in enumerate(heading_positions):
            start = pos + len(h) + 1
            end = heading_positions[i+1][0] if i+1 < len(heading_positions) else len(model_text)
            seg = model_text[start:end].strip()
            segments[h] = seg

    section_contents = {s: "" for s in template_sections}
    for model_h, mapped in mapping.items():
        content = segments.get(model_h, "").strip()
        if mapped and content:
            if section_contents[mapped]:
                section_contents[mapped] += "\n\n" + content
            else:
                section_contents[mapped] = content
        else:
            if content:
                non_empty = [s for s in template_sections if section_contents[s].strip()]
                if non_empty:
                    section_contents[non_empty[-1]] += "\n\n" + content
                else:
                    section_contents[template_sections[0]] += content

    if not segments:
        paras = [p.strip() for p in re.split(r"\n{2,}", model_text) if p.strip()]
        if paras:
            per_section = max(1, len(paras) // max(1, len(template_sections)))
            idx = 0
            for s in template_sections:
                chunk = "\n\n".join(paras[idx: idx+per_section])
                section_contents[s] = chunk
                idx += per_section
            if idx < len(paras):
                section_contents[template_sections[-1]] += "\n\n" + "\n\n".join(paras[idx:])

    final_parts = []
    for s in template_sections:
        final_parts.append(s)
        body = section_contents.get(s, "").strip()
        final_parts.append(body if body else "")

    return "\n\n".join(final_parts)

final_text = build_ordered_report_from_model_output(final_text, template_sections)

# === Índices de figuras/tabelas e ordem real de figuras === #
figures_order = re.findall(r'\(ver Figura: ([^)]+)\)', final_text)
tables_order = re.findall(r'\(ver Tabela: ([^)]+)\)', final_text)

print(f"📊 Total de figuras citadas: {len(figures_order)}")
print(f"📈 Total de tabelas citadas: {len(tables_order)}")

figure_citations = []
for match in re.finditer(r'\(ver Figura: ([^)]+)\)', final_text):
    filename = match.group(1).strip()
    index = match.start()
    figure_citations.append((index, filename))
figure_citations.sort(key=lambda x: x[0])

print("\n📌 Ordem REAL das figuras no texto:")
for pos, name in figure_citations:
    print(f" - {name} (posição {pos})")

# === Salva Markdown === #
os.makedirs(os.path.dirname(OUTPUT_MD), exist_ok=True)
with open(OUTPUT_MD, "w", encoding="utf-8") as f:
    f.write(final_text)
print(f"✅ Relatório Markdown salvo em: {OUTPUT_MD}")

# === Classe PDF e renderização === #
class PDF(FPDF):
    def footer(self):
        self.set_y(-15)
        self.set_font(active_font, "I", 9)
        self.cell(0, 10, f"Página {self.page_no()}", align="C")

pdf = PDF()
USE_UNICODE_FONT = False
try:
    if os.path.exists(FONT_PATH) and is_valid_truetype(FONT_PATH):
        pdf.add_font("NotoSans", "", FONT_PATH)
        pdf.add_font("NotoSans", "B", FONT_PATH)
        pdf.add_font("NotoSans", "I", FONT_PATH)
        active_font = "NotoSans"
        USE_UNICODE_FONT = True
        print("✔ Fonte NotoSans carregada com sucesso.")
    else:
        raise RuntimeError("Fonte NotoSans não válida.")
except Exception as e:
    print("⚠️ Falha ao usar NotoSans:", e)
    print("Usando fallback Helvetica (latin-1).")
    active_font = "Helvetica"

pdf.set_auto_page_break(auto=True, margin=15)
pdf.add_page()
pdf.set_font(active_font, "", 12)

def gerar_titulo(nome_arquivo: str, tipo: str, numero: int) -> str:
    nome = os.path.splitext(nome_arquivo)[0]
    nome_formatado = re.sub(r"[_\-]+", " ", nome).strip().capitalize()
    return f"Figura {numero} – {nome_formatado}"

# === RENDERIZADOR: figura após parágrafo, na ordem absoluta === #
figure_queue = [fname for _, fname in figure_citations]  # fila de figuras na ordem real
figure_index = 0
inserted_figures = set()

for paragraph in final_text.split("\n"):
    if not paragraph.strip():
        continue

    # escreve o parágrafo
    text_to_write = paragraph if USE_UNICODE_FONT else sanitize_text_for_latin1(paragraph)
    pdf.multi_cell(0, 8, safe_text(text_to_write))
    pdf.ln(2)

    # figuras citadas neste parágrafo
    fig_matches = re.findall(r"\(ver Figura: ([^)]+)\)", paragraph)

    for fig in fig_matches:
        # respeita ordem absoluta: só insere se for a próxima da fila
        if not figure_queue or fig != figure_queue[0]:
            continue

        # consome da fila e evita duplicar
        figure_queue.pop(0)
        if fig in inserted_figures:
            continue

        fig_path = os.path.join(INPUT_DIR, fig)

        # título da figura
        figure_index += 1
        titulo = gerar_titulo(fig, "figura", figure_index)
        pdf.set_font(active_font, "B", 11)
        pdf.multi_cell(0, 8, titulo)
        pdf.ln(2)

        # imagem
        if os.path.exists(fig_path):
            try:
                pdf.image(fig_path, w=160)
            except Exception as e:
                pdf.set_font(active_font, "", 10)
                pdf.multi_cell(0, 8, f"[Erro ao inserir figura {fig}: {e}]")
        else:
            pdf.set_font(active_font, "", 10)
            pdf.multi_cell(0, 8, f"[Figura não encontrada: {fig}]")

        pdf.ln(6)
        inserted_figures.add(fig)

# === Salva PDF === #
os.makedirs(os.path.dirname(OUTPUT_PDF), exist_ok=True)
pdf.output(OUTPUT_PDF)
print(f"✅ Relatório PDF salvo em: {OUTPUT_PDF}")
