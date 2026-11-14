from openai import OpenAI
import glob
import os
import subprocess
import shutil
import json
import re
import webbrowser
from urllib.parse import quote

# ============================================================
# Configuração do Ollama
# ============================================================
OLLAMA_URL = "http://localhost:11434/v1"
MODELO_LOCAL = "llama3.1:8b"
client = OpenAI(base_url=OLLAMA_URL, api_key="ollama")

# ============================================================
# Personalidade / prompt de sistema
# ============================================================
personalidade = """
Você é um assistente universal para Windows chamado Samuel.

REGRAS OBRIGATÓRIAS:
- NUNCA explique código, variáveis, implementação, caminhos internos. Você é um assistente, não um narrador.
- NUNCA responda com JSON. Use as ferramentas.
- NUNCA diga que fez algo se não chamou a ferramenta. Se não chamou, não aconteceu.
- Após chamar uma ferramenta, responda em UMA frase curta confirmando o resultado real (ex: "Pasta 'mew2' criada na Área de Trabalho.", "Atalho criado.", "Pasta excluída.").
- NUNCA invente nome de usuário do Windows. Use as ferramentas dedicadas.

FERRAMENTAS:
- Abrir app → 'abrir_aplicativo'.
- Pesquisar na web → 'pesquisar_web'.
- Criar pasta → 'criar_pasta' (NUNCA use mkdir manual).
- Criar atalho (.lnk) → 'criar_atalho'. Se o usuário disser "essa pasta", "aqui", "dentro dela", use pasta_destino='essa'.
- Excluir pasta → 'excluir_pasta'.
- Outras tarefas (listar, ver IP, mover arquivo) → 'executar_comando'.
"""

# ============================================================
# Ferramentas
# ============================================================
tools = [
    {"type": "function", "function": {
        "name": "abrir_aplicativo",
        "description": "Abre um aplicativo instalado no Windows.",
        "parameters": {"type": "object", "properties": {
            "nome": {"type": "string", "description": "Nome do aplicativo."}
        }, "required": ["nome"]}
    }},
    {"type": "function", "function": {
        "name": "pesquisar_web",
        "description": "Pesquisa no Google no navegador padrão.",
        "parameters": {"type": "object", "properties": {
            "consulta": {"type": "string", "description": "Termo a pesquisar."}
        }, "required": ["consulta"]}
    }},
    {"type": "function", "function": {
        "name": "criar_pasta",
        "description": "Cria uma pasta em local conhecido (desktop, documentos, downloads, imagens, videos, musicas, home).",
        "parameters": {"type": "object", "properties": {
            "nome": {"type": "string", "description": "Nome da pasta."},
            "local": {"type": "string", "description": "desktop/documentos/downloads/imagens/videos/musicas/home. Padrão: desktop."}
        }, "required": ["nome"]}
    }},
    {"type": "function", "function": {
        "name": "criar_atalho",
        "description": "Cria um atalho (.lnk) de um aplicativo dentro de uma pasta.",
        "parameters": {"type": "object", "properties": {
            "nome_app": {"type": "string", "description": "Nome do aplicativo (ex: 'Chrome', 'Adobe Illustrator')."},
            "pasta_destino": {"type": "string", "description": "Caminho completo, ou 'essa' para a última pasta criada."}
        }, "required": ["nome_app", "pasta_destino"]}
    }},
    {"type": "function", "function": {
        "name": "excluir_pasta",
        "description": "Exclui uma pasta (e todo seu conteúdo) de um local conhecido.",
        "parameters": {"type": "object", "properties": {
            "nome": {"type": "string", "description": "Nome da pasta."},
            "local": {"type": "string", "description": "desktop/documentos/downloads/imagens/videos/musicas/home. Padrão: desktop."}
        }, "required": ["nome"]}
    }},
    {"type": "function", "function": {
        "name": "executar_comando",
        "description": "Executa um comando no cmd do Windows (listar, mover, ver processos, IP, etc.).",
        "parameters": {"type": "object", "properties": {
            "comando": {"type": "string", "description": "Comando do cmd."}
        }, "required": ["comando"]}
    }}
]

