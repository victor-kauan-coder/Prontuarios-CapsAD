import sys, os, sqlite3, threading, hashlib, secrets, json, time, webbrowser, logging, platform, socket

# ── Suprime stdout/stderr no modo .exe ──────────────────────────────
class _Null:
    def write(self,*a): pass
    def flush(self): pass
    def isatty(self): return False

if sys.stdout is None: sys.stdout = _Null()
if sys.stderr is None: sys.stderr = _Null()

from flask import (Flask, request, jsonify, send_file,
                   send_from_directory, session, redirect, url_for)
from functools import wraps

logging.getLogger("werkzeug").setLevel(logging.ERROR)

# ── Caminhos ─────────────────────────────────────────────────────────
if getattr(sys, "frozen", False):
    RESOURCES_DIR = sys._MEIPASS
    DATA_DIR      = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "CAPS_AD")
    EXE_DIR       = os.path.dirname(sys.executable)   # pasta onde está o .exe
else:
    RESOURCES_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR      = RESOURCES_DIR
    EXE_DIR       = RESOURCES_DIR

os.makedirs(DATA_DIR, exist_ok=True)

DB_FILE       = os.path.join(DATA_DIR,      "banco_dados.db")
SECRET_FILE   = os.path.join(DATA_DIR,      ".secret_key")
GDRIVE_FILE   = os.path.join(DATA_DIR,      "gdrive_config.json")
INDEX_FILE    = os.path.join(RESOURCES_DIR, "index.html")
LOGIN_FILE    = os.path.join(RESOURCES_DIR, "login.html")
STATIC_DIR    = os.path.join(RESOURCES_DIR, "static")

# ── Chave secreta persistente ─────────────────────────────────────────
if os.path.exists(SECRET_FILE):
    SECRET_KEY = open(SECRET_FILE, "r").read().strip()
else:
    SECRET_KEY = secrets.token_hex(32)
    with open(SECRET_FILE, "w") as f:
        f.write(SECRET_KEY)

KILL_TOKEN = secrets.token_hex(32)

app = Flask(__name__, static_folder=STATIC_DIR)
app.secret_key = SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["PERMANENT_SESSION_LIFETIME"] = 28800

_tentativas = {}
MAX_TENTATIVAS = 5
BLOQUEIO_SEGUNDOS = 300


def _hash_senha(senha: str, salt: str) -> str:
    dk = hashlib.pbkdf2_hmac("sha256", senha.encode(), salt.encode(), 260000)
    return dk.hex()

def _ip_bloqueado(ip: str) -> bool:
    d = _tentativas.get(ip, {})
    return d.get("bloqueado_ate", 0) > time.time()

def _registrar_falha(ip: str):
    d = _tentativas.setdefault(ip, {"tentativas": 0, "bloqueado_ate": 0})
    d["tentativas"] += 1
    if d["tentativas"] >= MAX_TENTATIVAS:
        d["bloqueado_ate"] = time.time() + BLOQUEIO_SEGUNDOS
        d["tentativas"] = 0

def _limpar_falhas(ip: str):
    _tentativas.pop(ip, None)


# ── Banco de dados ────────────────────────────────────────────────────
def init_db():
    conn = sqlite3.connect(DB_FILE)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fichas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cpf TEXT, nome TEXT, status TEXT, dados TEXT
        )""")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT UNIQUE NOT NULL,
            salt    TEXT NOT NULL,
            senha_h TEXT NOT NULL,
            perfil  TEXT DEFAULT 'operador',
            ativo   INTEGER DEFAULT 1
        )""")
    conn.commit()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM usuarios")
    if cur.fetchone()[0] == 0:
        salt = secrets.token_hex(16)
        h    = _hash_senha("admin123", salt)
        conn.execute(
            "INSERT INTO usuarios (usuario,salt,senha_h,perfil) VALUES (?,?,?,?)",
            ("admin", salt, h, "admin")
        )
        conn.commit()
    conn.close()


def ler_dados():
    conn   = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT dados,id,status FROM fichas")
    fichas = []
    for dj, rid, st in cursor.fetchall():
        if st == "excluido": continue
        try:
            f = json.loads(dj)
            if f.get("excluido"): continue
            f["id_banco"] = rid
            fichas.append(f)
        except Exception: pass
    conn.close()
    return fichas


init_db()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("usuario_id"):
            if request.path.startswith("/api/"):
                return jsonify({"erro": "Não autenticado"}), 401
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated


# ── Rotas públicas ────────────────────────────────────────────────────
@app.route("/login", methods=["GET"])
def login_page():
    if session.get("usuario_id"):
        return redirect("/")
    return send_file(LOGIN_FILE)


