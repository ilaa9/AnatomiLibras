"""Sprint 5: contas, perfis, painéis, gestão institucional e canal de suporte.

Perfis: estudante, professor e administrador (institucional).
- Senhas com scrypt + sal; sessão em cookie assinado (HttpOnly, SameSite=Lax).
- Rotas que alteram dados exigem o cabeçalho X-Requested-With (proteção contra CSRF).
- Cada perfil só enxerga o que lhe cabe: o professor, só as turmas dele; o administrador, só a sua instituição.
"""
import hashlib
import hmac
import os
import re
import secrets
import smtplib
import time
from email.message import EmailMessage
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, jsonify, request, session

from .db import get_db

bp = Blueprint("contas", __name__)

ROLES = ("estudante", "professor", "administrador")
ROLE_LABELS = {"estudante": "Estudante", "professor": "Professor", "administrador": "Administrador institucional"}
FEEDBACK_KINDS = {
    "duvida": "Dúvida", "sugestao": "Sugestão", "problema": "Problema técnico",
    "comunidade_surda": "Avaliação da comunidade surda",
}
SESSION_PREFIXES = ("/api/conta", "/api/painel", "/api/gestao", "/api/eventos", "/api/resultados", "/api/feedback",
                    "/api/aulas", "/api/quizzes", "/api/conteudo")
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]{2,}$")
LOW_SCORE = 60  # % abaixo do qual um tema precisa de reforço

_attempts = {}   # (email, ip) -> [falhas, início da janela]
_feedback_hits = {}  # ip -> [horários]
_recovery_hits = {}  # ip -> [horários]
RESET_HOURS = 24


def reset_limits():
    _attempts.clear()
    _feedback_hits.clear()
    _recovery_hits.clear()


# ------------------------------------------------------------------ utilidades
def now():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def fail(message, status=400):
    resp = jsonify(error=message)
    resp.status_code = status
    from flask import abort
    abort(resp)


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        fail("Envie os dados em formato JSON.")
    return data


def text(data, key, label, lo=1, hi=200, required=True):
    value = data.get(key)
    if value is None or value == "":
        if required:
            fail(f"Informe {label}.")
        return None
    if not isinstance(value, str):
        fail(f"{label[0].upper() + label[1:]} deve ser um texto.")
    value = value.strip()
    if not (lo <= len(value) <= hi):
        fail(f"{label[0].upper() + label[1:]} deve ter entre {lo} e {hi} caracteres.")
    return value


def new_code(prefix):
    return f"{prefix}-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${digest.hex()}"


def check_password(password, stored):
    try:
        _, salt, digest = stored.split("$")
        calc = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(calc.hex(), digest)
    except (ValueError, TypeError):
        return False


def valid_password(password):
    if not isinstance(password, str) or not (8 <= len(password) <= 128):
        fail("A senha deve ter entre 8 e 128 caracteres.")
    return password


def temp_password():
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(12))


def user_payload(u, conn):
    inst = conn.execute("SELECT name, code FROM institutions WHERE id = ?", (u["institution_id"],)).fetchone()
    cls = conn.execute("SELECT name FROM classes WHERE id = ?", (u["class_id"],)).fetchone() if u["class_id"] else None
    return {
        "autenticado": True, "id": u["id"], "nome": u["name"], "email": u["email"],
        "perfil": u["role"], "perfil_nome": ROLE_LABELS[u["role"]],
        "instituicao": inst["name"], "turma": cls["name"] if cls else None,
        "trocar_senha": bool(u["must_change"]),
    }


def current_user():
    uid = session.get("uid")
    if not uid:
        return None
    u = get_db().execute("SELECT * FROM users WHERE id = ? AND active = 1", (uid,)).fetchone()
    if u is None:
        session.clear()
    return u


def need_user(*roles):
    u = current_user()
    if u is None:
        fail("Entre na sua conta para continuar.", 401)
    if u["must_change"] and request.endpoint not in ("contas.change_password", "contas.me", "contas.logout"):
        fail("Troque a senha temporária antes de continuar.", 403)
    if roles and u["role"] not in roles:
        fail("Seu perfil não tem permissão para esta ação.", 403)
    return u


@bp.before_request
def csrf_guard():
    if request.method in ("GET", "HEAD", "OPTIONS") or not request.path.startswith(SESSION_PREFIXES):
        return None
    if request.headers.get("X-Requested-With") != "anatomilibras":
        fail("Requisição recusada (cabeçalho de segurança ausente).", 403)
    origin = request.headers.get("Origin")
    if origin and origin.split("://", 1)[-1] != request.host:
        fail("Requisição recusada (origem diferente).", 403)
    return None


def login_user(u):
    session.clear()
    session["uid"] = u["id"]
    session.permanent = False
    get_db().execute("UPDATE users SET last_login = ? WHERE id = ?", (iso(now()), u["id"]))
    get_db().commit()


# --------------------------------------------------------------------- conta
@bp.get("/api/conta/eu")
def me():
    u = current_user()
    if u is None:
        return jsonify(autenticado=False)
    return jsonify(user_payload(u, get_db()))