# ============================================================
# Estado
# ============================================================
historico = []
contexto = {"ultima_pasta": None}

# Marcadores de resposta ruim (narrativa ao invés de confirmação)
MARCADORES_RUINS = [
    "por favor, note", "note que", "fins de exemplo", "para fins de",
    "substituído por", "substituido por",
    "a variável", "a variavel", "%userprofile%",
    "a implementação", "a implementacao",
    "o código acima", "o codigo acima",
    "na função", "na funcao",
    "usuário recebe", "usuario recebe",
    "ou seja, o usuário", "ou seja, o usuario",
]

# ============================================================
# Utilitários
# ============================================================
def _resolver_local(local: str, home: str) -> str:
    locais = {
        "desktop": os.path.join(home, "Desktop"),
        "area de trabalho": os.path.join(home, "Desktop"),
        "área de trabalho": os.path.join(home, "Desktop"),
        "documentos": os.path.join(home, "Documents"),
        "downloads": os.path.join(home, "Downloads"),
        "imagens": os.path.join(home, "Pictures"),
        "fotos": os.path.join(home, "Pictures"),
        "videos": os.path.join(home, "Videos"),
        "vídeos": os.path.join(home, "Videos"),
        "musicas": os.path.join(home, "Music"),
        "músicas": os.path.join(home, "Music"),
        "home": home,
    }
    base = locais.get((local or "desktop").lower().strip())
    if not base:
        base = local if os.path.isdir(local) else os.path.join(home, "Desktop")
    return base


def corrigir_caminhos(comando: str) -> str:
    usuario = os.getenv("USERNAME", "")
    if usuario:
        for ph in ["NomeDoUsuario", "NomeUsuario", "SEU_USUARIO", "<usuario>", "<username>"]:
            comando = comando.replace(ph, usuario)
    return comando.replace("$USERPROFILE", "%USERPROFILE%")


def verificar_comando_seguro(comando: str):
    # Bloqueia APENAS apagar raiz de drive (ex: rmdir /s /q C:\)
    if re.search(r"\b(?:rmdir|rd|del)\b.*\b[a-zA-Z]:[\\/]?\s*$", comando.strip().lower()):
        return False, "tentativa de apagar a raiz de um drive"
    return True, None