@app.route("/api/login", methods=["POST"])
def api_login():
    ip = request.remote_addr or "unknown"
    if _ip_bloqueado(ip):
        restante = int(_tentativas[ip]["bloqueado_ate"] - time.time())
        return jsonify({"erro": f"Muitas tentativas. Aguarde {restante}s."}), 429
    dados   = request.get_json(silent=True) or {}
    usuario = str(dados.get("usuario", "")).strip()[:50]
    senha   = str(dados.get("senha",   ""))[:200]
    if not usuario or not senha:
        return jsonify({"erro": "Preencha usuário e senha."}), 400
    conn = sqlite3.connect(DB_FILE)
    cur  = conn.cursor()
    cur.execute("SELECT id,salt,senha_h,perfil,ativo FROM usuarios WHERE usuario=?", (usuario,))
    row = cur.fetchone()
    conn.close()
    if not row:
        _registrar_falha(ip)
        return jsonify({"erro": "Usuário ou senha incorretos."}), 401
    uid, salt, senha_h, perfil, ativo = row
    if not ativo:
        return jsonify({"erro": "Usuário desativado. Fale com o administrador."}), 403
    if _hash_senha(senha, salt) != senha_h:
        _registrar_falha(ip)
        return jsonify({"erro": "Usuário ou senha incorretos."}), 401
    _limpar_falhas(ip)
    session.permanent = True
    session["usuario_id"]   = uid
    session["usuario_nome"] = usuario
    session["perfil"]       = perfil
    return jsonify({"status": "ok", "usuario": usuario, "perfil": perfil})


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"status": "ok"})


@app.route("/api/eu")
@login_required
def api_eu():
    return jsonify({"usuario": session.get("usuario_nome"), "perfil": session.get("perfil")})


@app.route("/")
@login_required
def index():
    with open(INDEX_FILE, "r", encoding="utf-8") as f:
        html = f.read()
    html = html.replace("__KILL_TOKEN__", KILL_TOKEN)
    from flask import Response
    return Response(html, mimetype="text/html")


@app.route("/static/<path:filename>")
def static_files(filename):
    return send_from_directory(STATIC_DIR, filename)


@app.route("/api/fichas", methods=["GET","POST","PATCH"])
@login_required
def gerenciar_fichas():
    if request.method == "GET":
        return jsonify(ler_dados())

    if request.method == "POST":
        dados = request.get_json(silent=True)
        if not dados or not isinstance(dados, dict):
            return jsonify({"erro": "Dados inválidos"}), 400
        conn = sqlite3.connect(DB_FILE)
        cur  = conn.cursor()
        cur.execute("INSERT INTO fichas (cpf,nome,status,dados) VALUES (?,?,?,?)", ("","","","{}"))
        nid = cur.lastrowid
        dados["id_banco"] = nid
        cur.execute("UPDATE fichas SET cpf=?,nome=?,status=?,dados=? WHERE id=?",
            (str(dados.get("cpf",""))[:20], str(dados.get("nome",""))[:200],
             str(dados.get("status","rascunho"))[:20],
             json.dumps(dados,ensure_ascii=False), nid))
        conn.commit(); conn.close()
        return jsonify({"status":"sucesso","id_banco":nid}), 201

    if request.method == "PATCH":
        m = request.get_json(silent=True)
        if not m or not isinstance(m, dict):
            return jsonify({"erro": "Dados inválidos"}), 400
        idb = m.get("id_banco")
        if not idb:
            return jsonify({"erro": "ID não informado"}), 400
        conn = sqlite3.connect(DB_FILE)
        cur  = conn.cursor()
        cur.execute("SELECT dados FROM fichas WHERE id=?", (idb,))
        row = cur.fetchone()
        if not row:
            conn.close()
            return jsonify({"erro": "Ficha não encontrada"}), 404
        atual = json.loads(row[0])
        for k,v in m.items():
            if k != "id_banco": atual[k] = v
        cur.execute("UPDATE fichas SET cpf=?,nome=?,status=?,dados=? WHERE id=?",
            (str(atual.get("cpf",""))[:20], str(atual.get("nome",""))[:200],
             str(atual.get("status","rascunho"))[:20],
             json.dumps(atual,ensure_ascii=False), idb))
        conn.commit(); conn.close()
        return jsonify({"status":"sucesso"})


