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
    DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "CAPS_AD")
else:
    RESOURCES_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = RESOURCES_DIR

os.makedirs(DATA_DIR, exist_ok=True)

DB_FILE       = os.path.join(DATA_DIR,      "banco_dados.db")
SECRET_FILE   = os.path.join(DATA_DIR,      ".secret_key")
INDEX_FILE    = os.path.join(RESOURCES_DIR, "index.html")
LOGIN_FILE    = os.path.join(RESOURCES_DIR, "login.html")
STATIC_DIR    = os.path.join(RESOURCES_DIR, "static")

# ── Chave secreta persistente ─────────────────────────────────────────
# Gerada uma única vez e salva em disco.
# Se apagar o arquivo, todos os sessions existentes são invalidados.
if os.path.exists(SECRET_FILE):
    SECRET_KEY = open(SECRET_FILE, "r").read().strip()
else:
    SECRET_KEY = secrets.token_hex(32)
    with open(SECRET_FILE, "w") as f:
        f.write(SECRET_KEY)

app = Flask(__name__, static_folder=STATIC_DIR)
app.secret_key = SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True   # JS não acessa o cookie
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # Proteção básica CSRF
app.config["PERMANENT_SESSION_LIFETIME"] = 28800  # 8 horas em segundos

# ── Controle de tentativas de login (brute-force) ────────────────────
# { ip: { "tentativas": N, "bloqueado_ate": timestamp } }
_tentativas = {}
MAX_TENTATIVAS = 5
BLOQUEIO_SEGUNDOS = 300  # 5 minutos


def _hash_senha(senha: str, salt: str) -> str:
    """PBKDF2-SHA256 com 260.000 iterações."""
    dk = hashlib.pbkdf2_hmac("sha256", senha.encode(), salt.encode(), 260000)
    return dk.hex()


def _ip_bloqueado(ip: str) -> bool:
    d = _tentativas.get(ip, {})
    if d.get("bloqueado_ate", 0) > time.time():
        return True
    return False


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
            id     INTEGER PRIMARY KEY AUTOINCREMENT,
            cpf    TEXT, nome TEXT, status TEXT, dados TEXT
        )""")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario  TEXT UNIQUE NOT NULL,
            salt     TEXT NOT NULL,
            senha_h  TEXT NOT NULL,
            perfil   TEXT DEFAULT 'operador',
            ativo    INTEGER DEFAULT 1
        )""")
    conn.commit()

    # Cria usuário admin padrão se não existir nenhum usuário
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


# ── Decorator de autenticação ─────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("usuario_id"):
            # API retorna 401; páginas HTML redirecionam para login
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

    dados = request.get_json(silent=True) or {}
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
    return jsonify({
        "usuario": session.get("usuario_nome"),
        "perfil":  session.get("perfil"),
    })


# ── Rotas protegidas ──────────────────────────────────────────────────
@app.route("/")
@login_required
def index():
    return send_file(INDEX_FILE)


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
    """Gerenciamento de usuários — somente perfil admin."""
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
        # Impede desativar o próprio admin logado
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
    """Qualquer usuário pode trocar a própria senha."""
    d        = request.get_json(silent=True) or {}
    atual    = str(d.get("senha_atual",""))[:200]
    nova     = str(d.get("senha_nova",""))[:200]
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
    # Bloqueia encerramento remoto: só 127.0.0.1 (a própria máquina) pode encerrar.
    # Quem acessa via rede (192.168.x.x, celular, outro PC) recebe erro 403.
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


# ── Inicialização ─────────────────────────────────────────────────────
def abrir_navegador():
    webbrowser.open("http://127.0.0.1:5000")

if __name__ == "__main__":
    threading.Timer(1.5, abrir_navegador).start()
    app.run(host="0.0.0.0", port=5000, debug=False)