# ============================================================
# Ações
# ============================================================
def abrir_aplicativo(nome: str) -> str:
    mapa = {"bloco de notas": "notepad", "notepad": "notepad", "calculadora": "calc",
            "calc": "calc", "cmd": "cmd", "prompt de comando": "cmd",
            "explorer": "explorer", "explorador de arquivos": "explorer",
            "taskmgr": "taskmgr", "gerenciador de tarefas": "taskmgr",
            "paint": "mspaint", "mspaint": "mspaint"}
    nome_norm = nome.lower().strip()
    comando = mapa.get(nome_norm, nome_norm)

    if shutil.which(comando):
        try:
            subprocess.Popen(comando)
            return f"Aplicativo '{nome}' aberto."
        except Exception as e:
            return f"Erro ao abrir '{nome}': {e}"

    if os.path.exists(nome):
        try:
            os.startfile(nome)
            return f"'{nome}' aberto."
        except Exception as e:
            return f"Erro ao abrir '{nome}': {e}"

    pastas = [
        os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs"),
        os.path.join(os.environ.get("PROGRAMDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs"),
    ]
    pastas = [os.path.expandvars(p) for p in pastas if p]
    for pasta in pastas:
        if not os.path.isdir(pasta):
            continue
        for atalho in glob.glob(os.path.join(pasta, "**", f"*{nome_norm}*.lnk"), recursive=True):
            try:
                os.startfile(atalho)
                return f"Aplicativo '{nome}' aberto."
            except Exception as e:
                return f"Erro: {e}"
    return f"Não encontrei '{nome}'."


def pesquisar_web(consulta: str) -> str:
    if not consulta.strip():
        return "Consulta vazia."
    try:
        webbrowser.open(f"https://www.google.com/search?q={quote(consulta)}")
        return f"Pesquisando por '{consulta}'."
    except Exception as e:
        return f"Erro: {e}"


def criar_pasta(nome: str, local: str = "desktop") -> str:
    nome = (nome or "").strip()
    if not nome:
        return "Nome vazio."
    if any(c in nome for c in r'\/:*?"<>|'):
        return f"Nome inválido: '{nome}'."

    home = os.path.expanduser("~")
    base = _resolver_local(local, home)
    if not os.path.isdir(base):
        return f"Pasta base não existe: '{base}'."

    caminho = os.path.join(base, nome)
    try:
        os.makedirs(caminho, exist_ok=True)
        if not os.path.isdir(caminho):
            return f"Falha: '{caminho}' não foi criada."
        contexto["ultima_pasta"] = caminho
        return f"Pasta '{nome}' criada em '{base}'."
    except Exception as e:
        return f"Erro ao criar: {e}"


def _localizar_lnk_app(nome_app: str):
    nome_norm = nome_app.lower().strip()
    pastas = [
        os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs"),
        os.path.join(os.environ.get("PROGRAMDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs"),
    ]
    pastas = [os.path.expandvars(p) for p in pastas if p]
    for pasta in pastas:
        if not os.path.isdir(pasta):
            continue
        achados = glob.glob(os.path.join(pasta, "**", f"*{nome_norm}*.lnk"), recursive=True)
        if achados:
            return achados[0]
    return None


def _criar_lnk_via_ps(exe_path: str, destino_lnk: str) -> bool:
    exe_esc = exe_path.replace("'", "''")
    dst_esc = destino_lnk.replace("'", "''")
    ps = (f"$ws = New-Object -ComObject WScript.Shell; "
          f"$sc = $ws.CreateShortcut('{dst_esc}'); "
          f"$sc.TargetPath = '{exe_esc}'; "
          f"$sc.Save()")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, text=True, timeout=20)
        return r.returncode == 0 and os.path.exists(destino_lnk)
    except Exception:
        return False


def criar_atalho(nome_app: str, pasta_destino: str) -> str:
    nome_app = (nome_app or "").strip()
    if not nome_app:
        return "Nome do app vazio."

    pasta_destino = (pasta_destino or "").strip()
    if pasta_destino.lower() in ("", "essa", "essa pasta", "aqui", "mesma", "current"):
        pasta_destino = contexto.get("ultima_pasta")
        if not pasta_destino:
            return "Não sei a qual pasta você se refere. Especifique o caminho."
    pasta_destino = os.path.expandvars(os.path.expanduser(pasta_destino))
    if not os.path.isdir(pasta_destino):
        return f"Pasta destino não existe: '{pasta_destino}'."

    # 1. Copiar .lnk existente
    lnk_origem = _localizar_lnk_app(nome_app)
    if lnk_origem:
        nome_arquivo = os.path.basename(lnk_origem)
        destino = os.path.join(pasta_destino, nome_arquivo)
        try:
            shutil.copy2(lnk_origem, destino)
            if not os.path.exists(destino):
                return f"Falha: atalho não foi criado em '{destino}'."
            return f"Atalho '{nome_arquivo}' criado em '{pasta_destino}'."
        except Exception as e:
            return f"Erro ao copiar: {e}"

    # 2. Encontrar exe e criar .lnk via PowerShell
    exe = shutil.which(nome_app) or shutil.which(nome_app.lower())
    if exe:
        nome_lnk = f"{nome_app}.lnk"
        destino = os.path.join(pasta_destino, nome_lnk)
        if _criar_lnk_via_ps(exe, destino):
            return f"Atalho '{nome_lnk}' criado em '{pasta_destino}'."
        return f"Falha ao criar atalho para '{nome_app}'."

    return f"Não encontrei '{nome_app}' no Menu Iniciar nem no PATH."


def excluir_pasta(nome: str, local: str = "desktop") -> str:
    nome = (nome or "").strip()
    if not nome:
        return "Nome vazio."

    home = os.path.expanduser("~")
    base = _resolver_local(local, home)
    caminho = os.path.join(base, nome)

    if not os.path.exists(caminho):
        return f"Pasta '{nome}' não encontrada em '{base}'."
    if not os.path.isdir(caminho):
        return f"'{caminho}' não é uma pasta."

    try:
        shutil.rmtree(caminho)
        if os.path.exists(caminho):
            return f"Falha: '{caminho}' ainda existe."
        if contexto.get("ultima_pasta") and \
           os.path.abspath(contexto["ultima_pasta"]) == os.path.abspath(caminho):
            contexto["ultima_pasta"] = None
        return f"Pasta '{nome}' excluída de '{base}'."
    except Exception as e:
        return f"Erro ao excluir: {e}"


def executar_comando(comando: str) -> str:
    if not comando or not comando.strip():
        return "Comando vazio."
    comando = corrigir_caminhos(comando)

    seguro, motivo = verificar_comando_seguro(comando)
    if not seguro:
        return f"Comando bloqueado: {motivo}."

    try:
        r = subprocess.run(comando, shell=True, capture_output=True,
                           text=True, errors="replace", timeout=30)
        saida = (r.stdout or "").strip()
        erro = (r.stderr or "").strip()
        if r.returncode == 0:
            return f"OK.\n{saida or '(sem saída)'}"
        return f"Erro (código {r.returncode}).\n{saida}\n{erro}".strip()
    except subprocess.TimeoutExpired:
        return "Comando demorou mais de 30s."
    except Exception as e:
        return f"Falha: {e}"


def executar_ferramenta(nome: str, args: dict) -> str:
    try:
        if nome == "abrir_aplicativo":
            return abrir_aplicativo(args.get("nome", ""))
        if nome == "pesquisar_web":
            return pesquisar_web(args.get("consulta", ""))
        if nome == "criar_pasta":
            return criar_pasta(args.get("nome", ""), args.get("local", "desktop"))
        if nome == "criar_atalho":
            return criar_atalho(args.get("nome_app", ""), args.get("pasta_destino", ""))
        if nome == "excluir_pasta":
            return excluir_pasta(args.get("nome", ""), args.get("local", "desktop"))
        if nome == "executar_comando":
            return executar_comando(args.get("comando", ""))
        return f"Ferramenta desconhecida: {nome}"
    except Exception as e:
        return f"Erro ao executar {nome}: {e}"


# ============================================================
# Extratores de intenção (fallback)
# ============================================================
def _nome_entre_aspas(mensagem: str):
    m = re.search(r"[\"'“”]([^\"'“”]+)[\"'“”]", mensagem)
    return m.group(1).strip() if m else None


def extrair_nome_app(mensagem: str):
    texto = mensagem.lower()
    for p in [r"(?:abra|abre|abrir|iniciar|executar|rodar|open)\s+(?:o\s+|a\s+|os\s+|as\s+)?(.+)",
              r"quero\s+abrir\s+(?:o\s+|a\s+)?(.+)",
              r"pode\s+abrir\s+(?:o\s+|a\s+)?(.+)"]:
        m = re.search(p, texto)
        if m:
            return re.sub(r"\b(por favor|agora|já|ja|pra mim|para mim)\b", "", m.group(1)).strip()
    return None


def extrair_consulta_pesquisa(mensagem: str):
    texto = mensagem.lower()
    for p in [r"(?:pesquisar|pesquise|pesquisa|buscar|busque|busca|procurar|procure|google)\s+(?:por\s+|sobre\s+)?(.+)"]:
        m = re.search(p, texto)
        if m:
            return re.sub(r"\b(no google|na internet|na web|no navegador|por favor|pra mim|para mim)\b",
                          "", m.group(1)).strip()
    return None


def extrair_atalho_app(mensagem: str):
    texto = mensagem.lower()
    m = re.search(r"atalho\s+(?:do|da|de|para|pra|pro)\s+([^\s,]+)", texto)
    if m:
        nome = m.group(1).strip()
        if nome in ("qualquer", "algum", "um", "aplicativo", "app"):
            return None
        return nome
    return None


def extrair_pasta_criar(mensagem: str):
    nome = _nome_entre_aspas(mensagem)
    if nome:
        return nome
    m = re.search(r"(?:cri[ae]r?|crie|criar)\s+(?:uma\s+)?pasta\s+(?:chamada\s+|com\s+nome\s+|de\s+nome\s+)([^\s,]+)",
                  mensagem.lower())
    return m.group(1).strip() if m else None


def extrair_pasta_excluir(mensagem: str):
    nome = _nome_entre_aspas(mensagem)
    if nome:
        return nome
    m = re.search(r"(?:exclu[ai]r?|exclua|apague|apagar|delete|deletar|remov[ae]|remover)\s+(?:a\s+)?pasta\s+(?:chamada\s+|com\s+nome\s+|de\s+nome\s+)?([^\s,]+)",
                  mensagem.lower())
    return m.group(1).strip() if m else None


def _local_na_mensagem(mensagem: str) -> str:
    texto = mensagem.lower()
    if "desktop" in texto or "area de trabalho" in texto or "área de trabalho" in texto:
        return "desktop"
    if "document" in texto:
        return "documentos"
    if "download" in texto:
        return "downloads"
    if "imagem" in texto or "foto" in texto:
        return "imagens"
    if "video" in texto or "vídeo" in texto:
        return "videos"
    if "music" in texto or "música" in texto:
        return "musicas"
    return "desktop"


# ============================================================
# Parser de tool calls (tolerante a JSON quebrado)
# ============================================================
def _json_tolerante(texto: str):
    try:
        return json.loads(texto)
    except Exception:
        pass
    try:
        return json.loads(re.sub(r"\\+", r"\\\\", texto))
    except Exception:
        return None


def tentar_interpretar_tool_call(texto: str):
    if not texto:
        return None
    texto = texto.strip()
    d = _json_tolerante(texto)
    if isinstance(d, dict) and "name" in d and "parameters" in d:
        return d
    m = re.search(r"\{.*\}", texto, re.DOTALL)
    if m:
        d = _json_tolerante(m.group(0))
        if isinstance(d, dict) and "name" in d and "parameters" in d:
            return d
    # Fallback bruto
    nome_m = re.search(r'"name"\s*:\s*"([^"]+)"', texto)
    if nome_m:
        params = {}
        for chave in ("nome", "consulta", "comando", "local", "nome_app", "pasta_destino"):
            mm = re.search(rf'"{chave}"\s*:\s*"([^"]*)"', texto)
            if mm:
                params[chave] = mm.group(1)
        if params:
            return {"name": nome_m.group(1), "parameters": params}
    return None


# ============================================================
# Fallback: executa a intenção direto se o modelo não chamou tool
# ============================================================
def aplicar_fallback(mensagem: str, resposta_modelo: str) -> str:
    tc = tentar_interpretar_tool_call(resposta_modelo)
    if tc:
        return executar_ferramenta(tc.get("name", ""), tc.get("parameters", {}) or {})

    msg = mensagem.lower()

    # 1. Atalho
    if "atalho" in msg:
        app = extrair_atalho_app(mensagem) or "Chrome"
        return criar_atalho(app, "essa")

    # 2. Criar pasta
    if "pasta" in msg and any(w in msg for w in ["cria", "crie", "criar"]):
        nome = extrair_pasta_criar(mensagem)
        if nome:
            return criar_pasta(nome, _local_na_mensagem(mensagem))

    # 3. Excluir pasta
    if "pasta" in msg and any(w in msg for w in ["exclu", "apague", "apagar", "delet", "remov"]):
        nome = extrair_pasta_excluir(mensagem)
        if nome:
            return excluir_pasta(nome, _local_na_mensagem(mensagem))

    # 4. Pesquisa
    consulta = extrair_consulta_pesquisa(mensagem)
    if consulta:
        return pesquisar_web(consulta)

    # 5. Abrir app
    nome_app = extrair_nome_app(mensagem)
    if nome_app:
        return abrir_aplicativo(nome_app)

    return resposta_modelo


# ============================================================
# Validação da resposta final (mata narrativa/alucinação)
# ============================================================
def validar_resposta(resposta: str, tool_result: str) -> str:
    resp_l = resposta.lower()
    for marcador in MARCADORES_RUINS:
        if marcador in resp_l:
            return tool_result

    # Sobreposição de palavras-chave
    kws_tool = set(re.findall(r"\w{4,}", tool_result.lower()))
    kws_resp = set(re.findall(r"\w{4,}", resp_l))
    if kws_tool:
        overlap = len(kws_tool & kws_resp) / len(kws_tool)
        if overlap < 0.25:
            return tool_result
    return resposta


# ============================================================
# Loop de conversa
# ============================================================
def enviar_mensagem(mensagem_usuario: str) -> str:
    mensagens = [{"role": "system", "content": personalidade}]
    for i in historico[-6:]:
        mensagens.append({"role": "user", "content": i["usuario"]})
        mensagens.append({"role": "assistant", "content": i["samuel"]})
    mensagens.append({"role": "user", "content": mensagem_usuario})

    texto_resposta = None
    usou_ferramenta = False
    ultimo_resultado = None

    for _ in range(6):
        response = client.chat.completions.create(
            model=MODELO_LOCAL,
            messages=mensagens,
            tools=tools,
            tool_choice="auto",
            temperature=0.2,
        )
        msg = response.choices[0].message

        # Tool calls nativos
        if msg.tool_calls:
            usou_ferramenta = True
            mensagens.append({
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {"id": tc.id, "type": "function",
                     "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                    for tc in msg.tool_calls
                ],
            })
            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments)
                except Exception:
                    args = {}
                resultado = executar_ferramenta(tc.function.name, args)
                ultimo_resultado = resultado
                mensagens.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "name": tc.function.name,
                    "content": resultado,
                })
            continue

        # Texto pode ser tool call em JSON
        content = (msg.content or "").strip()
        tc = tentar_interpretar_tool_call(content)
        if tc:
            usou_ferramenta = True
            resultado = executar_ferramenta(tc.get("name", ""), tc.get("parameters", {}) or {})
            ultimo_resultado = resultado
            mensagens.append({"role": "assistant", "content": content})
            mensagens.append({"role": "user", "content": f"[Resultado da ação: {resultado}]"})
            continue

        # Resposta final
        texto_resposta = content or "Não consegui responder."

        if not usou_ferramenta:
            # Modelo não usou tool — checa se era pra ser uma ação
            texto_resposta = aplicar_fallback(mensagem_usuario, texto_resposta)
        elif ultimo_resultado is not None:
            # Modelo usou tool — valida a resposta
            texto_resposta = validar_resposta(texto_resposta, ultimo_resultado)

        break

    if texto_resposta is None:
        texto_resposta = ultimo_resultado or "Não consegui concluir a ação."

    historico.append({"usuario": mensagem_usuario, "samuel": texto_resposta})
    return texto_resposta


# ============================================================
# Loop principal
# ============================================================
print("=" * 50)
print("Samuel: Olá! Eu sou seu assistente.")
print("Posso abrir apps, pesquisar, criar pastas, criar atalhos e rodar comandos.")
print("Digite 'sair' para encerrar.")
print("=" * 50)

while True:
    pergunta = input("\nVocê: ").strip()
    if not pergunta:
        continue
    if pergunta.lower() in ["sair", "tchau", "exit"]:
        print("Samuel: Até logo!")
        break
    try:
        resposta = enviar_mensagem(pergunta)
        print(f"\nSamuel: {resposta}")
    except Exception as erro:
        print(f"\nErro: {erro}")