@app.route("/api/usuarios", methods=["GET","POST","PATCH","DELETE"])
@login_required
def gerenciar_usuarios():
    if session.get("perfil") != "admin":
        return jsonify({"erro": "Sem permissão"}), 403
    conn = sqlite3.connect(DB_FILE)
    cur  = conn.cursor()

    if request.method == "GET":
        cur.execute("SELECT id,usuario,perfil,ativo FROM usuarios")
        lista = [{"id":r[0],"usuario":r[1],"perfil":r[2],"ativo":bool(r[3])} for r in cur.fetchall()]
        conn.close()
        return jsonify(lista)

    if request.method == "POST":
        d = request.get_json(silent=True) or {}
        u = str(d.get("usuario","")).strip()[:50]
        s = str(d.get("senha",""))[:200]
        p = str(d.get("perfil","operador"))[:20]
        if not u or not s:
            conn.close()
            return jsonify({"erro":"Usuário e senha são obrigatórios"}), 400
        cur.execute("SELECT id FROM usuarios WHERE usuario=?", (u,))
        if cur.fetchone():
            conn.close()
            return jsonify({"erro":"Usuário já existe"}), 409
        salt = secrets.token_hex(16)
        h    = _hash_senha(s, salt)
        cur.execute("INSERT INTO usuarios (usuario,salt,senha_h,perfil) VALUES (?,?,?,?)",(u,salt,h,p))
        conn.commit(); conn.close()
        return jsonify({"status":"sucesso"}), 201

    if request.method == "PATCH":
        d   = request.get_json(silent=True) or {}
        uid = d.get("id")
        if not uid:
            conn.close()
            return jsonify({"erro":"ID não informado"}), 400
        if uid == session.get("usuario_id") and d.get("ativo") is False:
            conn.close()
            return jsonify({"erro":"Não é possível desativar sua própria conta"}), 400
        if "senha" in d and d["senha"]:
            salt = secrets.token_hex(16)
            h    = _hash_senha(str(d["senha"])[:200], salt)
            cur.execute("UPDATE usuarios SET salt=?,senha_h=? WHERE id=?", (salt,h,uid))
        if "perfil" in d:
            cur.execute("UPDATE usuarios SET perfil=? WHERE id=?", (str(d["perfil"])[:20],uid))
        if "ativo" in d:
            cur.execute("UPDATE usuarios SET ativo=? WHERE id=?", (1 if d["ativo"] else 0, uid))
        conn.commit(); conn.close()
        return jsonify({"status":"sucesso"})

    if request.method == "DELETE":
        d   = request.get_json(silent=True) or {}
        uid = d.get("id")
        if uid == session.get("usuario_id"):
            conn.close()
            return jsonify({"erro":"Não é possível excluir sua própria conta"}), 400
        cur.execute("DELETE FROM usuarios WHERE id=?", (uid,))
        conn.commit(); conn.close()
        return jsonify({"status":"sucesso"})


@app.route("/api/alterar_senha", methods=["POST"])
@login_required
def alterar_senha():
    d     = request.get_json(silent=True) or {}
    atual = str(d.get("senha_atual",""))[:200]
    nova  = str(d.get("senha_nova",""))[:200]
    if not atual or not nova:
        return jsonify({"erro":"Preencha todos os campos"}), 400
    if len(nova) < 6:
        return jsonify({"erro":"A nova senha deve ter pelo menos 6 caracteres"}), 400
    conn = sqlite3.connect(DB_FILE)
    cur  = conn.cursor()
    cur.execute("SELECT salt,senha_h FROM usuarios WHERE id=?", (session["usuario_id"],))
    row = cur.fetchone()
    if not row or _hash_senha(atual, row[0]) != row[1]:
        conn.close()
        return jsonify({"erro":"Senha atual incorreta"}), 401
    salt = secrets.token_hex(16)
    h    = _hash_senha(nova, salt)
    cur.execute("UPDATE usuarios SET salt=?,senha_h=? WHERE id=?", (salt,h,session["usuario_id"]))
    conn.commit(); conn.close()
    return jsonify({"status":"sucesso"})


@app.route("/api/shutdown", methods=["POST"])
@login_required
def shutdown():
    ip_solicitante = request.remote_addr or ""
    if ip_solicitante != "127.0.0.1":
        return jsonify({
            "erro": "Apenas o computador servidor pode encerrar o sistema.",
            "dica": "Para encerrar, acesse o sistema diretamente nesta máquina."
        }), 403
    def _parar():
        time.sleep(0.4); os._exit(0)
    threading.Thread(target=_parar, daemon=True).start()
    return jsonify({"status":"encerrando"})


