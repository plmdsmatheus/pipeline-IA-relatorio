"""
Agente 1 - Data Insight Agent
----------------------------------
Função:
  - Ler arquivos da pasta data/inputs (csv, md, pdf, png, etc.)
  - Enviar o conteúdo para o modelo Claude (via stream)
  - Gerar um arquivo data/outputs/insights.json com insights interpretativos

Requisitos:
  pip install anthropic PyPDF2 tqdm
  export ANTHROPIC_API_KEY="sua_chave_aqui"
"""

import os
import json
import csv
import re
from tqdm import tqdm
from PyPDF2 import PdfReader
from anthropic import Anthropic
from json import JSONDecodeError

# === Configurações === #
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
INPUT_DIR = os.path.join(BASE_DIR, "data", "inputs")
OUTPUT_FILE = os.path.join(BASE_DIR, "data", "outputs", "insights.json")
PROMPT_FILE = os.path.join(os.path.dirname(__file__), "prompt.txt")

# Inicializa o cliente Claude
client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

# === Lê prompt-base === #
with open(PROMPT_FILE, "r", encoding="utf-8") as f:
    base_prompt = f.read()

# === Função para ler arquivos === #
def read_file_content(path):
    ext = path.lower().split(".")[-1]
    try:
        if ext == "csv":
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                reader = csv.reader(f)
                rows = list(reader)[:10]
            preview = "\n".join([", ".join(r) for r in rows])
            return f"Prévia da tabela (10 primeiras linhas):\n{preview}"

        elif ext in ("md", "txt"):
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()[:8000]

        elif ext == "pdf":
            reader = PdfReader(path)
            text = ""
            for page in reader.pages[:10]:
                text += page.extract_text() or ""
            return text.strip()[:8000] or "[PDF sem texto legível]"

        elif ext in ("png", "jpg", "jpeg"):
            return f"[Arquivo de imagem detectado: {os.path.basename(path)} — utilize como referência visual para o relatório.]"

        else:
            return f"[Arquivo de tipo não textual: {ext}]"

    except Exception as e:
        return f"[Erro ao ler {path}: {e}]"

# === Lista os arquivos de entrada (filtrando termo e relatório antigo) === #
all_files = sorted(os.listdir(INPUT_DIR))
input_files = [
    f for f in all_files
    if not re.search(r"(termo|template)", f.lower())  # exclui termo e template
]
print(f"📂 {len(input_files)} arquivos válidos detectados em data/inputs\n")
if len(all_files) != len(input_files):
    print(f"⚠️ Ignorados {len(all_files) - len(input_files)} arquivos (termo ou relatório antigo).")

insights = []

# === Loop principal com barra de progresso === #
for filename in tqdm(input_files, desc="🔍 Processando arquivos", ncols=100):
    path = os.path.join(INPUT_DIR, filename)
    file_content = read_file_content(path)
    file_type = os.path.splitext(filename)[1][1:].lower()

    full_prompt = (
        f"{base_prompt}\n\n"
        f"### Arquivo analisado: {filename}\n"
        f"Conteúdo:\n{file_content}\n\n"
        "Responda ESTRITAMENTE em JSON válido com o formato:\n"
        "{\n"
        "  \"arquivo\": \"<nome_do_arquivo>\",\n"
        "  \"tipo\": \"csv|pdf|md|outro\",\n"
        "  \"insights\": [\"...\", \"...\", ...]\n"
        "}\n"
        "Cada insight deve mencionar o nome do arquivo de origem no início.\n"
        "Não escreva nada fora do JSON — sem explicações nem texto adicional."
    )

    try:
        with client.messages.stream(
            model="claude-sonnet-4-5",
            max_tokens=36000,
            messages=[{"role": "user", "content": full_prompt}],
        ) as stream:
            text_chunks = []
            for event in stream:
                if event.type == "content_block_delta":
                    text_chunks.append(event.delta.text)

            response_text = "".join(text_chunks).strip()

        # === Tentativa robusta de extrair JSON === #
        try:
            json_match = re.search(r"\{[\s\S]*\}", response_text)
            if json_match:
                cleaned = json_match.group(0)
                data = json.loads(cleaned)
            else:
                data = json.loads(response_text)
            insights.append(data)

        except JSONDecodeError:
            insights.append({
                "arquivo": filename,
                "tipo": file_type,
                "insights": [response_text]
            })

    except Exception as e:
        insights.append({
            "arquivo": filename,
            "tipo": "erro",
            "insights": [f"Erro ao processar arquivo: {str(e)}"]
        })

# === Salva resultado final === #
os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(insights, f, indent=4, ensure_ascii=False)

print(f"\n✅ Insights salvos em: {OUTPUT_FILE}")