@bp.post("/api/conta/cadastro")
def register():
    data = body()
    conn = get_db()
    name = text(data, "nome", "o nome", 2, 120)
    email = text(data, "email", "o e-mail", 5, 320).lower()
    if not EMAIL_RE.match(email):
        fail("Informe um e-mail válido.")
    password = valid_password(data.get("senha"))
    if data.get("aceite") is not True:
        fail("É preciso aceitar o aviso de privacidade para criar a conta.")
    code = text(data, "codigo", "o código da turma ou da instituição", 4, 40).upper()
    cls = conn.execute("SELECT * FROM classes WHERE code = ? AND active = 1", (code,)).fetchone()
    if cls:
        inst_id, class_id = cls["institution_id"], cls["id"]
    else:
        inst = conn.execute("SELECT id FROM institutions WHERE code = ?", (code,)).fetchone()
        if inst is None:
            fail("Código não encontrado. Peça o código à sua instituição ou ao professor.", 404)
        inst_id, class_id = inst["id"], None
    if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        fail("Já existe uma conta com este e-mail.", 409)
    cur = conn.execute(
        """INSERT INTO users (name, email, password_hash, role, institution_id, class_id, consent_at, created_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (name, email, hash_password(password), "estudante", inst_id, class_id, iso(now()), iso(now())))
    conn.commit()
    u = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    login_user(u)
    resp = jsonify(user_payload(u, conn))
    resp.status_code = 201
    return resp


@bp.post("/api/conta/entrar")
def login():
    data = body()
    email = text(data, "email", "o e-mail", 3, 320).lower()
    password = data.get("senha")
    if not isinstance(password, str) or not password:
        fail("Informe a senha.")
    key = (email, request.remote_addr)
    count, start = _attempts.get(key, (0, time.time()))
    if time.time() - start > 600:
        count, start = 0, time.time()
    if count >= 5:
        fail("Muitas tentativas. Aguarde alguns minutos e tente de novo.", 429)
    conn = get_db()
    u = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    ok = check_password(password, u["password_hash"]) if u else check_password(password, "scrypt$00$00")
    if not (u and ok and u["active"]):
        _attempts[key] = (count + 1, start)
        fail("E-mail ou senha incorretos, ou conta desativada.", 401)
    _attempts.pop(key, None)
    login_user(u)
    return jsonify(user_payload(u, conn))


@bp.post("/api/conta/sair")
def logout():
    session.clear()
    return jsonify(ok=True)


@bp.post("/api/conta/senha")
def change_password():
    u = need_user()
    data = body()
    if not check_password(data.get("atual") or "", u["password_hash"]):
        fail("A senha atual está incorreta.", 403)
    new = valid_password(data.get("nova"))
    if new == data.get("atual"):
        fail("A nova senha deve ser diferente da atual.")
    conn = get_db()
    conn.execute("UPDATE users SET password_hash = ?, must_change = 0 WHERE id = ?", (hash_password(new), u["id"]))
    conn.commit()
    return jsonify(ok=True)


@bp.delete("/api/conta")
def delete_account():
    """Direito de exclusão (LGPD): apaga a conta e todo o histórico de acessos e resultados."""
    u = need_user()
    data = body()
    if not check_password(data.get("senha") or "", u["password_hash"]):
        fail("Senha incorreta.", 403)
    conn = get_db()
    if u["role"] == "administrador":
        others = conn.execute(
            "SELECT COUNT(*) FROM users WHERE institution_id = ? AND role = 'administrador' AND active = 1 AND id != ?",
            (u["institution_id"], u["id"])).fetchone()[0]
        if others == 0:
            fail("Você é o único administrador da instituição. Cadastre outro antes de excluir esta conta.", 409)
    conn.execute("DELETE FROM users WHERE id = ?", (u["id"],))
    conn.commit()
    session.clear()
    return jsonify(ok=True)


# ------------------------------------------------------- acessos e resultados
@bp.post("/api/eventos")
def add_event():
    u = need_user()
    data = body()
    kind, ref = data.get("tipo"), data.get("ref")
    conn = get_db()
    table = {"termo": "terms", "estrutura": "structures"}.get(kind)
    if table is None or not isinstance(ref, str):
        fail("Tipo ou referência inválidos.")
    if conn.execute(f"SELECT 1 FROM {table} WHERE slug = ?", (ref,)).fetchone() is None:
        fail("Conteúdo não encontrado.", 404)
    recent = conn.execute(
        "SELECT 1 FROM events WHERE user_id = ? AND kind = ? AND ref = ? AND at > ?",
        (u["id"], kind, ref, iso(now() - timedelta(seconds=30)))).fetchone()
    if not recent:
        conn.execute("INSERT INTO events (user_id, kind, ref, at) VALUES (?,?,?,?)", (u["id"], kind, ref, iso(now())))
        conn.commit()
    return jsonify(ok=True), 201


@bp.post("/api/resultados")
def add_result():
    """Registra o resultado de uma atividade (usado pelos quizzes da Sprint 4)."""
    u = need_user("estudante")
    data = body()
    conn = get_db()
    activity = text(data, "atividade", "o nome da atividade", 2, 120)
    theme = data.get("tema")
    if conn.execute("SELECT 1 FROM systems WHERE slug = ?", (theme,)).fetchone() is None:
        fail("Tema inválido: use o código de um sistema do corpo.")
    score, top = data.get("pontos"), data.get("maximo")
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in (score, top)) or not (0 <= score <= top) or top < 1 or top > 1000:
        fail("Pontuação inválida: informe números inteiros, com pontos entre 0 e o máximo.")
    conn.execute("INSERT INTO results (user_id, activity, theme, score, max_score, at) VALUES (?,?,?,?,?,?)",
                 (u["id"], activity, theme, score, top, iso(now())))
    conn.commit()
    return jsonify(ok=True), 201


# -------------------------------------------------------------------- painéis
def _pct(score, top):
    return round(100 * score / top) if top else 0


def _event_label(conn, kind, ref):
    if kind == "termo":
        r = conn.execute("SELECT name_pt FROM terms WHERE slug = ?", (ref,)).fetchone()
        return (r["name_pt"], f"glossario.html#/termo/{ref}") if r else (ref, None)
    r = conn.execute("SELECT st.name_pt, s.slug AS sys FROM structures st JOIN systems s ON s.id = st.system_id WHERE st.slug = ?", (ref,)).fetchone()
    return (r["name_pt"], f"atlas.html#/atlas/{r['sys']}/{ref}") if r else (ref, None)


def student_summary(conn, uid):
    """Números de acompanhamento de um estudante (usados nos painéis do estudante e do professor)."""
    ev = conn.execute(
        """SELECT COUNT(*) AS total,
                  COUNT(DISTINCT CASE WHEN kind='termo' THEN ref END) AS termos,
                  COUNT(DISTINCT CASE WHEN kind='estrutura' THEN ref END) AS estruturas,
                  MAX(at) AS ultimo FROM events WHERE user_id = ?""", (uid,)).fetchone()
    res = conn.execute("SELECT COUNT(*) AS n, COALESCE(SUM(score),0) AS s, COALESCE(SUM(max_score),0) AS m FROM results WHERE user_id = ?", (uid,)).fetchone()
    return {"acessos": ev["total"], "termos": ev["termos"], "estruturas": ev["estruturas"], "ultimo_acesso": ev["ultimo"],
            "atividades": res["n"], "media": _pct(res["s"], res["m"]) if res["n"] else None}


def student_panel(conn, u):
    from . import aulas  # import tardio: aulas.py usa funções deste módulo
    summary = student_summary(conn, u["id"])
    recents = []
    for r in conn.execute("SELECT kind, ref, at FROM events WHERE user_id = ? ORDER BY at DESC, id DESC LIMIT 8", (u["id"],)):
        label, link = _event_label(conn, r["kind"], r["ref"])
        recents.append({"tipo": r["kind"], "nome": label, "link": link, "em": r["at"]})
    by_system = []
    for s in conn.execute("SELECT id, slug, name_pt FROM systems ORDER BY position"):
        total = conn.execute("SELECT COUNT(*) FROM terms WHERE system_id = ?", (s["id"],)).fetchone()[0]
        seen = conn.execute(
            """SELECT COUNT(DISTINCT t.id) FROM events e JOIN terms t ON t.slug = e.ref
               WHERE e.user_id = ? AND e.kind = 'termo' AND t.system_id = ?""", (u["id"], s["id"])).fetchone()[0]
        by_system.append({"sistema": s["name_pt"], "slug": s["slug"], "termos_total": total, "termos_vistos": seen})
    acts = [{"atividade": r["activity"], "tema": r["name_pt"], "pontos": r["score"], "maximo": r["max_score"],
             "percentual": _pct(r["score"], r["max_score"]), "em": r["at"]}
            for r in conn.execute(
                """SELECT r.activity, s.name_pt, r.score, r.max_score, r.at FROM results r JOIN systems s ON s.slug = r.theme
                   WHERE r.user_id = ? ORDER BY r.at DESC, r.id DESC LIMIT 20""", (u["id"],))]
    return {
        "usuario": user_payload(u, conn), "resumo": summary, "recentes": recents, "por_sistema": by_system,
        "atividades": acts, "evolucao": [a["percentual"] for a in reversed(acts)],
        "aprendizagem": aulas.student_learning(conn, u),
        "atalhos": [{"nome": "Atlas 3D", "link": "atlas.html"}, {"nome": "Glossário em LIBRAS", "link": "glossario.html"},
                    {"nome": "Videoaulas", "link": "aulas.html"}, {"nome": "Quizzes", "link": "quizzes.html"}],
    }


@bp.get("/api/painel/estudante")
def student_dashboard():
    u = need_user("estudante")
    return jsonify(student_panel(get_db(), u))


def teacher_classes(conn, u):
    if u["role"] == "administrador":
        rows = conn.execute("SELECT * FROM classes WHERE institution_id = ? AND active = 1 ORDER BY name", (u["institution_id"],))
    else:
        rows = conn.execute("SELECT * FROM classes WHERE teacher_id = ? AND active = 1 ORDER BY name", (u["id"],))
    return rows.fetchall()


def teacher_panel(conn, u, class_id):
    classes = teacher_classes(conn, u)
    out = {"usuario": user_payload(u, conn), "turmas": [{"id": c["id"], "nome": c["name"], "codigo": c["code"]} for c in classes],
           "turma": None, "estudantes": [], "resumo": None, "reforco": [], "menos_acessados": [], "materiais": []}
    for s in conn.execute("SELECT id, slug, name_pt FROM systems ORDER BY position"):
        out["materiais"].append({
            "sistema": s["name_pt"], "slug": s["slug"],
            "termos": conn.execute("SELECT COUNT(*) FROM terms WHERE system_id = ?", (s["id"],)).fetchone()[0],
            "estruturas": conn.execute("SELECT COUNT(*) FROM structures WHERE system_id = ?", (s["id"],)).fetchone()[0],
            "link": f"atlas.html#/atlas/{s['slug']}"})
    chosen = next((c for c in classes if c["id"] == class_id), None) if class_id else (classes[0] if classes else None)
    if class_id and chosen is None:
        fail("Turma não encontrada ou sem permissão de acesso.", 404)
    if chosen is None:
        return out
    out["turma"] = {"id": chosen["id"], "nome": chosen["name"], "codigo": chosen["code"]}
    students = conn.execute("SELECT id, name FROM users WHERE class_id = ? AND role = 'estudante' AND active = 1 ORDER BY name", (chosen["id"],)).fetchall()
    total_s, total_m, n_res, active_week = 0, 0, 0, 0
    week = iso(now() - timedelta(days=7))
    for s in students:
        sm = student_summary(conn, s["id"])
        out["estudantes"].append({"id": s["id"], "nome": s["name"], **sm})
        if sm["ultimo_acesso"] and sm["ultimo_acesso"] >= week:
            active_week += 1
    agg = conn.execute(
        """SELECT COUNT(*) AS n, COALESCE(SUM(r.score),0) AS s, COALESCE(SUM(r.max_score),0) AS m
           FROM results r JOIN users us ON us.id = r.user_id WHERE us.class_id = ? AND us.active = 1""", (chosen["id"],)).fetchone()
    out["resumo"] = {"estudantes": len(students), "ativos_7_dias": active_week, "atividades": agg["n"],
                     "media": _pct(agg["s"], agg["m"]) if agg["n"] else None}
    for r in conn.execute(
            """SELECT sy.name_pt AS tema, sy.slug, COUNT(*) AS n, SUM(r.score) AS s, SUM(r.max_score) AS m
               FROM results r JOIN users us ON us.id = r.user_id JOIN systems sy ON sy.slug = r.theme
               WHERE us.class_id = ? AND us.active = 1 GROUP BY sy.slug ORDER BY CAST(SUM(r.score) AS REAL) / SUM(r.max_score)""",
            (chosen["id"],)):
        pct = _pct(r["s"], r["m"])
        out["reforco"].append({"tema": r["tema"], "slug": r["slug"], "resultados": r["n"], "media": pct, "precisa_reforco": pct < LOW_SCORE})
    for s in conn.execute("SELECT id, slug, name_pt FROM systems ORDER BY position"):
        visits = conn.execute(
            """SELECT COUNT(*) FROM events e JOIN users us ON us.id = e.user_id JOIN terms t ON t.slug = e.ref
               WHERE us.class_id = ? AND us.active = 1 AND e.kind = 'termo' AND t.system_id = ?""", (chosen["id"], s["id"])).fetchone()[0]
        out["menos_acessados"].append({"sistema": s["name_pt"], "acessos_termos": visits})
    out["menos_acessados"].sort(key=lambda x: x["acessos_termos"])
    return out


@bp.get("/api/painel/professor")
def teacher_dashboard():
    u = need_user("professor", "administrador")
    cid = request.args.get("turma", type=int)
    return jsonify(teacher_panel(get_db(), u, cid))


def admin_panel(conn, u, days=14):
    iid = u["institution_id"]
    inst = conn.execute("SELECT name, code FROM institutions WHERE id = ?", (iid,)).fetchone()
    roles = {r["role"]: r["n"] for r in conn.execute(
        "SELECT role, COUNT(*) AS n FROM users WHERE institution_id = ? AND active = 1 GROUP BY role", (iid,))}
    month = iso(now() - timedelta(days=30))
    active = conn.execute(
        """SELECT COUNT(DISTINCT u.id) FROM users u LEFT JOIN events e ON e.user_id = u.id AND e.at >= ?
           WHERE u.institution_id = ? AND u.active = 1 AND (e.id IS NOT NULL OR u.last_login >= ?)""", (month, iid, month)).fetchone()[0]
    start = (now() - timedelta(days=days - 1)).date()
    per_day = {r["d"]: r["n"] for r in conn.execute(
        """SELECT substr(e.at,1,10) AS d, COUNT(*) AS n FROM events e JOIN users u ON u.id = e.user_id
           WHERE u.institution_id = ? AND substr(e.at,1,10) >= ? GROUP BY d""", (iid, start.isoformat()))}
    series = [{"dia": (start + timedelta(days=i)).isoformat(), "acessos": per_day.get((start + timedelta(days=i)).isoformat(), 0)} for i in range(days)]
    top = []
    for r in conn.execute(
            """SELECT t.slug, t.name_pt, COUNT(*) AS n FROM events e JOIN users u ON u.id = e.user_id JOIN terms t ON t.slug = e.ref
               WHERE u.institution_id = ? AND e.kind = 'termo' GROUP BY t.slug ORDER BY n DESC, t.name_pt LIMIT 8""", (iid,)):
        top.append({"termo": r["name_pt"], "acessos": r["n"], "link": f"glossario.html#/termo/{r['slug']}"})
    signs = {r["sign_status"]: r["n"] for r in conn.execute("SELECT sign_status, COUNT(*) AS n FROM terms GROUP BY sign_status")}
    classes = [{"id": c["id"], "nome": c["name"], "codigo": c["code"], "ativa": bool(c["active"]),
                "professor": c["prof"], "estudantes": c["n"]}
               for c in conn.execute(
                   """SELECT c.*, p.name AS prof, (SELECT COUNT(*) FROM users s WHERE s.class_id = c.id AND s.active = 1) AS n
                      FROM classes c LEFT JOIN users p ON p.id = c.teacher_id WHERE c.institution_id = ? ORDER BY c.name""", (iid,))]
    fb = conn.execute("SELECT COUNT(*) FROM feedback WHERE status != 'respondido' AND (institution_id = ? OR institution_id IS NULL)", (iid,)).fetchone()[0]
    return {
        "usuario": user_payload(u, conn), "instituicao": {"nome": inst["name"], "codigo": inst["code"]},
        "usuarios": {"estudantes": roles.get("estudante", 0), "professores": roles.get("professor", 0),
                     "administradores": roles.get("administrador", 0), "ativos_30_dias": active},
        "acessos_por_dia": series, "total_acessos": sum(x["acessos"] for x in series), "mais_acessados": top,
        "conteudo": {"termos": sum(signs.values()), "com_sinal_validado": signs.get("validado", 0),
                     "com_sinal_provisorio": signs.get("provisorio", 0),
                     "apenas_demonstracao": signs.get("demonstracao", 0) + signs.get("sem_video", 0)},
        "turmas": classes, "feedback_pendente": fb,
    }


@bp.get("/api/painel/administrador")
def admin_dashboard():
    u = need_user("administrador")
    return jsonify(admin_panel(get_db(), u))


# -------------------------------------------------------- gestão institucional
def _user_row(r):
    return {"id": r["id"], "nome": r["name"], "email": r["email"], "perfil": r["role"], "perfil_nome": ROLE_LABELS[r["role"]],
            "ativo": bool(r["active"]), "turma_id": r["class_id"], "turma": r["cls"], "ultimo_acesso": r["last_login"]}


def _users(conn, iid, where="", args=()):
    return [_user_row(r) for r in conn.execute(
        f"""SELECT u.*, c.name AS cls FROM users u LEFT JOIN classes c ON c.id = u.class_id
            WHERE u.institution_id = ? {where} ORDER BY u.role, u.name""", (iid, *args))]


def _own_class(conn, iid, class_id):
    c = conn.execute("SELECT * FROM classes WHERE id = ? AND institution_id = ?", (class_id, iid)).fetchone()
    if c is None:
        fail("Turma não encontrada nesta instituição.", 404)
    return c


@bp.get("/api/gestao/usuarios")
def list_users():
    u = need_user("administrador")
    q = (request.args.get("q") or "").strip().lower()
    role = request.args.get("perfil")
    where, args = "", []
    if role in ROLES:
        where += " AND u.role = ?"
        args.append(role)
    if q:
        where += " AND (lower(u.name) LIKE ? OR lower(u.email) LIKE ?)"
        args += [f"%{q}%", f"%{q}%"]
    return jsonify(_users(get_db(), u["institution_id"], where, args))


@bp.post("/api/gestao/usuarios")
def create_user():
    a = need_user("administrador")
    data = body()
    conn = get_db()
    name = text(data, "nome", "o nome", 2, 120)
    email = text(data, "email", "o e-mail", 5, 320).lower()
    if not EMAIL_RE.match(email):
        fail("Informe um e-mail válido.")
    role = data.get("perfil")
    if role not in ROLES:
        fail("Perfil inválido: use estudante, professor ou administrador.")
    class_id = data.get("turma_id")
    if class_id is not None:
        _own_class(conn, a["institution_id"], class_id)
        if role != "estudante":
            fail("Só estudantes são vinculados a uma turma (o professor é indicado na própria turma).")
    if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        fail("Já existe uma conta com este e-mail.", 409)
    password = temp_password()
    cur = conn.execute(
        """INSERT INTO users (name, email, password_hash, role, institution_id, class_id, must_change, created_at)
           VALUES (?,?,?,?,?,?,1,?)""",
        (name, email, hash_password(password), role, a["institution_id"], class_id, iso(now())))
    conn.commit()
    row = _users(conn, a["institution_id"], " AND u.id = ?", (cur.lastrowid,))[0]
    resp = jsonify({**row, "senha_temporaria": password})
    resp.status_code = 201
    return resp


@bp.put("/api/gestao/usuarios/<int:uid>")
def update_user(uid):
    a = need_user("administrador")
    conn = get_db()
    target = conn.execute("SELECT * FROM users WHERE id = ? AND institution_id = ?", (uid, a["institution_id"])).fetchone()
    if target is None:
        fail("Usuário não encontrado nesta instituição.", 404)
    data = body()
    fields, args = [], []
    if "nome" in data:
        fields.append("name = ?")
        args.append(text(data, "nome", "o nome", 2, 120))
    role = data.get("perfil", target["role"])
    if role not in ROLES:
        fail("Perfil inválido.")
    active = data.get("ativo", bool(target["active"]))
    if not isinstance(active, bool):
        fail("O campo 'ativo' deve ser verdadeiro ou falso.")
    if uid == a["id"] and (role != "administrador" or not active):
        fail("Você não pode remover o seu próprio acesso de administrador.", 409)
    if "perfil" in data:
        fields.append("role = ?")
        args.append(role)
    if "ativo" in data:
        fields.append("active = ?")
        args.append(int(active))
    if "turma_id" in data or role != "estudante":
        class_id = data.get("turma_id") if role == "estudante" else None
        if class_id is not None:
            _own_class(conn, a["institution_id"], class_id)
        fields.append("class_id = ?")
        args.append(class_id)
    if role != "professor" and target["role"] == "professor":
        conn.execute("UPDATE classes SET teacher_id = NULL WHERE teacher_id = ?", (uid,))
    if fields:
        conn.execute(f"UPDATE users SET {', '.join(fields)} WHERE id = ?", (*args, uid))
        conn.commit()
    return jsonify(_users(conn, a["institution_id"], " AND u.id = ?", (uid,))[0])


@bp.post("/api/gestao/usuarios/<int:uid>/senha-temporaria")
def reset_password(uid):
    a = need_user("administrador")
    conn = get_db()
    if conn.execute("SELECT 1 FROM users WHERE id = ? AND institution_id = ?", (uid, a["institution_id"])).fetchone() is None:
        fail("Usuário não encontrado nesta instituição.", 404)
    password = temp_password()
    conn.execute("UPDATE users SET password_hash = ?, must_change = 1 WHERE id = ?", (hash_password(password), uid))
    conn.commit()
    return jsonify(senha_temporaria=password)


@bp.get("/api/gestao/turmas")
def list_classes():
    u = need_user("administrador")
    return jsonify(admin_panel(get_db(), u, 1)["turmas"])


@bp.post("/api/gestao/turmas")
def create_class():
    a = need_user("administrador")
    data = body()
    conn = get_db()
    name = text(data, "nome", "o nome da turma", 2, 120)
    teacher = data.get("professor_id")
    if teacher is not None and conn.execute("SELECT 1 FROM users WHERE id = ? AND institution_id = ? AND role = 'professor' AND active = 1", (teacher, a["institution_id"])).fetchone() is None:
        fail("Professor não encontrado nesta instituição.", 404)
    cur = conn.execute("INSERT INTO classes (institution_id, name, code, teacher_id, created_at) VALUES (?,?,?,?,?)",
                       (a["institution_id"], name, new_code("TURMA"), teacher, iso(now())))
    conn.commit()
    c = conn.execute("SELECT * FROM classes WHERE id = ?", (cur.lastrowid,)).fetchone()
    resp = jsonify(id=c["id"], nome=c["name"], codigo=c["code"], professor_id=c["teacher_id"], ativa=True)
    resp.status_code = 201
    return resp


@bp.put("/api/gestao/turmas/<int:cid>")
def update_class(cid):
    a = need_user("administrador")
    conn = get_db()
    _own_class(conn, a["institution_id"], cid)
    data = body()
    fields, args = [], []
    if "nome" in data:
        fields.append("name = ?")
        args.append(text(data, "nome", "o nome da turma", 2, 120))
    if "professor_id" in data:
        t = data["professor_id"]
        if t is not None and conn.execute("SELECT 1 FROM users WHERE id = ? AND institution_id = ? AND role = 'professor' AND active = 1", (t, a["institution_id"])).fetchone() is None:
            fail("Professor não encontrado nesta instituição.", 404)
        fields.append("teacher_id = ?")
        args.append(t)
    if "ativa" in data:
        if not isinstance(data["ativa"], bool):
            fail("O campo 'ativa' deve ser verdadeiro ou falso.")
        fields.append("active = ?")
        args.append(int(data["ativa"]))
    if fields:
        conn.execute(f"UPDATE classes SET {', '.join(fields)} WHERE id = ?", (*args, cid))
        conn.commit()
    c = conn.execute("SELECT * FROM classes WHERE id = ?", (cid,)).fetchone()
    return jsonify(id=c["id"], nome=c["name"], codigo=c["code"], professor_id=c["teacher_id"], ativa=bool(c["active"]))


# ----------------------------------------------------- feedback e suporte
def _feedback_rows(conn, iid):
    return [{"id": r["id"], "tipo": r["kind"], "tipo_nome": FEEDBACK_KINDS[r["kind"]], "mensagem": r["message"],
             "contato": r["contact"], "autor": r["author"], "status": r["status"], "resposta": r["reply"], "em": r["created_at"]}
            for r in conn.execute(
                """SELECT f.*, u.name AS author FROM feedback f LEFT JOIN users u ON u.id = f.user_id
                   WHERE f.institution_id = ? OR f.institution_id IS NULL ORDER BY (f.status = 'respondido'), f.created_at DESC""", (iid,))]


@bp.post("/api/feedback")
def send_feedback():
    data = body()
    ip = request.remote_addr
    recent = [t for t in _feedback_hits.get(ip, []) if time.time() - t < 600]
    if len(recent) >= 5:
        fail("Muitas mensagens em pouco tempo. Tente novamente em alguns minutos.", 429)
    kind = data.get("tipo")
    if kind not in FEEDBACK_KINDS:
        fail("Escolha o tipo da mensagem.")
    message = text(data, "mensagem", "a mensagem", 5, 2000)
    contact = text(data, "contato", "o contato", 3, 200, required=False)
    u = current_user()
    conn = get_db()
    conn.execute("INSERT INTO feedback (user_id, institution_id, kind, message, contact, created_at) VALUES (?,?,?,?,?,?)",
                 (u["id"] if u else None, u["institution_id"] if u else None, kind, message, contact, iso(now())))
    conn.commit()
    _feedback_hits[ip] = recent + [time.time()]
    return jsonify(ok=True), 201


@bp.get("/api/gestao/feedback")
def list_feedback():
    u = need_user("administrador")
    return jsonify(_feedback_rows(get_db(), u["institution_id"]))


@bp.put("/api/gestao/feedback/<int:fid>")
def answer_feedback(fid):
    u = need_user("administrador")
    conn = get_db()
    f = conn.execute("SELECT * FROM feedback WHERE id = ? AND (institution_id = ? OR institution_id IS NULL)", (fid, u["institution_id"])).fetchone()
    if f is None:
        fail("Mensagem não encontrada.", 404)
    data = body()
    status = data.get("status")
    if status not in ("aberto", "em_andamento", "respondido"):
        fail("Situação inválida.")
    reply = text(data, "resposta", "a resposta", 2, 2000, required=False)
    conn.execute("UPDATE feedback SET status = ?, reply = ?, answered_at = ? WHERE id = ?",
                 (status, reply if reply is not None else f["reply"], iso(now()) if status == "respondido" else None, fid))
    conn.commit()
    return jsonify(next(x for x in _feedback_rows(conn, u["institution_id"]) if x["id"] == fid))


# -------------------------------------------------- perfil, dados e recuperação de senha
@bp.put("/api/conta")
def update_profile():
    u = need_user()
    data = body()
    name = text(data, "nome", "o nome", 2, 120)
    conn = get_db()
    conn.execute("UPDATE users SET name = ? WHERE id = ?", (name, u["id"]))
    conn.commit()
    return jsonify(user_payload(conn.execute("SELECT * FROM users WHERE id = ?", (u["id"],)).fetchone(), conn))


@bp.get("/api/conta/meus-dados")
def export_my_data():
    """Direito de acesso e portabilidade (LGPD): tudo o que a plataforma guarda sobre a pessoa."""
    u = need_user()
    conn = get_db()
    me = user_payload(u, conn)
    me.pop("autenticado", None)
    out = {
        "conta": {**me, "criada_em": u["created_at"], "aceite_privacidade_em": u["consent_at"], "ultimo_acesso": u["last_login"]},
        "acessos": [{"tipo": r["kind"], "ref": r["ref"], "em": r["at"]} for r in conn.execute("SELECT kind, ref, at FROM events WHERE user_id = ? ORDER BY at", (u["id"],))],
        "resultados": [{"atividade": r["activity"], "tema": r["theme"], "pontos": r["score"], "maximo": r["max_score"], "em": r["at"]}
                       for r in conn.execute("SELECT * FROM results WHERE user_id = ? ORDER BY at", (u["id"],))],
        "aulas": [{"aula": r["slug"], "posicao_s": r["position_s"], "concluida_em": r["completed_at"], "atualizada_em": r["updated_at"]}
                  for r in conn.execute("SELECT l.slug, p.position_s, p.completed_at, p.updated_at FROM lesson_progress p JOIN lessons l ON l.id = p.lesson_id WHERE p.user_id = ? ORDER BY p.updated_at", (u["id"],))],
        "tentativas_de_quiz": [{"quiz": r["slug"], "pontos": r["score"], "maximo": r["max_score"], "aprovado": bool(r["passed"]), "em": r["at"]}
                               for r in conn.execute("SELECT q.slug, a.score, a.max_score, a.passed, a.at FROM attempts a JOIN quizzes q ON q.id = a.quiz_id WHERE a.user_id = ? ORDER BY a.at", (u["id"],))],
        "mensagens": [{"tipo": r["kind"], "mensagem": r["message"], "contato": r["contact"], "situacao": r["status"], "em": r["created_at"]}
                      for r in conn.execute("SELECT * FROM feedback WHERE user_id = ? ORDER BY created_at", (u["id"],))],
    }
    resp = jsonify(out)
    resp.headers["Content-Disposition"] = 'attachment; filename="meus-dados-anatomilibras.json"'
    return resp


def _hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def issue_reset_token(conn, user_id, request_id=None):
    """Gera um link de redefinição de uso único (24 h). Devolve o token, que não fica guardado em claro."""
    token = secrets.token_urlsafe(32)
    expires = iso(now() + timedelta(hours=RESET_HOURS))
    conn.execute("UPDATE password_resets SET token_hash = NULL, status = 'usado' WHERE user_id = ? AND status = 'link_gerado'", (user_id,))
    if request_id:
        conn.execute("UPDATE password_resets SET token_hash = ?, status = 'link_gerado', expires_at = ? WHERE id = ?", (_hash_token(token), expires, request_id))
    else:
        conn.execute("INSERT INTO password_resets (user_id, token_hash, status, requested_at, expires_at) VALUES (?,?,?,?,?)",
                     (user_id, _hash_token(token), "link_gerado", iso(now()), expires))
    conn.commit()
    return token


def smtp_configured():
    return bool(os.environ.get("ANATOMILIBRAS_SMTP_HOST") and os.environ.get("ANATOMILIBRAS_SMTP_FROM") and os.environ.get("ANATOMILIBRAS_PUBLIC_URL"))


def send_mail(to, subject, text_body):
    """Envio por SMTP (opcional). Substituível nos testes."""
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = os.environ["ANATOMILIBRAS_SMTP_FROM"], to, subject
    msg.set_content(text_body)
    with smtplib.SMTP(os.environ["ANATOMILIBRAS_SMTP_HOST"], int(os.environ.get("ANATOMILIBRAS_SMTP_PORT", "587")), timeout=15) as s:
        s.starttls()
        if os.environ.get("ANATOMILIBRAS_SMTP_USER"):
            s.login(os.environ["ANATOMILIBRAS_SMTP_USER"], os.environ.get("ANATOMILIBRAS_SMTP_PASSWORD", ""))
        s.send_message(msg)


@bp.post("/api/conta/recuperar")
def request_recovery():
    """Pedido de recuperação. A resposta é sempre a mesma, exista ou não a conta (não revela quem tem cadastro)."""
    data = body()
    email = text(data, "email", "o e-mail", 3, 320).lower()
    ip = request.remote_addr
    recent = [t for t in _recovery_hits.get(ip, []) if time.time() - t < 600]
    if len(recent) >= 5:
        fail("Muitos pedidos em pouco tempo. Tente novamente em alguns minutos.", 429)
    _recovery_hits[ip] = recent + [time.time()]
    conn = get_db()
    u = conn.execute("SELECT * FROM users WHERE email = ? AND active = 1", (email,)).fetchone()
    by_email = False
    if u:
        if smtp_configured():
            token = issue_reset_token(conn, u["id"])
            link = f"{os.environ['ANATOMILIBRAS_PUBLIC_URL'].rstrip('/')}/entrar.html#/redefinir/{token}"
            try:
                send_mail(u["email"], "AnatomiLibras: redefinir a senha",
                          f"Olá, {u['name']}.\n\nPara criar uma nova senha, abra o link abaixo (vale por {RESET_HOURS} horas e só funciona uma vez):\n{link}\n\nSe não foi você, ignore esta mensagem.")
                by_email = True
            except Exception:  # noqa: BLE001 - sem e-mail, cai no pedido para o administrador
                conn.execute("UPDATE password_resets SET token_hash = NULL, status = 'pendente' WHERE token_hash = ?", (_hash_token(token),))
                conn.commit()
        if not by_email and not conn.execute("SELECT 1 FROM password_resets WHERE user_id = ? AND status = 'pendente'", (u["id"],)).fetchone():
            conn.execute("INSERT INTO password_resets (user_id, requested_at) VALUES (?,?)", (u["id"], iso(now())))
            conn.commit()
    return jsonify(ok=True, mensagem=("Se o e-mail estiver cadastrado, enviamos as instruções para ele." if smtp_configured()
                                       else "Se o e-mail estiver cadastrado, o administrador da sua instituição recebeu seu pedido e vai entregar um link para você criar a nova senha."))


@bp.post("/api/conta/redefinir")
def reset_password_with_token():
    data = body()
    token = data.get("token")
    new = valid_password(data.get("nova"))
    if not isinstance(token, str) or not token:
        fail("Link inválido.", 400)
    conn = get_db()
    row = conn.execute("SELECT * FROM password_resets WHERE token_hash = ? AND status = 'link_gerado'", (_hash_token(token),)).fetchone()
    if row is None or row["expires_at"] < iso(now()):
        fail("Este link não é válido ou já expirou. Peça um novo.", 400)
    conn.execute("UPDATE users SET password_hash = ?, must_change = 0 WHERE id = ?", (hash_password(new), row["user_id"]))
    conn.execute("UPDATE password_resets SET status = 'usado', token_hash = NULL, used_at = ? WHERE id = ?", (iso(now()), row["id"]))
    conn.commit()
    return jsonify(ok=True)


@bp.get("/api/gestao/recuperacoes")
def list_recoveries():
    a = need_user("administrador")
    rows = get_db().execute(
        """SELECT r.id, r.requested_at, u.name, u.email, u.role FROM password_resets r JOIN users u ON u.id = r.user_id
           WHERE u.institution_id = ? AND r.status = 'pendente' ORDER BY r.requested_at""", (a["institution_id"],)).fetchall()
    return jsonify([{"id": r["id"], "nome": r["name"], "email": r["email"], "perfil_nome": ROLE_LABELS[r["role"]], "em": r["requested_at"]} for r in rows])


@bp.post("/api/gestao/recuperacoes/<int:rid>/link")
def make_recovery_link(rid):
    a = need_user("administrador")
    conn = get_db()
    row = conn.execute(
        """SELECT r.id, r.user_id FROM password_resets r JOIN users u ON u.id = r.user_id
           WHERE r.id = ? AND u.institution_id = ? AND r.status = 'pendente'""", (rid, a["institution_id"])).fetchone()
    if row is None:
        fail("Pedido não encontrado.", 404)
    token = issue_reset_token(conn, row["user_id"], rid)
    return jsonify(caminho=f"entrar.html#/redefinir/{token}", validade_horas=RESET_HOURS)