@app.route("/api/kill", methods=["POST"])
def kill():
    """Encerra o processo quando a aba do navegador é fechada.
    Usa um token secreto gerado em memória — sem precisar de sessão."""
    d = request.get_json(silent=True) or {}
    if d.get("token") != KILL_TOKEN:
        return jsonify({"erro": "token inválido"}), 403
    def _parar():
        time.sleep(0.6); os._exit(0)
    threading.Thread(target=_parar, daemon=True).start()
    return jsonify({"status": "encerrando"})


@app.route("/api/info")
@login_required
def api_info():
    ips = []
    try:
        for res in socket.getaddrinfo(socket.gethostname(), None):
            ip = res[4][0]
            if ":" not in ip and not ip.startswith("127.") and not ip.startswith("169."):
                if ip not in ips: ips.append(ip)
    except Exception: pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8",80)); ip2 = s.getsockname()[0]; s.close()
        if ip2 not in ips and not ip2.startswith("127."): ips.insert(0, ip2)
    except Exception: pass
    if not ips: ips = ["127.0.0.1"]
    return jsonify({
        "ips": ips, "porta": 5000,
        "hostname": socket.gethostname(),
        "sistema": platform.system()+" "+platform.release(),
        "python": platform.python_version(),
        "dados_dir": DATA_DIR,
    })


# ══════════════════════════════════════════════════════════════════════
# GOOGLE DRIVE — Documentos Digitalizados
# ══════════════════════════════════════════════════════════════════════
#
# Usa OAuth 2.0 com sua conta Google pessoal — sem Service Account,
# sem Shared Drive. O upload vai direto para o Meu Drive da sua conta,
# consumindo sua cota normal (15 GB).
#
# CONFIGURAÇÃO (uma única vez, pelo admin):
#   1. Google Cloud Console → Criar projeto → Ativar "Google Drive API"
#   2. Credenciais → Criar credencial → ID do cliente OAuth 2.0
#      Tipo: "App para computador" (Desktop app)
#   3. Baixar o JSON → salvar como oauth_client.json em DATA_DIR
#   4. Instalar: pip install google-api-python-client google-auth-oauthlib
#   5. No sistema: Configurações → Drive → colar Folder ID → "Autorizar"
#      O navegador abrirá para você fazer login com sua conta Google.
#      Após autorizar, o token é salvo e o upload passa a funcionar.
#
# Arquivos usados:
#   oauth_client.json  — credencial OAuth (baixada do Google Cloud)
#   oauth_token.json   — token de acesso salvo após autorização
#   gdrive_config.json — folder_id e folder_nome configurados no sistema
# ══════════════════════════════════════════════════════════════════════

OAUTH_SCOPES      = ["https://www.googleapis.com/auth/drive.file"]

# Procura oauth_client.json ao lado do .exe primeiro (mais fácil para o usuário),
# depois em DATA_DIR (%AppData%\CAPS_AD) como fallback.
_client_exe  = os.path.join(EXE_DIR,  "oauth_client.json")
_client_data = os.path.join(DATA_DIR, "oauth_client.json")
OAUTH_CLIENT_FILE = _client_exe if os.path.exists(_client_exe) else _client_data
OAUTH_TOKEN_FILE  = os.path.join(DATA_DIR, "oauth_token.json")

# ── Pasta do Drive — altere aqui para mudar o destino ─────────────────
# Substitua o valor abaixo pelo ID da sua pasta do Google Drive.
# ID = parte final da URL: drive.google.com/drive/folders/<ID_AQUI>
DRIVE_FOLDER_ID   = "1OsNc6cWQzONCgJ5hDsE57g1khrPSav0L"          # ex: "1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs"
DRIVE_FOLDER_NOME = "Prontuários CAPS AD"

# Estado temporário do fluxo OAuth (na memória, não precisa persistir)
_oauth_state = {}   # { "state": str, "flow": Flow }


