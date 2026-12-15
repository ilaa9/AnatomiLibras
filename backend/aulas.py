"""Sprint 4: videoaulas e quizzes.

Regras do produto:
- A videoaula tem DUAS trilhas separadas: o vídeo da aula (com legendas e transcrição) e a janela de LIBRAS.
  Nenhum sinal é gerado ou traduzido automaticamente. A janela de LIBRAS segue as regras do glossário:
  "demonstração" não é sinal, "provisório" avisa que falta validação e "validado" exige nome e perfil de quem validou
  (pessoa surda e/ou especialista em LIBRAS). Só o administrador institucional registra uma validação.
- Conteúdo com instituição vazia é da plataforma (somente leitura). Professores e administradores criam conteúdo da
  própria instituição; o professor só edita o que ele mesmo criou, o administrador edita tudo da instituição.
- Quizzes são corrigidos no servidor: as respostas certas só aparecem depois do envio. Visitantes podem praticar;
  só o resultado de estudantes conectados é guardado e alimenta os painéis.
"""
import functools
import json
import math
import os
import random
import uuid

from flask import Blueprint, current_app, jsonify, request, send_from_directory

from . import aulas_data, contas, glossary
from .atlas_data import slugify
from .contas import fail, iso, need_user, now, text
from .db import get_db

bp = Blueprint("aulas", __name__)

LEVELS = {"introdutorio": "Introdutório", "intermediario": "Intermediário", "avancado": "Avançado"}
VIDEO_LABELS = {
    "sem_video": "Vídeo da aula ainda não disponível",
    "demonstracao": "Vídeo de demonstração (não é uma aula gravada nem tem sinais em LIBRAS)",
    "publicado": "Videoaula publicada",
}
LIBRAS_LABELS = {
    "sem_video": "Janela de LIBRAS ainda não gravada",
    "demonstracao": "Vídeo de demonstração (não é um sinal em LIBRAS)",
    "provisorio": "Janela de LIBRAS provisória, aguardando validação",
    "validado": "Janela de LIBRAS validada por pessoas surdas e especialistas",
}
QLIBRAS_LABELS = {
    "sem_video": "Esta pergunta ainda não foi gravada em LIBRAS",
    "provisorio": "Pergunta em LIBRAS provisória, aguardando validação",
    "validado": "Pergunta em LIBRAS validada por pessoas surdas e especialistas",
}
# modo → (o que aparece no enunciado, o que são as alternativas, instrução). "modelo" é a estrutura destacada no atlas 3D.
MEDIA_MODES = {
    "sinal_termo": ("sinal", "termo", "Veja o sinal em LIBRAS e escolha o termo"),
    "termo_sinal": ("termo", "sinal", "Leia o termo e escolha o sinal em LIBRAS"),
    "modelo_termo": ("modelo", "termo", "Observe a estrutura destacada no modelo 3D e escolha o termo"),
    "modelo_sinal": ("modelo", "sinal", "Observe a estrutura destacada no modelo 3D e escolha o sinal em LIBRAS"),
    "sinal_imagem": ("sinal", "imagem", "Veja o sinal em LIBRAS e escolha a imagem"),
    "imagem_sinal": ("imagem", "sinal", "Veja a imagem e escolha o sinal em LIBRAS"),
    "avatar_termo": ("avatar", "termo", "Veja o avatar 3D indicar uma região do corpo e escolha o termo"),
    "avatar_modelo": ("avatar", "modelo", "Veja o avatar 3D indicar uma região do corpo e escolha o modelo 3D com a estrutura destacada"),
    "modelo_avatar": ("modelo", "avatar", "Observe a estrutura destacada no modelo 3D e escolha a animação do avatar que indica essa região"),
}
KINDS = {"unica": "Escolha uma resposta", "multipla": "Marque todas as corretas", "verdadeiro_falso": "Verdadeiro ou falso"}
MAX_VTT = 512 * 1024
MAX_CHAPTERS, MAX_OBJECTIVES, MAX_LESSON_TERMS = 20, 8, 30
MAX_QUESTIONS, MAX_OPTIONS = 60, 8


@bp.before_request
def guard():
    return contas.csrf_guard()


# --------------------------------------------------------------- utilidades
def _int(data, key, label, lo, hi, default=None):
    v = data.get(key, default)
    if v is None:
        fail(f"Informe {label}.")
    if isinstance(v, bool) or not isinstance(v, int) or not (lo <= v <= hi):
        fail(f"{label[0].upper() + label[1:]} deve ser um número inteiro de {lo} a {hi}.")
    return v


def _bool(data, key, default=False):
    v = data.get(key, default)
    if not isinstance(v, bool):
        fail(f"O campo {key} deve ser verdadeiro ou falso.")
    return v


def _strings(data, key, label, lo, hi, item_lo, item_hi, required=True):
    v = data.get(key, [])
    if not isinstance(v, list) or len(v) > hi or (required and len(v) < lo):
        fail(f"Informe {label} (de {lo} a {hi} itens).")
    out = []
    for item in v:
        if not isinstance(item, str) or not (item_lo <= len(item.strip()) <= item_hi):
            fail(f"Cada item de {label} deve ter de {item_lo} a {item_hi} caracteres.")
        out.append(item.strip())
    return out


def _system(conn, slug):
    row = conn.execute("SELECT id, slug, name_pt FROM systems WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        fail("Sistema do corpo desconhecido.", 422)
    return row


def _unique_slug(conn, table, base):
    base = slugify(base)[:60] or "conteudo"
    slug, n = base, 2
    while conn.execute(f"SELECT 1 FROM {table} WHERE slug = ?", (slug,)).fetchone():
        slug, n = f"{base}-{n}", n + 1
    return slug


def _scope(u, alias, drafts=False):
    """Trecho de SQL com o que a pessoa pode ver: conteúdo da plataforma e o da própria instituição."""
    pub = "" if drafts else f"{alias}.published = 1 AND "
    if u is None:
        return f"{pub}{alias}.institution_id IS NULL", []
    return f"{pub}({alias}.institution_id IS NULL OR {alias}.institution_id = ?)", [u["institution_id"]]


def _origin(row):
    return "plataforma" if row["institution_id"] is None else "instituicao"


def _can_edit(row, u):
    if row["institution_id"] is None or row["institution_id"] != u["institution_id"]:
        return False
    return u["role"] == "administrador" or row["author_id"] == u["id"]


def _stamp(sec):
    sec = int(sec)
    return f"{sec // 60}:{sec % 60:02d}"


# ---------------------------------------------------------------- videoaulas
def _lesson_row(conn, slug, u, drafts=False):
    clause, args = _scope(u, "l", drafts)
    row = conn.execute(
        f"""SELECT l.*, s.slug AS system_slug, s.name_pt AS system_name
            FROM lessons l JOIN systems s ON s.id = l.system_id WHERE l.slug = ? AND {clause}""", [slug, *args]).fetchone()
    if row is None:
        fail("Videoaula não encontrada.", 404)
    return row


def _libras_payload(row):
    status = row["libras_status"]
    return {
        "status": status, "label": LIBRAS_LABELS[status], "video_url": row["libras_url"],
        "validated_by": row["libras_validated_by"],
        "validator_profile": row["libras_validator_profile"],
        "validator_label": glossary.PROFILE_LABELS.get(row["libras_validator_profile"]),
        "validated_at": row["libras_validated_at"],
    }


def _video_payload(row):
    return {"status": row["video_status"], "label": VIDEO_LABELS[row["video_status"]], "video_url": row["video_url"],
            "captions_url": row["captions_url"]}


def _quiz_of_lesson(conn, lesson_id, u):
    clause, args = _scope(u, "q")
    return conn.execute(f"SELECT q.slug, q.title FROM quizzes q WHERE q.lesson_id = ? AND {clause} ORDER BY q.id LIMIT 1",
                        [lesson_id, *args]).fetchone()


def _progress(conn, u, lesson_id):
    if u is None or u["role"] != "estudante":
        return None
    r = conn.execute("SELECT position_s, completed_at, updated_at FROM lesson_progress WHERE user_id = ? AND lesson_id = ?",
                     (u["id"], lesson_id)).fetchone()
    if r is None:
        return {"posicao_s": 0, "concluida": False, "concluida_em": None}
    return {"posicao_s": r["position_s"], "concluida": r["completed_at"] is not None, "concluida_em": r["completed_at"]}


def lesson_summary(conn, row, u):
    quiz = _quiz_of_lesson(conn, row["id"], u)
    return {
        "slug": row["slug"], "title": row["title"], "summary": row["summary"],
        "system": {"slug": row["system_slug"], "name": row["system_name"]},
        "level": row["level"], "level_label": LEVELS[row["level"]], "duration_min": row["duration_min"],
        "video": _video_payload(row), "libras": _libras_payload(row),
        "has_captions": bool(row["captions_url"]), "quiz": quiz["slug"] if quiz else None,
        "chapters": conn.execute("SELECT COUNT(*) FROM lesson_chapters WHERE lesson_id = ?", (row["id"],)).fetchone()[0],
        "origin": _origin(row), "progress": _progress(conn, u, row["id"]),
    }


def lesson_detail(conn, slug, u, drafts=False):
    row = _lesson_row(conn, slug, u, drafts)
    out = lesson_summary(conn, row, u)
    out["objectives"] = json.loads(row["objectives"])
    out["transcript"] = row["transcript"]
    out["chapters"] = [
        {"position": c["position"], "title": c["title"], "start_s": c["start_s"], "start_label": _stamp(c["start_s"]), "text": c["body"]}
        for c in conn.execute("SELECT * FROM lesson_chapters WHERE lesson_id = ? ORDER BY position", (row["id"],))]
    out["terms"] = [
        {"slug": t["slug"], "name": t["name_pt"], "sign_status": t["sign_status"], "sign_label": glossary.SIGN_LABELS[t["sign_status"]]}
        for t in conn.execute(
            """SELECT t.slug, t.name_pt, t.sign_status FROM lesson_terms lt JOIN terms t ON t.id = lt.term_id
               WHERE lt.lesson_id = ? ORDER BY t.name_pt COLLATE NOCASE""", (row["id"],))]
    quiz = _quiz_of_lesson(conn, row["id"], u)
    out["quiz"] = {"slug": quiz["slug"], "title": quiz["title"]} if quiz else None
    return out


def list_lessons(conn, u):
    clause, args = _scope(u, "l")
    rows = conn.execute(
        f"""SELECT l.*, s.slug AS system_slug, s.name_pt AS system_name FROM lessons l JOIN systems s ON s.id = l.system_id
            WHERE {clause} ORDER BY s.position, l.id""", args).fetchall()
    return [lesson_summary(conn, r, u) for r in rows]


@bp.get("/api/aulas")
def api_lessons():
    return jsonify(list_lessons(get_db(), contas.current_user()))


@bp.get("/api/aulas/<slug>")
def api_lesson(slug):
    return jsonify(lesson_detail(get_db(), slug, contas.current_user()))


@bp.post("/api/aulas/<slug>/progresso")
def api_progress(slug):
    u = need_user("estudante")
    conn = get_db()
    row = _lesson_row(conn, slug, u)
    data = contas.body()
    pos = _int(data, "posicao_s", "a posição do vídeo", 0, 86400, 0)
    old = conn.execute("SELECT completed_at FROM lesson_progress WHERE user_id = ? AND lesson_id = ?", (u["id"], row["id"])).fetchone()
    done = old["completed_at"] if old else None
    if "concluida" in data:
        flag = _bool(data, "concluida")
        done = (done or iso(now())) if flag else None
    conn.execute(
        """INSERT INTO lesson_progress (user_id, lesson_id, position_s, completed_at, updated_at) VALUES (?,?,?,?,?)
           ON CONFLICT(user_id, lesson_id) DO UPDATE SET position_s = excluded.position_s,
               completed_at = excluded.completed_at, updated_at = excluded.updated_at""",
        (u["id"], row["id"], pos, done, iso(now())))
    conn.commit()
    return jsonify(_progress(conn, u, row["id"]))


# -------------------------------------------------------------------- quizzes
def _quiz_row(conn, slug, u, drafts=False):
    clause, args = _scope(u, "q", drafts)
    row = conn.execute(
        f"""SELECT q.*, s.slug AS system_slug, s.name_pt AS system_name, l.slug AS lesson_slug, l.title AS lesson_title
            FROM quizzes q JOIN systems s ON s.id = q.system_id LEFT JOIN lessons l ON l.id = q.lesson_id
            WHERE q.slug = ? AND {clause}""", [slug, *args]).fetchone()
    if row is None:
        fail("Quiz não encontrado.", 404)
    return row


def _questions(conn, quiz_id):
    qs = conn.execute(
        """SELECT qu.*, t.slug AS term_slug, t.name_pt AS term_name FROM questions qu LEFT JOIN terms t ON t.id = qu.term_id
           WHERE qu.quiz_id = ? ORDER BY qu.position, qu.id""", (quiz_id,)).fetchall()
    out = []
    for q in qs:
        opts = conn.execute("SELECT id, text, is_correct, term_id FROM options WHERE question_id = ? ORDER BY position, id", (q["id"],)).fetchall()
        out.append((q, opts))
    return out


def _term_sign(conn, term_id):
    """Sinal do termo no glossário (com a situação dele), para mostrar na correção. None se não há vídeo."""
    if not term_id:
        return None
    t = conn.execute("SELECT sign_status, video_url, validated_by, validator_profile, validated_at FROM terms WHERE id = ?", (term_id,)).fetchone()
    if t is None or t["sign_status"] == "sem_video" or not t["video_url"]:
        return None
    return glossary.sign_payload(t)


def _term_image(conn, term_id):
    t = conn.execute("SELECT image_url, image_alt FROM terms WHERE id = ?", (term_id,)).fetchone() if term_id else None
    return {"url": t["image_url"], "alt": t["image_alt"]} if t and t["image_url"] else None


def _centroid(geometry):
    pts = []
    for g in geometry:
        if g["type"] == "ellipsoid":
            pts.append(g["c"])
        else:
            pts.extend(g.get("pts") or [])
    n = max(1, len(pts))
    return [sum(p[i] for p in pts) / n for i in range(3)]


def _tip(flex, abd, cot):
    """Ponta da mão do avatar (mesma geometria de avatar.js, braço direito)."""
    rad, sign = math.radians, -1
    fl, ab, ce = rad(flex), rad(abd), rad(-cot)
    down = (0.0, -math.cos(fl), math.sin(fl))
    u = (sign * math.sin(ab), down[1] * math.cos(ab), down[2] * math.cos(ab))
    ln = math.sqrt(sum(c * c for c in u)) or 1
    u = tuple(c / ln for c in u)
    shoulder = (sign * 0.2, 1.4, 0.0)
    elbow = tuple(shoulder[i] + u[i] * 0.28 for i in range(3))
    v = (u[0], u[1] * math.cos(ce) - u[2] * math.sin(ce), u[1] * math.sin(ce) + u[2] * math.cos(ce))
    ln = math.sqrt(sum(c * c for c in v)) or 1
    v = tuple(c / ln for c in v)
    wrist = tuple(elbow[i] + v[i] * 0.26 for i in range(3))
    return tuple(wrist[i] + v[i] * 0.17 for i in range(3))


@functools.lru_cache(maxsize=512)
def _reach(target):
    """Pose do braço que leva a mão à região do corpo (busca em grade). Se não alcança, o braço aponta na direção dela."""
    best, best_d = (4, 8, 8), 1e9
    for flex in range(-20, 171, 5):
        for abd in range(-70, 121, 5):
            for cot in range(0, 141, 10):
                tip = _tip(flex, abd, cot)
                d = sum((tip[i] - target[i]) ** 2 for i in range(3))
                if d < best_d:
                    best, best_d = (flex, abd, cot), d
    return best


def _avatar_anim(conn, term_id):
    """Animação 3D de DEMONSTRAÇÃO ligada ao termo: o avatar leva a mão até a região do corpo da estrutura dele.
    Não é um sinal em LIBRAS; usa o mesmo formato em que os sinais reais entrarão depois de validados."""
    st = _term_structure(conn, term_id)
    g = json.loads(conn.execute("SELECT geometry FROM structures WHERE id = ?", (st["id"],)).fetchone()[0])
    cx, cy, cz = _centroid(g)
    flex, abd, cot = _reach((round(cx, 3), round(cy, 3), round(max(cz, 0.0) + 0.09, 3)))
    rest = {"flex": 4, "abd": 8, "cot": 8, "giro": 0, "curl": 0.5}
    at = lambda t, **kw: {"t": t, **{**rest, "flex": flex, "abd": abd, "cot": cot, "curl": 0.1, **kw}}  # noqa: E731
    return {
        "titulo": "Animação 3D de demonstração", "nao_e_sinal": True, "licenca": "CC0-1.0", "autor": "Equipe AnatomiLibras",
        "aviso": "Movimento de demonstração que indica uma região do corpo. NÃO é um sinal em LIBRAS.",
        "descricao": "O avatar levanta o braço direito e leva a mão até uma região do corpo.",
        "canais": ["flex", "abd", "cot", "giro", "curl"], "unidades": "graus; curl de 0 (mão aberta) a 1 (mão fechada)",
        "quadros": [{"t": 0.0, **rest}, at(1.2), at(2.0, flex=flex + 5), at(2.8), at(3.6), {"t": 4.8, **rest}],
    }


def _term_structure(conn, term_id):
    return conn.execute("SELECT id, slug, system_id FROM structures WHERE term_id = ? ORDER BY position LIMIT 1", (term_id,)).fetchone() if term_id else None


def _anon_model(conn, term_id):
    """Modelo 3D do sistema com a estrutura do termo para destacar. Nomes e códigos anonimizados: nada revela a resposta."""
    st = _term_structure(conn, term_id)
    rows = conn.execute("SELECT id, color, geometry FROM structures WHERE system_id = ? ORDER BY position", (st["system_id"],)).fetchall()
    return {"target": f"e{st['id']}", "structures": [{"slug": f"e{r['id']}", "name": "Estrutura", "color": r["color"], "geometry": json.loads(r["geometry"])} for r in rows]}


def _media_of(conn, term_id, kind):
    """Mídia de um termo para as perguntas de associação: 'sinal' (vídeo + situação) ou 'imagem'."""
    if kind == "sinal":
        s = _term_sign(conn, term_id)
        return {"type": "video", "url": s["video_url"], "label": s["label"], "status": s["status"]} if s else None
    if kind == "modelo":
        return {"type": "modelo", "url": None, "label": "Modelo 3D com a estrutura destacada"} if _term_structure(conn, term_id) else None
    if kind == "avatar":
        return {"type": "avatar", "url": None, "label": "Animação 3D do avatar (demonstração)"} if _term_structure(conn, term_id) else None
    if kind == "termo":
        t = conn.execute("SELECT name_pt FROM terms WHERE id = ?", (term_id,)).fetchone()
        return {"type": "texto", "url": None, "label": t["name_pt"]} if t else None
    i = _term_image(conn, term_id)
    return {"type": "imagem", "url": i["url"], "label": i["alt"]} if i else None


def _question_libras(q):
    status = q["libras_status"]
    return {"status": status, "label": QLIBRAS_LABELS[status], "video_url": q["libras_url"],
            "validated_by": q["libras_validated_by"], "validator_label": glossary.PROFILE_LABELS.get(q["libras_validator_profile"])}


def quiz_summary(conn, row, u):
    out = {
        "slug": row["slug"], "title": row["title"], "description": row["description"],
        "system": {"slug": row["system_slug"], "name": row["system_name"]},
        "lesson": {"slug": row["lesson_slug"], "title": row["lesson_title"]} if row["lesson_slug"] else None,
        "pass_percent": row["pass_percent"], "shuffle": bool(row["shuffle"]), "origin": _origin(row),
        "question_count": conn.execute("SELECT COUNT(*) FROM questions WHERE quiz_id = ?", (row["id"],)).fetchone()[0],
        "mine": None,
    }
    if u is not None and u["role"] == "estudante":
        r = conn.execute("SELECT COUNT(*) AS n, MAX(100 * score / max_score) AS best, MAX(passed) AS passed FROM attempts WHERE user_id = ? AND quiz_id = ?",
                         (u["id"], row["id"])).fetchone()
        out["mine"] = {"attempts": r["n"], "best_percent": r["best"], "passed": bool(r["passed"])} if r["n"] else {"attempts": 0, "best_percent": None, "passed": False}
    return out


def quiz_detail(conn, slug, u, with_answers=False, drafts=False):
    """Perguntas do quiz. As respostas certas só saem com with_answers (exportação estática e edição)."""
    row = _quiz_row(conn, slug, u, drafts)
    out = quiz_summary(conn, row, u)
    out["questions"] = []
    for q, opts in _questions(conn, row["id"]):
        item = {"id": q["id"], "kind": q["kind"], "kind_label": KINDS[q["kind"]], "prompt": q["prompt"],
                "options": [{"id": o["id"], "text": o["text"]} for o in opts], "libras": _question_libras(q)}
        if q["media_mode"] != "texto":
            first, other, label = MEDIA_MODES[q["media_mode"]]
            base = f"api/quizzes/{row['slug']}/perguntas/{q['id']}"
            pm = _media_of(conn, q["term_id"], first)
            if pm and first in ("modelo", "avatar"):
                pm["url"] = f"{base}/{first}"
            elif pm and first in ("sinal", "imagem") and not with_answers:
                pm["url"] = f"{base}/midia"
            item["media_mode"] = q["media_mode"]
            item["media_label"] = label
            item["prompt_media"] = None if first == "termo" else pm   # o próprio enunciado já traz o termo
            opts_out = []
            for n, o in enumerate(opts, 1):
                if other == "termo":
                    opts_out.append({"id": o["id"], "text": o["text"], "media": None})
                    continue
                m = _media_of(conn, o["term_id"], other)
                if m and other in ("modelo", "avatar"):
                    m["url"] = f"{base}/opcoes/{o['id']}/{other}"
                elif m and not with_answers:
                    m["url"] = f"{base}/opcoes/{o['id']}/midia"
                if m and m["type"] == "imagem":
                    m["label"] = f"Imagem da opção {n}"
                opts_out.append({"id": o["id"], "text": f"Opção {n}", "media": m})
            item["options"] = opts_out
            if with_answers:
                item["option_names"] = {str(o["id"]): o["text"] for o in opts}
                item["term_image"] = _term_image(conn, q["term_id"])
        if q["show_sign"]:
            sign = _term_sign(conn, q["term_id"])
            if sign:  # nas rotas públicas o vídeo vem por uma rota própria, para a URL não revelar o termo
                sign["video_url"] = sign["video_url"] if with_answers else f"api/quizzes/{row['slug']}/perguntas/{q['id']}/sinal"
                item["sign_prompt"] = {"status": sign["status"], "label": sign["label"], "video_url": sign["video_url"]}
        if with_answers:
            item["show_sign"] = bool(q["show_sign"])
            item["term_sign"] = _term_sign(conn, q["term_id"])
            item["correct"] = [o["id"] for o in opts if o["is_correct"]]
            item["explanation"] = q["explanation"]
            item["term"] = {"slug": q["term_slug"], "name": q["term_name"]} if q["term_slug"] else None
        out["questions"].append(item)
    return out


def grade(conn, row, answers):
    """Corrige as respostas. Cada pergunta vale 1 ponto, tudo ou nada (sem pontos parciais)."""
    if not isinstance(answers, dict):
        fail("Envie as respostas em 'respostas': {id da pergunta: [ids das opções]}.", 422)
    questions = _questions(conn, row["id"])
    by_id = {str(q["id"]): (q, opts) for q, opts in questions}
    for key in answers:
        if key not in by_id:
            fail("Há resposta para uma pergunta que não pertence a este quiz.", 422)
    detail, score = [], 0
    for q, opts in questions:
        chosen = answers.get(str(q["id"]), [])
        if not isinstance(chosen, list) or any(isinstance(c, bool) or not isinstance(c, int) for c in chosen):
            fail("As opções escolhidas devem ser uma lista de números.", 422)
        valid = {o["id"] for o in opts}
        if not set(chosen) <= valid:
            fail("Há opção escolhida que não pertence à pergunta.", 422)
        correct = {o["id"] for o in opts if o["is_correct"]}
        if q["kind"] != "multipla" and len(chosen) > 1:
            fail("Esta pergunta aceita só uma opção.", 422)
        ok = bool(chosen) and set(chosen) == correct
        score += ok
        detail.append({
            "id": q["id"], "correct": ok, "blank": not chosen, "chosen": sorted(set(chosen)), "right": sorted(correct),
            "explanation": q["explanation"],
            "term": {"slug": q["term_slug"], "name": q["term_name"]} if q["term_slug"] else None,
            "sign": _term_sign(conn, q["term_id"]),
        })
        if q["media_mode"] != "texto":
            detail[-1]["option_names"] = {str(o["id"]): o["text"] for o in opts}
            detail[-1]["image"] = _term_image(conn, q["term_id"])
    return score, len(questions), detail


@bp.get("/api/quizzes")
def api_quizzes():
    conn, u = get_db(), contas.current_user()
    clause, args = _scope(u, "q")
    rows = conn.execute(
        f"""SELECT q.*, s.slug AS system_slug, s.name_pt AS system_name, l.slug AS lesson_slug, l.title AS lesson_title
            FROM quizzes q JOIN systems s ON s.id = q.system_id LEFT JOIN lessons l ON l.id = q.lesson_id
            WHERE {clause} ORDER BY s.position, q.id""", args).fetchall()
    return jsonify([quiz_summary(conn, r, u) for r in rows])


@bp.get("/api/quizzes/<slug>")
def api_quiz(slug):
    return jsonify(quiz_detail(get_db(), slug, contas.current_user()))


def _send_media(url):
    if url.startswith("/media/"):
        resp = send_from_directory(current_app.config["UPLOAD_DIR"], os.path.basename(url), conditional=True)
    else:
        resp = send_from_directory(current_app.static_folder, url.replace("/static/", "", 1).lstrip("/"), conditional=True)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.get("/api/quizzes/<slug>/perguntas/<int:qid>/midia")
def question_media(slug, qid):
    """Sinal ou imagem do enunciado de uma pergunta de associação (rota própria: o endereço não revela o termo)."""
    conn, u = get_db(), contas.current_user()
    row = _quiz_row(conn, slug, u)
    q = conn.execute("SELECT * FROM questions WHERE id = ? AND quiz_id = ? AND media_mode != 'texto'", (qid, row["id"])).fetchone()
    first = MEDIA_MODES[q["media_mode"]][0] if q else None
    m = _media_of(conn, q["term_id"], first) if first in ("sinal", "imagem") else None
    if m is None:
        fail("Mídia não encontrada.", 404)
    return _send_media(m["url"])


def _json_media(kind, conn, term_id):
    if term_id is None or _term_structure(conn, term_id) is None:
        fail("Mídia 3D não encontrada.", 404)
    resp = jsonify(_anon_model(conn, term_id) if kind == "modelo" else _avatar_anim(conn, term_id))
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.get("/api/quizzes/<slug>/perguntas/<int:qid>/<any(modelo,avatar):kind>")
def question_3d(slug, qid, kind):
    """Modelo 3D anonimizado ou animação do avatar do enunciado (a estrutura destacada / a região indicada)."""
    conn, u = get_db(), contas.current_user()
    row = _quiz_row(conn, slug, u)
    q = conn.execute("SELECT * FROM questions WHERE id = ? AND quiz_id = ? AND media_mode != 'texto'", (qid, row["id"])).fetchone()
    if q is None or MEDIA_MODES[q["media_mode"]][0] != kind:
        fail("Mídia 3D não encontrada.", 404)
    return _json_media(kind, conn, q["term_id"])


@bp.get("/api/quizzes/<slug>/perguntas/<int:qid>/opcoes/<int:oid>/<any(modelo,avatar):kind>")
def option_3d(slug, qid, oid, kind):
    conn, u = get_db(), contas.current_user()
    row = _quiz_row(conn, slug, u)
    q = conn.execute("SELECT * FROM questions WHERE id = ? AND quiz_id = ? AND media_mode != 'texto'", (qid, row["id"])).fetchone()
    if q is None or MEDIA_MODES[q["media_mode"]][1] != kind:
        fail("Mídia 3D não encontrada.", 404)
    o = conn.execute("SELECT term_id FROM options WHERE id = ? AND question_id = ?", (oid, qid)).fetchone()
    if o is None:
        fail("Mídia 3D não encontrada.", 404)
    return _json_media(kind, conn, o["term_id"])


@bp.get("/api/quizzes/<slug>/perguntas/<int:qid>/opcoes/<int:oid>/midia")
def option_media(slug, qid, oid):
    conn, u = get_db(), contas.current_user()
    row = _quiz_row(conn, slug, u)
    q = conn.execute("SELECT * FROM questions WHERE id = ? AND quiz_id = ? AND media_mode != 'texto'", (qid, row["id"])).fetchone()
    o = conn.execute("SELECT term_id FROM options WHERE id = ? AND question_id = ?", (oid, qid)).fetchone() if q else None
    other = MEDIA_MODES[q["media_mode"]][1] if q else None
    m = _media_of(conn, o["term_id"], other) if o and other in ("sinal", "imagem") else None
    if m is None:
        fail("Mídia não encontrada.", 404)
    return _send_media(m["url"])


@bp.get("/api/quizzes/<slug>/perguntas/<int:qid>/sinal")
def question_sign(slug, qid):
    """Vídeo do sinal de uma pergunta "reconheça o sinal". Vai por esta rota para o endereço não revelar a resposta."""
    conn, u = get_db(), contas.current_user()
    row = _quiz_row(conn, slug, u)
    q = conn.execute("SELECT * FROM questions WHERE id = ? AND quiz_id = ? AND show_sign = 1", (qid, row["id"])).fetchone()
    sign = _term_sign(conn, q["term_id"]) if q else None
    if sign is None:
        fail("Sinal não encontrado.", 404)
    return _send_media(sign["video_url"])


@bp.post("/api/quizzes/<slug>/responder")
def api_answer(slug):
    conn, u = get_db(), contas.current_user()
    row = _quiz_row(conn, slug, u)
    data = contas.body()
    score, top, detail = grade(conn, row, data.get("respostas"))
    if top == 0:
        fail("Este quiz ainda não tem perguntas.", 409)
    percent = round(100 * score / top)
    passed = percent >= row["pass_percent"]
    saved, reason = False, None
    if u is None:
        reason = "Entre na sua conta de estudante para guardar o resultado. Você pode praticar à vontade sem conta."
    elif u["role"] != "estudante":
        reason = "Resultado não guardado: só estudantes têm o desempenho registrado. Você está vendo a correção como pré-visualização."
    else:
        answers = json.dumps([{"q": d["id"], "ok": d["correct"]} for d in detail], separators=(",", ":"))
        cur = conn.execute("INSERT INTO attempts (user_id, quiz_id, score, max_score, passed, answers, at) VALUES (?,?,?,?,?,?,?)",
                           (u["id"], row["id"], score, top, int(passed), answers, iso(now())))
        conn.execute("INSERT INTO results (user_id, activity, theme, score, max_score, at) VALUES (?,?,?,?,?,?)",
                     (u["id"], row["title"][:120], row["system_slug"], score, top, iso(now())))
        conn.commit()
        saved = True
    return jsonify(
        summary={"score": score, "max": top, "percent": percent, "passed": passed, "pass_percent": row["pass_percent"],
                 "saved": saved, "not_saved_reason": reason},
        questions=detail), 200


@bp.get("/api/quizzes/<slug>/tentativas")
def api_attempts(slug):
    u = need_user("estudante")
    conn = get_db()
    row = _quiz_row(conn, slug, u)
    rows = conn.execute("SELECT * FROM attempts WHERE user_id = ? AND quiz_id = ? ORDER BY at DESC, id DESC LIMIT 20", (u["id"], row["id"]))
    return jsonify([{"id": r["id"], "score": r["score"], "max": r["max_score"], "percent": round(100 * r["score"] / r["max_score"]),
                     "passed": bool(r["passed"]), "at": r["at"]} for r in rows])


# -------------------------------------------------------- gestão (professor/admin)
def staff():
    return need_user("professor", "administrador")


def _editable_lesson(conn, slug, u):
    row = conn.execute("SELECT * FROM lessons WHERE slug = ?", (slug,)).fetchone()
    visible = row is not None and (row["institution_id"] is None or row["institution_id"] == u["institution_id"])
    if not visible:
        fail("Videoaula não encontrada.", 404)
    if row["institution_id"] is None:
        fail("O conteúdo da plataforma é somente leitura.", 403)
    if not _can_edit(row, u):
        fail("Você só pode editar as videoaulas que criou. O administrador edita todas da instituição.", 403)
    return row


def _editable_quiz(conn, slug, u):
    row = conn.execute("SELECT * FROM quizzes WHERE slug = ?", (slug,)).fetchone()
    visible = row is not None and (row["institution_id"] is None or row["institution_id"] == u["institution_id"])
    if not visible:
        fail("Quiz não encontrado.", 404)
    if row["institution_id"] is None:
        fail("O conteúdo da plataforma é somente leitura.", 403)
    if not _can_edit(row, u):
        fail("Você só pode editar os quizzes que criou. O administrador edita todos da instituição.", 403)
    return row


def _parse_lesson(conn, data):
    title = text(data, "titulo", "o título", 3, 140)
    summary = text(data, "resumo", "o resumo", 10, 600)
    system = _system(conn, data.get("sistema"))
    level = data.get("nivel", "introdutorio")
    if level not in LEVELS:
        fail("Nível inválido: use introdutorio, intermediario ou avancado.", 422)
    minutes = _int(data, "duracao_min", "a duração em minutos", 1, 240, 5)
    objectives = _strings(data, "objetivos", "os objetivos de aprendizagem", 1, MAX_OBJECTIVES, 3, 200)
    raw = data.get("capitulos")
    if not isinstance(raw, list) or not (1 <= len(raw) <= MAX_CHAPTERS):
        fail(f"Informe de 1 a {MAX_CHAPTERS} capítulos.")
    chapters, last = [], 0
    for c in raw:
        if not isinstance(c, dict):
            fail("Cada capítulo deve ter título, texto e início.")
        start = _int(c, "inicio_s", "o início do capítulo (em segundos)", 0, 86400, 0)
        if start < last:
            fail("Os inícios dos capítulos devem estar em ordem crescente.", 422)
        last = start
        chapters.append((text(c, "titulo", "o título do capítulo", 2, 120), text(c, "texto", "o texto do capítulo", 5, 2000), start))
    terms = data.get("termos", [])
    if not isinstance(terms, list) or len(terms) > MAX_LESSON_TERMS or not all(isinstance(t, str) for t in terms):
        fail("Os termos devem ser uma lista de códigos do glossário.")
    term_ids = []
    for slug in dict.fromkeys(terms):
        r = conn.execute("SELECT id FROM terms WHERE slug = ?", (slug,)).fetchone()
        if r is None:
            fail(f"Termo do glossário não encontrado: {slug}.", 422)
        term_ids.append(r["id"])
    transcript = text(data, "transcricao", "a transcrição", 5, 20000, required=False) or aulas_data.transcript([(t, b) for t, b, _ in chapters])
    return {"title": title, "summary": summary, "system_id": system["id"], "level": level, "minutes": minutes,
            "objectives": objectives, "chapters": chapters, "term_ids": term_ids, "transcript": transcript,
            "published": _bool(data, "publicada", False)}


def _save_children(conn, lesson_id, p):
    conn.execute("DELETE FROM lesson_chapters WHERE lesson_id = ?", (lesson_id,))
    conn.execute("DELETE FROM lesson_terms WHERE lesson_id = ?", (lesson_id,))
    for i, (t, b, s) in enumerate(p["chapters"], 1):
        conn.execute("INSERT INTO lesson_chapters (lesson_id, position, title, start_s, body) VALUES (?,?,?,?,?)", (lesson_id, i, t, s, b))
    for tid in p["term_ids"]:
        conn.execute("INSERT INTO lesson_terms (lesson_id, term_id) VALUES (?,?)", (lesson_id, tid))


def _staff_lesson(conn, row, u):
    out = lesson_detail(conn, row["slug"], u, drafts=True)
    out["published"] = bool(row["published"])
    out["can_edit"] = _can_edit(row, u)
    return out


@bp.get("/api/conteudo/aulas")
def manage_lessons():
    u, conn = staff(), get_db()
    clause, args = _scope(u, "l", drafts=True)
    rows = conn.execute(
        f"""SELECT l.*, s.slug AS system_slug, s.name_pt AS system_name FROM lessons l JOIN systems s ON s.id = l.system_id
            WHERE {clause} ORDER BY l.institution_id IS NOT NULL DESC, l.id DESC""", args).fetchall()
    return jsonify([{**lesson_summary(conn, r, u), "published": bool(r["published"]), "can_edit": _can_edit(r, u)} for r in rows])


@bp.post("/api/conteudo/aulas")
def create_lesson():
    u, conn = staff(), get_db()
    p = _parse_lesson(conn, contas.body())
    slug = _unique_slug(conn, "lessons", p["title"])
    stamp = iso(now())
    cur = conn.execute(
        """INSERT INTO lessons (slug, title, summary, system_id, level, duration_min, objectives, transcript, institution_id,
                                author_id, published, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (slug, p["title"], p["summary"], p["system_id"], p["level"], p["minutes"], json.dumps(p["objectives"], ensure_ascii=False),
         p["transcript"], u["institution_id"], u["id"], int(p["published"]), stamp, stamp))
    _save_children(conn, cur.lastrowid, p)
    conn.commit()
    row = conn.execute("SELECT * FROM lessons WHERE id = ?", (cur.lastrowid,)).fetchone()
    resp = jsonify(_staff_lesson(conn, row, u))
    resp.status_code = 201
    return resp


@bp.get("/api/conteudo/aulas/<slug>")
def manage_lesson(slug):
    u, conn = staff(), get_db()
    row = conn.execute("SELECT * FROM lessons WHERE slug = ?", (slug,)).fetchone()
    if row is None or not (row["institution_id"] is None or row["institution_id"] == u["institution_id"]):
        fail("Videoaula não encontrada.", 404)
    return jsonify(_staff_lesson(conn, row, u))


@bp.put("/api/conteudo/aulas/<slug>")
def update_lesson(slug):
    u, conn = staff(), get_db()
    row = _editable_lesson(conn, slug, u)
    p = _parse_lesson(conn, contas.body())
    conn.execute(
        """UPDATE lessons SET title=?, summary=?, system_id=?, level=?, duration_min=?, objectives=?, transcript=?, published=?, updated_at=?
           WHERE id = ?""",
        (p["title"], p["summary"], p["system_id"], p["level"], p["minutes"], json.dumps(p["objectives"], ensure_ascii=False),
         p["transcript"], int(p["published"]), iso(now()), row["id"]))
    _save_children(conn, row["id"], p)
    conn.commit()
    return jsonify(_staff_lesson(conn, conn.execute("SELECT * FROM lessons WHERE id = ?", (row["id"],)).fetchone(), u))


@bp.delete("/api/conteudo/aulas/<slug>")
def delete_lesson(slug):
    u, conn = staff(), get_db()
    row = _editable_lesson(conn, slug, u)
    urls = [row["video_url"], row["captions_url"], row["libras_url"]]
    conn.execute("DELETE FROM lessons WHERE id = ?", (row["id"],))
    conn.commit()
    for url in urls:
        glossary._remove_media(url)
    return jsonify(ok=True)


def _touch(conn, lesson_id, **fields):
    fields["updated_at"] = iso(now())
    cols = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(f"UPDATE lessons SET {cols} WHERE id = ?", [*fields.values(), lesson_id])
    conn.commit()


@bp.post("/api/conteudo/aulas/<slug>/video")
def upload_lesson_video(slug):
    u, conn = staff(), get_db()
    row = _editable_lesson(conn, slug, u)
    url = glossary.save_upload("video")
    glossary._remove_media(row["video_url"])
    _touch(conn, row["id"], video_url=url, video_status="publicado")
    return jsonify(_staff_lesson(conn, conn.execute("SELECT * FROM lessons WHERE id = ?", (row["id"],)).fetchone(), u))


@bp.delete("/api/conteudo/aulas/<slug>/video")
def delete_lesson_video(slug):
    u, conn = staff(), get_db()
    row = _editable_lesson(conn, slug, u)
    glossary._remove_media(row["video_url"])
    glossary._remove_media(row["captions_url"])
    _touch(conn, row["id"], video_url=None, video_status="sem_video", captions_url=None)
    return jsonify(_staff_lesson(conn, conn.execute("SELECT * FROM lessons WHERE id = ?", (row["id"],)).fetchone(), u))


def _save_vtt():
    f = request.files.get("file")
    if f is None or not f.filename:
        fail("Envie um arquivo de legendas no campo 'file'.", 400)
    raw = f.stream.read(MAX_VTT + 1)
    if len(raw) > MAX_VTT:
        fail("O arquivo de legendas passa de 512 KB.", 413)
    try:
        body = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        fail("Salve as legendas em UTF-8.", 415)
    if not body.startswith("WEBVTT") or "-->" not in body:
        fail("Formato inválido. Envie legendas em WebVTT (arquivo .vtt que começa com WEBVTT e tem tempos).", 415)
    name = f"{uuid.uuid4().hex}.vtt"
    with open(os.path.join(current_app.config["UPLOAD_DIR"], name), "w", encoding="utf-8") as out:
        out.write(body)
    return f"/media/{name}"


@bp.post("/api/conteudo/aulas/<slug>/legendas")
def upload_captions(slug):
    u, conn = staff(), get_db()
    row = _editable_lesson(conn, slug, u)
    if not row["video_url"]:
        fail("Envie o vídeo da aula antes das legendas.", 409)
    url = _save_vtt()
    glossary._remove_media(row["captions_url"])
    _touch(conn, row["id"], captions_url=url)
    return jsonify(_staff_lesson(conn, conn.execute("SELECT * FROM lessons WHERE id = ?", (row["id"],)).fetchone(), u))


@bp.delete("/api/conteudo/aulas/<slug>/legendas")
def delete_captions(slug):
    u, conn = staff(), get_db()
    row = _editable_lesson(conn, slug, u)
    glossary._remove_media(row["captions_url"])
    _touch(conn, row["id"], captions_url=None)
    return jsonify(_staff_lesson(conn, conn.execute("SELECT * FROM lessons WHERE id = ?", (row["id"],)).fetchone(), u))


def _validation(u, data):
    """Estado da janela de LIBRAS. Só o administrador pode marcar como validada, informando quem validou."""
    state = data.get("estado", "provisorio")
    if state not in ("provisorio", "validado"):
        fail("Estado inválido: use provisorio ou validado.", 422)
    if state == "provisorio":
        return "provisorio", None, None, None
    if u["role"] != "administrador":
        fail("Só o administrador da instituição registra a validação da janela de LIBRAS.", 403)
    by = text(data, "validado_por", "o nome de quem validou", 2, 120)
    profile = data.get("perfil_validador")
    if profile not in glossary.PROFILE_LABELS:
        fail("Informe o perfil de quem validou: pessoa_surda, especialista_libras ou ambos.", 422)
    return "validado", by, profile, iso(now())


@bp.post("/api/conteudo/aulas/<slug>/libras")
def upload_libras(slug):
    u, conn = staff(), get_db()
    row = _editable_lesson(conn, slug, u)
    state, by, profile, at = _validation(u, request.form)
    url = glossary.save_upload("video")
    glossary._remove_media(row["libras_url"])
    _touch(conn, row["id"], libras_url=url, libras_status=state, libras_validated_by=by, libras_validator_profile=profile, libras_validated_at=at)
    return jsonify(_staff_lesson(conn, conn.execute("SELECT * FROM lessons WHERE id = ?", (row["id"],)).fetchone(), u))


@bp.put("/api/conteudo/aulas/<slug>/libras")
def update_libras(slug):
    u, conn = staff(), get_db()
    row = _editable_lesson(conn, slug, u)
    if not row["libras_url"]:
        fail("Envie o vídeo da janela de LIBRAS antes de definir o estado.", 409)
    state, by, profile, at = _validation(u, contas.body())
    _touch(conn, row["id"], libras_status=state, libras_validated_by=by, libras_validator_profile=profile, libras_validated_at=at)
    return jsonify(_staff_lesson(conn, conn.execute("SELECT * FROM lessons WHERE id = ?", (row["id"],)).fetchone(), u))


@bp.delete("/api/conteudo/aulas/<slug>/libras")
def delete_libras(slug):
    u, conn = staff(), get_db()
    row = _editable_lesson(conn, slug, u)
    glossary._remove_media(row["libras_url"])
    _touch(conn, row["id"], libras_url=None, libras_status="sem_video", libras_validated_by=None,
           libras_validator_profile=None, libras_validated_at=None)
    return jsonify(_staff_lesson(conn, conn.execute("SELECT * FROM lessons WHERE id = ?", (row["id"],)).fetchone(), u))


# ---- gestão de quizzes
def _staff_quiz(conn, row, u):
    out = quiz_detail(conn, row["slug"], u, with_answers=True, drafts=True)
    out["published"] = bool(row["published"])
    out["can_edit"] = _can_edit(row, u)
    return out


def _parse_quiz(conn, u, data):
    title = text(data, "titulo", "o título", 3, 120)
    description = text(data, "descricao", "a descrição", 5, 600)
    system = _system(conn, data.get("sistema"))
    lesson_id = None
    if data.get("aula"):
        lesson = conn.execute("SELECT id, institution_id FROM lessons WHERE slug = ?", (data["aula"],)).fetchone()
        if lesson is None or not (lesson["institution_id"] is None or lesson["institution_id"] == u["institution_id"]):
            fail("Videoaula não encontrada para vincular ao quiz.", 422)
        lesson_id = lesson["id"]
    return {"title": title, "description": description, "system_id": system["id"], "lesson_id": lesson_id,
            "pass": _int(data, "aprovacao", "a nota de aprovação (%)", 0, 100, 60), "shuffle": int(_bool(data, "embaralhar", True)),
            "published": _bool(data, "publicado", False)}


@bp.get("/api/conteudo/quizzes")
def manage_quizzes():
    u, conn = staff(), get_db()
    clause, args = _scope(u, "q", drafts=True)
    rows = conn.execute(
        f"""SELECT q.*, s.slug AS system_slug, s.name_pt AS system_name, l.slug AS lesson_slug, l.title AS lesson_title
            FROM quizzes q JOIN systems s ON s.id = q.system_id LEFT JOIN lessons l ON l.id = q.lesson_id
            WHERE {clause} ORDER BY q.institution_id IS NOT NULL DESC, q.id DESC""", args).fetchall()
    return jsonify([{**quiz_summary(conn, r, u), "published": bool(r["published"]), "can_edit": _can_edit(r, u)} for r in rows])


@bp.post("/api/conteudo/quizzes")
def create_quiz():
    u, conn = staff(), get_db()
    p = _parse_quiz(conn, u, contas.body())
    if p["published"]:
        fail("Adicione perguntas antes de publicar o quiz.", 409)
    slug = _unique_slug(conn, "quizzes", p["title"])
    stamp = iso(now())
    cur = conn.execute(
        """INSERT INTO quizzes (slug, title, description, system_id, lesson_id, pass_percent, shuffle, institution_id, author_id,
                                published, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (slug, p["title"], p["description"], p["system_id"], p["lesson_id"], p["pass"], p["shuffle"], u["institution_id"], u["id"], 0, stamp, stamp))
    conn.commit()
    resp = jsonify(_staff_quiz(conn, conn.execute("SELECT * FROM quizzes WHERE id = ?", (cur.lastrowid,)).fetchone(), u))
    resp.status_code = 201
    return resp


@bp.get("/api/conteudo/quizzes/<slug>")
def manage_quiz(slug):
    u, conn = staff(), get_db()
    row = conn.execute("SELECT * FROM quizzes WHERE slug = ?", (slug,)).fetchone()
    if row is None or not (row["institution_id"] is None or row["institution_id"] == u["institution_id"]):
        fail("Quiz não encontrado.", 404)
    return jsonify(_staff_quiz(conn, row, u))


@bp.put("/api/conteudo/quizzes/<slug>")
def update_quiz(slug):
    u, conn = staff(), get_db()
    row = _editable_quiz(conn, slug, u)
    p = _parse_quiz(conn, u, contas.body())
    if p["published"] and conn.execute("SELECT COUNT(*) FROM questions WHERE quiz_id = ?", (row["id"],)).fetchone()[0] == 0:
        fail("Adicione perguntas antes de publicar o quiz.", 409)
    conn.execute("UPDATE quizzes SET title=?, description=?, system_id=?, lesson_id=?, pass_percent=?, shuffle=?, published=?, updated_at=? WHERE id=?",
                 (p["title"], p["description"], p["system_id"], p["lesson_id"], p["pass"], p["shuffle"], int(p["published"]), iso(now()), row["id"]))
    conn.commit()
    return jsonify(_staff_quiz(conn, conn.execute("SELECT * FROM quizzes WHERE id = ?", (row["id"],)).fetchone(), u))


@bp.delete("/api/conteudo/quizzes/<slug>")
def delete_quiz(slug):
    u, conn = staff(), get_db()
    row = _editable_quiz(conn, slug, u)
    for r in conn.execute("SELECT libras_url FROM questions WHERE quiz_id = ?", (row["id"],)):
        glossary._remove_media(r["libras_url"])
    conn.execute("DELETE FROM quizzes WHERE id = ?", (row["id"],))
    conn.commit()
    return jsonify(ok=True)


def _parse_question(conn, data):
    kind = data.get("tipo")
    mode = data.get("midia", "texto")
    if mode != "texto" and mode not in MEDIA_MODES:
        fail("Tipo de pergunta inválido: use " + ", ".join(MEDIA_MODES) + ".", 422)
    if mode != "texto":
        kind = "unica"
    if kind not in KINDS:
        fail("Tipo de pergunta inválido: use unica, multipla ou verdadeiro_falso.", 422)
    prompt = text(data, "enunciado", "o enunciado", 5, 500)
    explanation = text(data, "explicacao", "a explicação da resposta", 5, 800)
    term_id = None
    if data.get("termo"):
        t = conn.execute("SELECT id FROM terms WHERE slug = ?", (data["termo"],)).fetchone()
        if t is None:
            fail("Termo do glossário não encontrado.", 422)
        term_id = t["id"]
    show_sign = data.get("mostrar_sinal", False)
    if not isinstance(show_sign, bool):
        fail("'mostrar_sinal' deve ser verdadeiro ou falso.", 422)
    if show_sign:
        if term_id is None:
            fail("Para mostrar o sinal na pergunta, escolha o termo do glossário.", 422)
        sign = _term_sign(conn, term_id)
        if sign is None or sign["status"] == "demonstracao":
            fail("Esse termo ainda não tem um sinal enviado (provisório ou validado). Vídeo de demonstração não pode ser usado como pergunta.", 422)
    if mode != "texto":
        if term_id is None:
            fail("Escolha o termo da resposta certa (o sinal e a imagem dele serão usados).", 422)
        others = data.get("distratores")
        if not isinstance(others, list) or not (1 <= len(others) <= MAX_OPTIONS - 1) or len(set(others)) != len(others):
            fail(f"Escolha de 1 a {MAX_OPTIONS - 1} termos diferentes como alternativas erradas.", 422)
        main = conn.execute("SELECT slug FROM terms WHERE id = ?", (term_id,)).fetchone()["slug"]
        if main in others:
            fail("O termo certo não pode estar entre as alternativas erradas.", 422)
        options = []
        for slug_ in [main, *others]:
            t = conn.execute("SELECT id, name_pt FROM terms WHERE slug = ?", (slug_,)).fetchone()
            if t is None:
                fail("Termo do glossário não encontrado entre as alternativas.", 422)
            first, other, _ = MEDIA_MODES[mode]
            need = {first if slug_ == main else other}
            if not all(_media_of(conn, t["id"], k) for k in need if k != "termo"):
                names = {"sinal": "sinal", "imagem": "imagem", "modelo": "estrutura no atlas 3D"}
                fail(f"O termo “{t['name_pt']}” precisa ter {names[next(iter(need))]} no glossário para entrar nesta pergunta.", 422)
            options.append((t["name_pt"], slug_ == main, t["id"]))
        random.shuffle(options)   # a resposta certa não fica sempre na primeira posição
        return kind, prompt, explanation, term_id, options, 0, mode
    if kind == "verdadeiro_falso":
        value = data.get("verdadeiro")
        if not isinstance(value, bool):
            fail("Informe se a afirmação é verdadeira (verdadeiro: true ou false).", 422)
        options = [("Verdadeiro", value), ("Falso", not value)]
    else:
        raw = data.get("opcoes")
        if not isinstance(raw, list) or not (2 <= len(raw) <= MAX_OPTIONS):
            fail(f"Informe de 2 a {MAX_OPTIONS} opções.", 422)
        options = []
        for o in raw:
            if not isinstance(o, dict) or not isinstance(o.get("texto"), str) or not (1 <= len(o["texto"].strip()) <= 200) \
                    or not isinstance(o.get("correta", False), bool):
                fail("Cada opção precisa de 'texto' (1 a 200 caracteres) e 'correta' (verdadeiro ou falso).", 422)
            options.append((o["texto"].strip(), bool(o.get("correta", False))))
        if len({t.lower() for t, _ in options}) != len(options):
            fail("As opções não podem se repetir.", 422)
        right = sum(1 for _, c in options if c)
        if kind == "unica" and right != 1:
            fail("Pergunta de escolha única precisa de exatamente 1 opção correta.", 422)
        if kind == "multipla" and not (1 <= right < len(options)):
            fail("Pergunta de múltipla escolha precisa de pelo menos 1 opção correta e pelo menos 1 incorreta.", 422)
    return kind, prompt, explanation, term_id, options, int(show_sign), "texto"


def _write_question(conn, qid, options):
    conn.execute("DELETE FROM options WHERE question_id = ?", (qid,))
    for i, opt in enumerate(options, 1):
        t, c, term = (*opt, None)[:3]
        conn.execute("INSERT INTO options (question_id, position, text, is_correct, term_id) VALUES (?,?,?,?,?)", (qid, i, t, int(c), term))


@bp.post("/api/conteudo/quizzes/<slug>/perguntas")
def add_question(slug):
    u, conn = staff(), get_db()
    row = _editable_quiz(conn, slug, u)
    if conn.execute("SELECT COUNT(*) FROM questions WHERE quiz_id = ?", (row["id"],)).fetchone()[0] >= MAX_QUESTIONS:
        fail(f"Um quiz pode ter no máximo {MAX_QUESTIONS} perguntas.", 409)
    kind, prompt, explanation, term_id, options, show_sign, mode = _parse_question(conn, contas.body())
    pos = conn.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM questions WHERE quiz_id = ?", (row["id"],)).fetchone()[0]
    cur = conn.execute("INSERT INTO questions (quiz_id, position, kind, prompt, explanation, term_id, show_sign, media_mode) VALUES (?,?,?,?,?,?,?,?)",
                       (row["id"], pos, kind, prompt, explanation, term_id, show_sign, mode))
    _write_question(conn, cur.lastrowid, options)
    conn.execute("UPDATE quizzes SET updated_at = ? WHERE id = ?", (iso(now()), row["id"]))
    conn.commit()
    resp = jsonify(_staff_quiz(conn, row, u))
    resp.status_code = 201
    return resp


def _question_of(conn, quiz, qid):
    q = conn.execute("SELECT * FROM questions WHERE id = ? AND quiz_id = ?", (qid, quiz["id"])).fetchone()
    if q is None:
        fail("Pergunta não encontrada neste quiz.", 404)
    return q


@bp.put("/api/conteudo/quizzes/<slug>/perguntas/<int:qid>")
def update_question(slug, qid):
    u, conn = staff(), get_db()
    row = _editable_quiz(conn, slug, u)
    _question_of(conn, row, qid)
    kind, prompt, explanation, term_id, options, show_sign, mode = _parse_question(conn, contas.body())
    conn.execute("UPDATE questions SET kind=?, prompt=?, explanation=?, term_id=?, show_sign=?, media_mode=? WHERE id=?",
                 (kind, prompt, explanation, term_id, show_sign, mode, qid))
    _write_question(conn, qid, options)
    conn.execute("UPDATE quizzes SET updated_at = ? WHERE id = ?", (iso(now()), row["id"]))
    conn.commit()
    return jsonify(_staff_quiz(conn, row, u))


@bp.delete("/api/conteudo/quizzes/<slug>/perguntas/<int:qid>")
def delete_question(slug, qid):
    u, conn = staff(), get_db()
    row = _editable_quiz(conn, slug, u)
    glossary._remove_media(_question_of(conn, row, qid)["libras_url"])
    conn.execute("DELETE FROM questions WHERE id = ?", (qid,))
    left = conn.execute("SELECT COUNT(*) FROM questions WHERE quiz_id = ?", (row["id"],)).fetchone()[0]
    if left == 0 and row["published"]:
        conn.execute("UPDATE quizzes SET published = 0 WHERE id = ?", (row["id"],))  # sem perguntas, volta a rascunho
    conn.execute("UPDATE quizzes SET updated_at = ? WHERE id = ?", (iso(now()), row["id"]))
    conn.commit()
    return jsonify(_staff_quiz(conn, conn.execute("SELECT * FROM quizzes WHERE id = ?", (row["id"],)).fetchone(), u))


# ---- pergunta interpretada em LIBRAS (mesmas regras da janela de LIBRAS das aulas)
def _qtouch(conn, quiz, qid, **fields):
    cols = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(f"UPDATE questions SET {cols} WHERE id = ?", [*fields.values(), qid])
    conn.execute("UPDATE quizzes SET updated_at = ? WHERE id = ?", (iso(now()), quiz["id"]))
    conn.commit()
    return jsonify(_staff_quiz(conn, conn.execute("SELECT * FROM quizzes WHERE id = ?", (quiz["id"],)).fetchone(), staff()))


@bp.post("/api/conteudo/quizzes/<slug>/perguntas/<int:qid>/libras")
def upload_question_libras(slug, qid):
    u, conn = staff(), get_db()
    quiz = _editable_quiz(conn, slug, u)
    q = _question_of(conn, quiz, qid)
    state, by, profile, at = _validation(u, request.form)
    url = glossary.save_upload("video")
    glossary._remove_media(q["libras_url"])
    return _qtouch(conn, quiz, qid, libras_url=url, libras_status=state, libras_validated_by=by, libras_validator_profile=profile, libras_validated_at=at)


@bp.put("/api/conteudo/quizzes/<slug>/perguntas/<int:qid>/libras")
def update_question_libras(slug, qid):
    u, conn = staff(), get_db()
    quiz = _editable_quiz(conn, slug, u)
    q = _question_of(conn, quiz, qid)
    if not q["libras_url"]:
        fail("Envie o vídeo da pergunta em LIBRAS antes de definir o estado.", 409)
    state, by, profile, at = _validation(u, contas.body())
    return _qtouch(conn, quiz, qid, libras_status=state, libras_validated_by=by, libras_validator_profile=profile, libras_validated_at=at)


@bp.delete("/api/conteudo/quizzes/<slug>/perguntas/<int:qid>/libras")
def delete_question_libras(slug, qid):
    u, conn = staff(), get_db()
    quiz = _editable_quiz(conn, slug, u)
    q = _question_of(conn, quiz, qid)
    glossary._remove_media(q["libras_url"])
    return _qtouch(conn, quiz, qid, libras_url=None, libras_status="sem_video", libras_validated_by=None, libras_validator_profile=None, libras_validated_at=None)


# ------------------------------------------------- painéis: aprendizagem e turma
def student_learning(conn, u):
    """Resumo de videoaulas e quizzes do estudante (painel do estudante)."""
    lessons = list_lessons(conn, u)
    done = [l for l in lessons if l["progress"] and l["progress"]["concluida"]]
    resume = [
        {"slug": l["slug"], "title": l["title"], "posicao_s": l["progress"]["posicao_s"], "posicao_label": _stamp(l["progress"]["posicao_s"]),
         "link": f"aulas.html#/aula/{l['slug']}"}
        for l in lessons if l["progress"] and not l["progress"]["concluida"] and l["progress"]["posicao_s"] > 0][:3]
    clause, args = _scope(u, "q")
    quizzes = conn.execute(f"SELECT q.id FROM quizzes q WHERE {clause}", args).fetchall()
    stats = conn.execute("SELECT COUNT(DISTINCT quiz_id) AS feitos, COUNT(DISTINCT CASE WHEN passed = 1 THEN quiz_id END) AS aprovados, COUNT(*) AS tentativas "
                         "FROM attempts WHERE user_id = ?", (u["id"],)).fetchone()
    return {
        "aulas_total": len(lessons), "aulas_concluidas": len(done), "continuar": resume,
        "quizzes_total": len(quizzes), "quizzes_feitos": stats["feitos"], "quizzes_aprovados": stats["aprovados"], "tentativas": stats["tentativas"],
    }


def class_activities(conn, u, class_id):
    """Quizzes e videoaulas de uma turma: média, aprovação e as perguntas que mais derrubam a turma."""
    classes = contas.teacher_classes(conn, u)
    chosen = next((c for c in classes if c["id"] == class_id), None) if class_id else (classes[0] if classes else None)
    if class_id and chosen is None:
        fail("Turma não encontrada ou sem permissão de acesso.", 404)
    out = {"turmas": [{"id": c["id"], "nome": c["name"]} for c in classes], "turma": None, "estudantes": 0, "quizzes": [], "aulas": []}
    if chosen is None:
        return out
    out["turma"] = {"id": chosen["id"], "nome": chosen["name"]}
    students = [r["id"] for r in conn.execute("SELECT id FROM users WHERE class_id = ? AND role = 'estudante' AND active = 1", (chosen["id"],))]
    out["estudantes"] = len(students)
    marks = ",".join("?" * len(students)) or "NULL"
    clause, args = _scope(u, "q")
    quizzes = conn.execute(
        f"SELECT q.*, s.name_pt AS system_name FROM quizzes q JOIN systems s ON s.id = q.system_id WHERE {clause} ORDER BY s.position, q.id", args).fetchall()
    for q in quizzes:
        atts = conn.execute(f"SELECT * FROM attempts WHERE quiz_id = ? AND user_id IN ({marks})", [q["id"], *students]).fetchall()
        titles = {x["id"]: x["prompt"] for x in conn.execute("SELECT id, prompt FROM questions WHERE quiz_id = ?", (q["id"],))}
        hits = {qid: [0, 0] for qid in titles}
        for a in atts:
            for item in json.loads(a["answers"]):
                if item["q"] in hits:
                    hits[item["q"]][1] += 1
                    hits[item["q"]][0] += 1 if item["ok"] else 0
        total_s, total_m = sum(a["score"] for a in atts), sum(a["max_score"] for a in atts)
        out["quizzes"].append({
            "slug": q["slug"], "titulo": q["title"], "sistema": q["system_name"], "tentativas": len(atts),
            "estudantes": len({a["user_id"] for a in atts}), "media": round(100 * total_s / total_m) if total_m else None,
            "aprovados": len({a["user_id"] for a in atts if a["passed"]}), "aprovacao": q["pass_percent"],
            "perguntas": sorted(
                [{"id": qid, "enunciado": titles[qid], "respostas": n, "acertos": round(100 * ok / n) if n else None}
                 for qid, (ok, n) in hits.items()],
                key=lambda x: (x["acertos"] is None, x["acertos"] if x["acertos"] is not None else 0)),
        })
    clause, args = _scope(u, "l")
    for l in conn.execute(f"SELECT l.* FROM lessons l WHERE {clause} ORDER BY l.system_id, l.id", args):
        rows = conn.execute(f"SELECT completed_at, position_s FROM lesson_progress WHERE lesson_id = ? AND user_id IN ({marks})", [l["id"], *students]).fetchall()
        out["aulas"].append({"slug": l["slug"], "titulo": l["title"],
                             "concluida": sum(1 for r in rows if r["completed_at"]),
                             "em_andamento": sum(1 for r in rows if not r["completed_at"] and r["position_s"] > 0)})
    return out


@bp.get("/api/painel/professor/atividades")
def api_class_activities():
    u = need_user("professor", "administrador")
    raw = request.args.get("turma")
    return jsonify(class_activities(get_db(), u, int(raw) if raw and raw.isdigit() else None))


# ------------------------------------------------------------ conteúdo inicial
def seed_aulas(conn):
    """Cadastra as videoaulas e os quizzes da plataforma (idempotente: só roda com a tabela vazia)."""
    if conn.execute("SELECT COUNT(*) FROM lessons").fetchone()[0]:
        seed_sinais(conn)
        return
    stamp = iso(now())
    term_id = {r["slug"]: r["id"] for r in conn.execute("SELECT id, slug FROM terms")}
    system_id = {r["slug"]: r["id"] for r in conn.execute("SELECT id, slug FROM systems")}
    demo = os.path.join(os.path.dirname(__file__), "static", "demo", "aulas")
    for lesson in aulas_data.LESSONS:
        has_video = os.path.exists(os.path.join(demo, f"{lesson['slug']}.mp4"))
        has_vtt = os.path.exists(os.path.join(demo, f"{lesson['slug']}.vtt"))
        starts, _total = aulas_data.chapter_starts(lesson["chapters"])
        cur = conn.execute(
            """INSERT INTO lessons (slug, title, summary, system_id, level, duration_min, objectives, transcript, video_url, video_status,
                                    captions_url, institution_id, published, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL,1,?,?)""",
            (lesson["slug"], lesson["title"], lesson["summary"], system_id[lesson["system"]], lesson["level"], lesson["minutes"],
             json.dumps(lesson["objectives"], ensure_ascii=False), aulas_data.transcript(lesson["chapters"]),
             f"/static/demo/aulas/{lesson['slug']}.mp4" if has_video else None, "demonstracao" if has_video else "sem_video",
             f"/static/demo/aulas/{lesson['slug']}.vtt" if has_video and has_vtt else None, stamp, stamp))
        lid = cur.lastrowid
        for i, ((title, body), start) in enumerate(zip(lesson["chapters"], starts), 1):
            conn.execute("INSERT INTO lesson_chapters (lesson_id, position, title, start_s, body) VALUES (?,?,?,?,?)", (lid, i, title, start, body))
        for slug in lesson["terms"]:
            if slug in term_id:
                conn.execute("INSERT INTO lesson_terms (lesson_id, term_id) VALUES (?,?)", (lid, term_id[slug]))
        quiz = lesson["quiz"]
        qcur = conn.execute(
            """INSERT INTO quizzes (slug, title, description, system_id, lesson_id, pass_percent, shuffle, institution_id, published, created_at, updated_at)
               VALUES (?,?,?,?,?,60,1,NULL,1,?,?)""",
            (quiz["slug"], quiz["title"], quiz["description"], system_id[lesson["system"]], lid, stamp, stamp))
        for pos, (kind, prompt, opts, explanation, term) in enumerate(quiz["questions"], 1):
            qid = conn.execute("INSERT INTO questions (quiz_id, position, kind, prompt, explanation, term_id) VALUES (?,?,?,?,?,?)",
                               (qcur.lastrowid, pos, kind, prompt, explanation, term_id.get(term))).lastrowid
            options = [("Verdadeiro", opts), ("Falso", not opts)] if kind == "verdadeiro_falso" else [(t, bool(c)) for t, c in opts]
            _write_question(conn, qid, options)
    conn.commit()
    seed_sinais(conn)


# Quizzes sobre o sinal e o termo, em vídeo e em 3D (um por sistema). Vídeos de DEMONSTRAÇÃO: não são sinais em LIBRAS.
SINAIS_ORDEM = ["sinal_termo", "termo_sinal", "avatar_termo", "avatar_modelo", "modelo_avatar", "modelo_termo", "modelo_sinal", "sinal_imagem", "imagem_sinal"]
SINAIS_ENUNCIADOS = {
    "sinal_termo": "Veja o sinal em LIBRAS. Qual é o termo?",
    "termo_sinal": "Qual sinal em LIBRAS representa o termo “{nome}”?",
    "modelo_termo": "Observe a estrutura destacada no modelo 3D. Qual é o termo?",
    "modelo_sinal": "Observe a estrutura destacada no modelo 3D. Qual sinal em LIBRAS representa esse termo?",
    "avatar_termo": "Veja o avatar 3D indicar uma região do corpo. Qual é o termo?",
    "avatar_modelo": "Veja o avatar 3D indicar uma região do corpo. Qual modelo 3D mostra essa estrutura destacada?",
    "modelo_avatar": "Observe a estrutura destacada no modelo 3D. Qual animação do avatar indica essa região?",
    "sinal_imagem": "Veja o sinal em LIBRAS. Qual imagem representa o mesmo termo?",
    "imagem_sinal": "Veja a imagem. Qual sinal em LIBRAS representa o mesmo termo?",
}
SINAIS_QUIZZES = [
    ("esqueletico", "sinais-termos-esqueleto", "Sinal, termo e 3D: esqueleto",
     ["cranio", "femur", "umero", "costelas", "sacro", "escapula", "tibia", "clavicula"]),
    ("muscular", "sinais-termos-musculos", "Sinal, termo e 3D: músculos",
     ["biceps-braquial", "deltoide", "peitoral-maior", "gastrocnemio", "quadriceps-femoral", "reto-do-abdome"]),
    ("cardiovascular", "sinais-termos-coracao-vasos", "Sinal, termo e 3D: coração e vasos",
     ["aorta", "coracao", "veia-cava-superior", "veia-cava-inferior", "arteria-femoral", "arterias-iliacas-comuns"]),
]
SINAIS_ANTIGOS = ["sinais-imagens-esqueleto", "sinais-imagens-musculos", "sinais-imagens-coracao-vasos"]


def seed_sinais(conn):
    """Cria os quizzes de sinal, termo e 3D (idempotente, por slug). Só usa termos que têm sinal, imagem e estrutura no atlas."""
    stamp = iso(now())
    for old in SINAIS_ANTIGOS:   # versão anterior (só imagens), substituída
        r = conn.execute("SELECT id FROM quizzes WHERE slug = ? AND institution_id IS NULL", (old,)).fetchone()
        if r and not conn.execute("SELECT 1 FROM attempts WHERE quiz_id = ?", (r["id"],)).fetchone():
            conn.execute("DELETE FROM quizzes WHERE id = ?", (r["id"],))
    system_id = {r["slug"]: r["id"] for r in conn.execute("SELECT id, slug FROM systems")}
    terms = {r["slug"]: r for r in conn.execute("SELECT id, slug, name_pt FROM terms")}
    for system, slug, title, slugs in SINAIS_QUIZZES:
        if conn.execute("SELECT 1 FROM quizzes WHERE slug = ?", (slug,)).fetchone():
            continue
        ok = [s for s in slugs if s in terms and _term_sign(conn, terms[s]["id"]) and _term_image(conn, terms[s]["id"]) and _term_structure(conn, terms[s]["id"])]
        if len(ok) < 4:
            continue
        qid_quiz = conn.execute(
            """INSERT INTO quizzes (slug, title, description, system_id, lesson_id, pass_percent, shuffle, institution_id, published, created_at, updated_at)
               VALUES (?,?,?,?,NULL,60,1,NULL,1,?,?)""",
            (slug, title, "Perguntas sobre o sinal em LIBRAS e o termo: ligue o sinal ao nome, o nome ao sinal, e use o modelo 3D e as imagens. Os vídeos de hoje são de demonstração: mostram o nome do termo, mas não são sinais em LIBRAS.",
             system_id[system], stamp, stamp)).lastrowid
        for pos, mode in enumerate(SINAIS_ORDEM, 1):
            main = ok[(pos - 1) % len(ok)]
            idx = ok.index(main)
            others = [ok[(idx + k) % len(ok)] for k in range(1, 4)]
            qid = conn.execute(
                "INSERT INTO questions (quiz_id, position, kind, prompt, explanation, term_id, media_mode) VALUES (?,?,?,?,?,?,?)",
                (qid_quiz, pos, "unica", SINAIS_ENUNCIADOS[mode].format(nome=terms[main]["name_pt"]),
                 f"O termo correto é “{terms[main]['name_pt']}”. Veja o sinal, a imagem e a estrutura 3D dele no glossário e no atlas.", terms[main]["id"], mode)).lastrowid
            order = others[:]
            order.insert((pos * 3) % 4, main)   # a resposta certa muda de posição de uma pergunta para a outra
            _write_question(conn, qid, [(terms[s]["name_pt"], s == main, terms[s]["id"]) for s in order])
    conn.commit()


def export_static(conn):
    """Arquivos da versão estática (GitHub Pages): só conteúdo da plataforma; as respostas vão junto para a prática no navegador."""
    out = {"api/aulas": list_lessons(conn, None)}
    for l in out["api/aulas"]:
        out[f"api/aulas/{l['slug']}"] = lesson_detail(conn, l["slug"], None)
    clause, args = _scope(None, "q")
    rows = conn.execute(
        f"""SELECT q.*, s.slug AS system_slug, s.name_pt AS system_name, l.slug AS lesson_slug, l.title AS lesson_title
            FROM quizzes q JOIN systems s ON s.id = q.system_id LEFT JOIN lessons l ON l.id = q.lesson_id
            WHERE {clause} ORDER BY s.position, q.id""", args).fetchall()
    out["api/quizzes"] = [quiz_summary(conn, r, None) for r in rows]
    for r in rows:
        out[f"api/quizzes/{r['slug']}"] = quiz_detail(conn, r["slug"], None, with_answers=True)
        for q in conn.execute("SELECT id, term_id, media_mode FROM questions WHERE quiz_id = ? AND media_mode != 'texto'", (r["id"],)):
            first, other, _ = MEDIA_MODES[q["media_mode"]]
            base = f"api/quizzes/{r['slug']}/perguntas/{q['id']}"
            make = lambda kind, tid: _anon_model(conn, tid) if kind == "modelo" else _avatar_anim(conn, tid)  # noqa: E731
            if first in ("modelo", "avatar"):
                out[f"{base}/{first}"] = make(first, q["term_id"])
            if other in ("modelo", "avatar"):
                for o in conn.execute("SELECT id, term_id FROM options WHERE question_id = ?", (q["id"],)):
                    out[f"{base}/opcoes/{o['id']}/{other}"] = make(other, o["term_id"])
    return out