def _ler_gdrive_config():
    """Retorna sempre o folder_id e nome definidos no código-fonte."""
    # Lê do arquivo apenas para compatibilidade — mas os valores fixos
    # (DRIVE_FOLDER_ID / DRIVE_FOLDER_NOME) têm prioridade.
    saved = {}
    if os.path.exists(GDRIVE_FILE):
        try:
            with open(GDRIVE_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
        except Exception:
            pass
    folder_id   = DRIVE_FOLDER_ID   or saved.get("folder_id",   "")
    folder_nome = DRIVE_FOLDER_NOME  or saved.get("folder_nome", "Prontuários CAPS AD")
    return {"folder_id": folder_id, "folder_nome": folder_nome}


def _salvar_gdrive_config(cfg: dict):
    with open(GDRIVE_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def _get_drive_service():
    """Retorna um objeto googleapiclient.discovery service autenticado via OAuth."""
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request as GRequest
    from googleapiclient.discovery import build

    if not os.path.exists(OAUTH_TOKEN_FILE):
        return None, "não_autorizado"

    creds = Credentials.from_authorized_user_file(OAUTH_TOKEN_FILE, OAUTH_SCOPES)

    # Renova o token automaticamente se expirado
    if creds.expired and creds.refresh_token:
        try:
            creds.refresh(GRequest())
            with open(OAUTH_TOKEN_FILE, "w") as f:
                f.write(creds.to_json())
        except Exception as ex:
            return None, f"token_expirado: {ex}"

    if not creds.valid:
        return None, "token_inválido"

    return build("drive", "v3", credentials=creds), None


# ── Config: GET status / POST salvar folder_id ────────────────────────
@app.route("/api/drive/config", methods=["GET", "POST"])
@login_required
def drive_config():
    if request.method == "GET":
        cfg = _ler_gdrive_config()
        tem_client  = os.path.exists(OAUTH_CLIENT_FILE)
        tem_token   = os.path.exists(OAUTH_TOKEN_FILE)
        autorizado  = False
        conta_email = ""

        if tem_token:
            try:
                tok = json.load(open(OAUTH_TOKEN_FILE))
                id_tok = tok.get("id_token", "")
                if id_tok:
                    import base64
                    parts = id_tok.split(".")
                    if len(parts) >= 2:
                        pad = parts[1] + "=" * (4 - len(parts[1]) % 4)
                        payload = json.loads(base64.urlsafe_b64decode(pad))
                        conta_email = payload.get("email", "")
                autorizado = True
            except Exception:
                autorizado = False

        return jsonify({
            "configurado":  bool(cfg.get("folder_id")),
            "folder_id":    cfg.get("folder_id", ""),
            "folder_nome":  cfg.get("folder_nome", DRIVE_FOLDER_NOME),
            "tem_client":   tem_client,
            "autorizado":   autorizado,
            "conta_email":  conta_email,
        })

    # POST — salvar folder_id (quando DRIVE_FOLDER_ID está vazio no código)
    if session.get("perfil") != "admin":
        return jsonify({"erro": "Apenas administradores podem configurar o Drive."}), 403

    d         = request.get_json(silent=True) or {}
    folder_id = str(d.get("folder_id", "")).strip()

    if not folder_id:
        return jsonify({"erro": "folder_id é obrigatório."}), 400

    # Salva só o folder_id; nome fica sempre o definido no código
    _salvar_gdrive_config({"folder_id": folder_id, "folder_nome": DRIVE_FOLDER_NOME})
    return jsonify({"status": "sucesso"})


# ── OAuth: iniciar fluxo de autorização ───────────────────────────────
@app.route("/api/drive/autorizar")
@login_required
def drive_autorizar():
    """Inicia o fluxo OAuth. Retorna a URL para o admin abrir no navegador."""
    if session.get("perfil") != "admin":
        return jsonify({"erro": "Apenas administradores podem autorizar."}), 403

    if not os.path.exists(OAUTH_CLIENT_FILE):
        return jsonify({
            "erro": "Arquivo oauth_client.json não encontrado.",
            "instrucoes": (
                f"Salve o JSON do cliente OAuth em:\n{OAUTH_CLIENT_FILE}\n\n"
                "Como obter:\n"
                "1. Google Cloud Console → seu projeto\n"
                "2. APIs e serviços → Credenciais\n"
                "3. Criar credencial → ID do cliente OAuth 2.0\n"
                "4. Tipo: App para computador (Desktop app)\n"
                "5. Baixar JSON → renomear para oauth_client.json\n"
                f"6. Copiar para: {DATA_DIR}"
            )
        }), 400

    try:
        from google_auth_oauthlib.flow import Flow

        # redirect_uri aponta para este próprio servidor
        redirect_uri = "http://127.0.0.1:5000/api/drive/callback"

        flow = Flow.from_client_secrets_file(
            OAUTH_CLIENT_FILE,
            scopes=OAUTH_SCOPES,
            redirect_uri=redirect_uri,
        )
        auth_url, state = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",          # garante refresh_token sempre
        )

        _oauth_state["state"] = state
        _oauth_state["flow"]  = flow

        return jsonify({"auth_url": auth_url})

    except ImportError:
        return jsonify({
            "erro": "Biblioteca não instalada.",
            "instrucoes": "Execute: pip install google-api-python-client google-auth-oauthlib"
        }), 501
    except Exception as ex:
        return jsonify({"erro": f"Erro ao iniciar autorização: {ex}"}), 500


# ── OAuth: callback após o usuário autorizar ──────────────────────────
@app.route("/api/drive/callback")
def drive_callback():
    """
    Google redireciona aqui após o usuário autorizar.
    Troca o código pelo token e salva em disco.
    Esta rota é pública (sem @login_required) porque o Google faz o redirect.
    """
    code  = request.args.get("code")
    state = request.args.get("state")
    error = request.args.get("error")

    if error:
        return f"""
        <html><body style="font-family:sans-serif;padding:40px;text-align:center">
        <h2 style="color:#dc2626">Autorização cancelada</h2>
        <p>Erro: {error}</p>
        <p><a href="/">Voltar ao sistema</a></p>
        </body></html>
        """, 400

    if not code or _oauth_state.get("state") != state:
        return f"""
        <html><body style="font-family:sans-serif;padding:40px;text-align:center">
        <h2 style="color:#dc2626">Estado inválido</h2>
        <p>Reinicie o processo de autorização.</p>
        <p><a href="/">Voltar ao sistema</a></p>
        </body></html>
        """, 400

    try:
        flow = _oauth_state.get("flow")
        if not flow:
            raise ValueError("Fluxo OAuth não encontrado. Reinicie a autorização.")

        flow.fetch_token(code=code)
        creds = flow.credentials

        with open(OAUTH_TOKEN_FILE, "w") as f:
            f.write(creds.to_json())

        _oauth_state.clear()

        return """
        <html><body style="font-family:sans-serif;padding:40px;text-align:center">
        <h2 style="color:#059669">✓ Drive autorizado com sucesso!</h2>
        <p>O sistema agora pode enviar documentos para o Google Drive.</p>
        <p style="margin-top:24px"><a href="/" style="background:#2563eb;color:#fff;padding:10px 24px;border-radius:8px;text-decoration:none;font-weight:600">Voltar ao sistema</a></p>
        </body></html>
        """
    except Exception as ex:
        return f"""
        <html><body style="font-family:sans-serif;padding:40px;text-align:center">
        <h2 style="color:#dc2626">Erro na autorização</h2>
        <p>{ex}</p>
        <p><a href="/">Voltar ao sistema</a></p>
        </body></html>
        """, 500


# ── OAuth: revogar token ──────────────────────────────────────────────
@app.route("/api/drive/revogar", methods=["POST"])
@login_required
def drive_revogar():
    if session.get("perfil") != "admin":
        return jsonify({"erro": "Apenas administradores."}), 403
    if os.path.exists(OAUTH_TOKEN_FILE):
        os.remove(OAUTH_TOKEN_FILE)
    _oauth_state.clear()
    return jsonify({"status": "sucesso", "mensagem": "Autorização revogada."})


# ── Listar arquivos ───────────────────────────────────────────────────
@app.route("/api/drive/listar")
@login_required
def drive_listar():
    """Lista arquivos da pasta configurada. Parâmetros GET: q (busca), pageToken."""
    cfg = _ler_gdrive_config()
    if not cfg.get("folder_id"):
        return jsonify({"erro": "Google Drive não configurado. Acesse Configurações → Drive."}), 400

    service, err = _get_drive_service()
    if err:
        if "não_autorizado" in err:
            return jsonify({"erro": "Drive não autorizado.", "precisa_autorizar": True}), 401
        return jsonify({"erro": f"Erro de autenticação: {err}", "precisa_autorizar": True}), 401

    folder_id  = cfg["folder_id"]
    busca      = request.args.get("q", "").strip()
    page_token = request.args.get("pageToken", "")

    q_parts = [f"'{folder_id}' in parents", "trashed = false"]
    if busca:
        safe = busca.replace("'", "")
        q_parts.append(f"name contains '{safe}'")

    kwargs = {
        "q":        " and ".join(q_parts),
        "fields":   "nextPageToken,files(id,name,mimeType,size,createdTime,modifiedTime,webViewLink)",
        "orderBy":  "modifiedTime desc",
        "pageSize": 1000,                         # <-- Limite aumentado para 1000
        "supportsAllDrives": True,                # <-- Suporte a drives partilhados
        "includeItemsFromAllDrives": True,
        "corpora": "allDrives"                    # <-- Força a leitura de ficheiros de outras pessoas
    }
    
    if page_token:
        kwargs["pageToken"] = page_token

    try:
        result = service.files().list(**kwargs).execute()
        return jsonify({
            "arquivos":      result.get("files", []),
            "nextPageToken": result.get("nextPageToken", ""),
            "folder_nome":   cfg.get("folder_nome", ""),
        })
    except Exception as ex:
        msg = str(ex)
        if "invalid_grant" in msg or "Token has been expired" in msg:
            return jsonify({"erro": "Sessão expirada. Reautorize o Drive.", "precisa_autorizar": True}), 401
        return jsonify({"erro": f"Erro ao listar: {msg}"}), 500


# ── Upload de arquivo ─────────────────────────────────────────────────
@app.route("/api/drive/upload", methods=["POST"])
@login_required
def drive_upload():
    """
    Faz upload de arquivo para a pasta configurada no Drive da conta autorizada.
    Recebe multipart/form-data: arquivo (file), nome (string, opcional).
    """
    cfg = _ler_gdrive_config()
    if not cfg.get("folder_id"):
        return jsonify({"erro": "Google Drive não configurado."}), 400

    if "arquivo" not in request.files:
        return jsonify({"erro": "Nenhum arquivo enviado."}), 400

    service, err = _get_drive_service()
    if err:
        if "não_autorizado" in err:
            return jsonify({"erro": "Drive não autorizado. Acesse Configurações → Drive → Autorizar.", "precisa_autorizar": True}), 401
        return jsonify({"erro": f"Erro de autenticação: {err}", "precisa_autorizar": True}), 401

    arq   = request.files["arquivo"]
    nome  = request.form.get("nome", "").strip() or arq.filename
    dados = arq.read()

    try:
        from googleapiclient.http import MediaInMemoryUpload

        meta  = {"name": nome, "parents": [cfg["folder_id"]]}
        media = MediaInMemoryUpload(
            dados,
            mimetype=arq.content_type or "application/octet-stream",
            resumable=False,
        )
        f = service.files().create(
            body=meta,
            media_body=media,
            fields="id,name,webViewLink",
            supportsAllDrives=True
        ).execute()

        return jsonify({
            "status":      "sucesso",
            "id":          f.get("id"),
            "nome":        f.get("name"),
            "webViewLink": f.get("webViewLink"),
        }), 201

    except ImportError:
        return jsonify({
            "erro": "Biblioteca não instalada.",
            "instrucoes": "Execute: pip install google-api-python-client google-auth-oauthlib"
        }), 501
    except Exception as ex:
        msg = str(ex)
        if "invalid_grant" in msg or "Token has been expired" in msg:
            return jsonify({"erro": "Sessão expirada. Reautorize o Drive.", "precisa_autorizar": True}), 401
        return jsonify({"erro": f"Erro no upload: {msg}"}), 500


# ── Proxy: serve o arquivo do Drive direto ao navegador ──────────────
@app.route("/api/drive/proxy/<file_id>")
@login_required
def drive_proxy(file_id):
    """
    Baixa o arquivo do Drive via OAuth e serve ao browser.
    Isso contorna o bloqueio de iframe/cookies de terceiros do Google.
    Suporta PDF e imagens. Outros tipos recebem download forçado.
    """
    service, err = _get_drive_service()
    if err:
        return jsonify({"erro": f"Drive não autorizado: {err}"}), 401

    try:
        from googleapiclient.http import MediaIoBaseDownload
        import io

        # Pega metadados do arquivo
        meta = service.files().get(
            fileId=file_id,
            fields="name,mimeType,size"
        ).execute()

        mime     = meta.get("mimeType", "application/octet-stream")
        nome     = meta.get("name", "arquivo")
        tamanho  = int(meta.get("size", 0))

        # Google Docs/Sheets/Slides precisam ser exportados
        exports = {
            "application/vnd.google-apps.document":     ("application/pdf", ".pdf"),
            "application/vnd.google-apps.spreadsheet":  ("application/pdf", ".pdf"),
            "application/vnd.google-apps.presentation": ("application/pdf", ".pdf"),
        }

        if mime in exports:
            export_mime, _ = exports[mime]
            req  = service.files().export_media(fileId=file_id, mimeType=export_mime)
            mime = export_mime
        else:
            req  = service.files().get_media(fileId=file_id)

        buf = io.BytesIO()
        dl  = MediaIoBaseDownload(buf, req, chunksize=8 * 1024 * 1024)
        done = False
        while not done:
            _, done = dl.next_chunk()

        buf.seek(0)

        from flask import Response
        resp = Response(
            buf.read(),
            status=200,
            mimetype=mime,
        )
        # Permite visualização inline no iframe
        resp.headers["Content-Disposition"] = f'inline; filename="{nome}"'
        resp.headers["X-Content-Type-Options"] = "nosniff"
        return resp

    except Exception as ex:
        msg = str(ex)
        if "invalid_grant" in msg or "Token has been expired" in msg:
            return jsonify({"erro": "Sessão expirada. Reautorize o Drive.", "precisa_autorizar": True}), 401
        return jsonify({"erro": f"Erro ao buscar arquivo: {msg}"}), 500


# ── Thumbnail via proxy OAuth ─────────────────────────────────────────
@app.route("/api/drive/thumbnail/<file_id>")
@login_required
def drive_thumbnail(file_id):
    """
    Busca a thumbnail do arquivo via OAuth e serve ao browser.
    Para PDFs: exporta a primeira página como imagem.
    Para imagens: serve o próprio arquivo redimensionado.
    """
    service, err = _get_drive_service()
    if err:
        return jsonify({"erro": f"Drive não autorizado: {err}"}), 401

    try:
        from googleapiclient.http import MediaIoBaseDownload
        import io

        meta = service.files().get(
            fileId=file_id,
            fields="name,mimeType,size,thumbnailLink"
        ).execute()

        mime = meta.get("mimeType", "application/octet-stream")
        thumb_link = meta.get("thumbnailLink", "")

        # Tenta usar thumbnailLink do Drive (já é uma imagem pequena)
        if thumb_link:
            # Aumenta resolução substituindo o tamanho no link
            thumb_link = thumb_link.replace("=s220", "=s400")
            import urllib.request
            # Busca via credentials OAuth
            creds_file = OAUTH_TOKEN_FILE
            from google.oauth2.credentials import Credentials
            from google.auth.transport.requests import Request as GRequest
            import google.auth.transport.requests

            creds = Credentials.from_authorized_user_file(creds_file, OAUTH_SCOPES)
            if creds.expired and creds.refresh_token:
                creds.refresh(GRequest())

            authed_session = google.auth.transport.requests.AuthorizedSession(creds)
            resp = authed_session.get(thumb_link)
            if resp.status_code == 200:
                from flask import Response
                return Response(
                    resp.content,
                    status=200,
                    mimetype=resp.headers.get("Content-Type", "image/jpeg"),
                    headers={"Cache-Control": "max-age=300"}
                )

        # Fallback: para PDFs, exporta como JPEG via Drive export
        if mime == "application/pdf":
            req = service.files().get_media(fileId=file_id)
            buf = io.BytesIO()
            dl = MediaIoBaseDownload(buf, req, chunksize=4 * 1024 * 1024)
            done = False
            while not done:
                _, done = dl.next_chunk()
            buf.seek(0)
            # Tenta converter primeira página com pdf2image/pillow se disponível
            try:
                import fitz  # PyMuPDF
                doc = fitz.open(stream=buf.read(), filetype="pdf")
                page = doc[0]
                mat = fitz.Matrix(1.0, 1.0)
                pix = page.get_pixmap(matrix=mat)
                img_bytes = pix.tobytes("jpeg")
                doc.close()
                from flask import Response
                return Response(img_bytes, status=200, mimetype="image/jpeg",
                                headers={"Cache-Control": "max-age=300"})
            except Exception:
                pass

        return jsonify({"erro": "Thumbnail não disponível"}), 404

    except Exception as ex:
        msg = str(ex)
        if "invalid_grant" in msg or "Token has been expired" in msg:
            return jsonify({"erro": "Sessão expirada."}), 401
        return jsonify({"erro": f"Erro ao buscar thumbnail: {msg}"}), 500


# ── Excluir arquivo ───────────────────────────────────────────────────
@app.route("/api/drive/excluir", methods=["DELETE"])
@login_required
def drive_excluir():
    """Move o arquivo para a lixeira do Drive (não exclui permanentemente)."""
    d       = request.get_json(silent=True) or {}
    file_id = str(d.get("file_id", "")).strip()
    if not file_id:
        return jsonify({"erro": "file_id é obrigatório."}), 400

    service, err = _get_drive_service()
    if err:
        return jsonify({"erro": f"Erro de autenticação: {err}", "precisa_autorizar": True}), 401

    try:
        service.files().update(
            fileId=file_id, 
            body={"trashed": True}, 
            supportsAllDrives=True
        ).execute()
        return jsonify({"status": "sucesso"})
    except Exception as ex:
        return jsonify({"erro": f"Erro ao excluir: {str(ex)}"}), 500


# ── Inicialização ─────────────────────────────────────────────────────
def abrir_navegador():
    webbrowser.open("http://127.0.0.1:5000")

if __name__ == "__main__":
    threading.Timer(1.5, abrir_navegador).start()
    app.run(host="0.0.0.0", port=5000, debug=False)