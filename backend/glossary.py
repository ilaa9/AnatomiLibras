"""Glossário anatômico em LIBRAS (Sprint 2): API pública de consulta e API de gestão.

Regras do produto:
- Nenhum sinal é gerado ou traduzido automaticamente: só existe vídeo depois de enviado por uma pessoa da gestão.
- Todo vídeo enviado entra como "provisório". Só passa a "validado" com o nome e o perfil de quem validou
  (pessoa surda e/ou especialista em LIBRAS).
- A gestão só funciona se o servidor tiver ANATOMILIBRAS_ADMIN_TOKEN definido. Os perfis de usuário e o login
  virão com a Sprint 1; até lá, o token é a única proteção das rotas de escrita.
"""
import hmac
import os
import unicodedata
import uuid
from datetime import datetime, timezone

from flask import Blueprint, abort, current_app, jsonify, request, send_from_directory

from . import db as dbm
from .atlas_data import slugify

bp = Blueprint("glossary", __name__)

SIGN_LABELS = {
    "sem_video": "Sinal em LIBRAS ainda não disponível",
    "demonstracao": "Vídeo de demonstração (não é um sinal em LIBRAS)",
    "provisorio": "Sinal provisório, aguardando validação",
    "validado": "Sinal validado por pessoas surdas e especialistas",
}
PROFILE_LABELS = {
    "pessoa_surda": "pessoa surda",
    "especialista_libras": "especialista em LIBRAS",
    "ambos": "pessoa surda e especialista em LIBRAS",
}
MAX_VIDEO = 100 * 1024 * 1024
MAX_IMAGE = 5 * 1024 * 1024


# ---------------------------------------------------------------- utilidades
def norm(text):
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def fail(message, code):
    resp = jsonify(error=message)
    resp.status_code = code
    abort(resp)


def sign_payload(row):
    """Situação do sinal de um termo, com rótulos prontos para exibição."""
    status = row["sign_status"]
    profile = row["validator_profile"]
    return {
        "status": status,
        "label": SIGN_LABELS[status],
        "video_url": row["video_url"],
        "validated_by": row["validated_by"],
        "validator_profile": profile,
        "validator_label": PROFILE_LABELS.get(profile),
        "validated_at": row["validated_at"],
    }


def _variant_payload(r):
    return {
        "id": r["id"], "region": r["region"], "notes": r["notes"],
        "sign": {
            "status": r["status"],
            "label": SIGN_LABELS[r["status"]],
            "video_url": r["video_url"],
            "validated_by": r["validated_by"],
            "validator_profile": r["validator_profile"],
            "validator_label": PROFILE_LABELS.get(r["validator_profile"]),
            "validated_at": r["validated_at"],
        },
    }


def _term_row(slug):
    row = dbm.get_db().execute(
        """SELECT t.*, s.slug AS system_slug, s.name_pt AS system_name
           FROM terms t JOIN systems s ON s.id = t.system_id WHERE t.slug = ?""", (slug,)).fetchone()
    if row is None:
        fail("Termo não encontrado.", 404)
    return row


def term_detail(slug):
    row = _term_row(slug)
    conn = dbm.get_db()
    variants = conn.execute("SELECT * FROM sign_variants WHERE term_id = ? ORDER BY region", (row["id"],)).fetchall()
    structures = conn.execute(
        """SELECT st.slug, st.name_pt AS name, s.slug AS system_slug, s.name_pt AS system_name
           FROM structures st JOIN systems s ON s.id = st.system_id WHERE st.term_id = ? ORDER BY st.position""",
        (row["id"],)).fetchall()
    return {
        "slug": row["slug"], "name": row["name_pt"], "definition": row["definition"],
        "system": {"slug": row["system_slug"], "name": row["system_name"]},
        "sign": sign_payload(row),
        "image": {"url": row["image_url"], "alt": row["image_alt"]} if row["image_url"] else None,
        "variants": [_variant_payload(v) for v in variants],
        "structures": [{"slug": r["slug"], "name": r["name"],
                        "system": {"slug": r["system_slug"], "name": r["system_name"]}} for r in structures],
        "updated_at": row["updated_at"],
    }


def _history(term_id, action, summary):
    dbm.get_db().execute(
        "INSERT INTO term_history (term_id, at, actor, action, summary) VALUES (?,?,?,?,?)",
        (term_id, now(), "gestão (token)", action, summary))


# ------------------------------------------------------------- consulta pública
@bp.get("/api/terms")
def list_terms():
    q = norm(request.args.get("q", "").strip())
    system = request.args.get("system")
    rows = dbm.get_db().execute(
        """SELECT t.slug, t.name_pt, t.definition, t.sign_status, t.video_url,
                  s.slug AS system_slug, s.name_pt AS system_name,
                  (SELECT COUNT(*) FROM sign_variants v WHERE v.term_id = t.id) AS variant_count
           FROM terms t JOIN systems s ON s.id = t.system_id"""
        + (" WHERE s.slug = ?" if system else ""), ([system] if system else [])).fetchall()
    items = []
    for r in rows:
        name = norm(r["name_pt"])
        if q:
            if name.startswith(q):
                rank = 0
            elif any(w.startswith(q) for w in name.split()):
                rank = 1
            elif q in name:
                rank = 2
            else:
                continue
        else:
            rank = 0
        items.append((rank, name, {
            "slug": r["slug"], "name": r["name_pt"], "definition": r["definition"],
            "system": {"slug": r["system_slug"], "name": r["system_name"]},
            "sign_status": r["sign_status"], "sign_label": SIGN_LABELS[r["sign_status"]],
            "has_video": r["video_url"] is not None, "variant_count": r["variant_count"],
        }))
    items.sort(key=lambda t: (t[0], t[1]))
    return jsonify([t[2] for t in items])


@bp.get("/api/terms/<slug>")
def get_term(slug):
    return jsonify(term_detail(slug))


@bp.get("/media/<path:name>")
def media(name):
    return send_from_directory(current_app.config["UPLOAD_DIR"], name, conditional=True)


# ------------------------------------------------------------------- uploads
def _magic_ok(kind, head):
    if kind == "video":
        return head[4:8] == b"ftyp"
    return head.startswith(b"\x89PNG\r\n\x1a\n") or head.startswith(b"\xff\xd8\xff") or \
        (head[:4] == b"RIFF" and head[8:12] == b"WEBP")


def _ext(kind, head):
    if kind == "video":
        return ".mp4"
    if head.startswith(b"\x89PNG"):
        return ".png"
    return ".jpg" if head.startswith(b"\xff\xd8") else ".webp"


def save_upload(kind):
    """Valida e grava o arquivo do campo 'file'. Devolve a URL pública (/media/...)."""
    f = request.files.get("file")
    if f is None or not f.filename:
        fail("Envie um arquivo no campo 'file'.", 400)
    limit = MAX_VIDEO if kind == "video" else MAX_IMAGE
    head = f.stream.read(16)
    if not _magic_ok(kind, head):
        fail("Formato inválido. Envie um vídeo MP4." if kind == "video"
             else "Formato inválido. Envie uma imagem PNG, JPEG ou WebP.", 415)
    name = f"{uuid.uuid4().hex}{_ext(kind, head)}"
    path = os.path.join(current_app.config["UPLOAD_DIR"], name)
    size = len(head)
    with open(path, "wb") as out:
        out.write(head)
        while True:
            chunk = f.stream.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > limit:
                out.close()
                os.remove(path)
                fail(f"Arquivo maior que o limite de {limit // (1024 * 1024)} MB.", 413)
            out.write(chunk)
    return f"/media/{name}"


def _remove_media(url):
    if url and url.startswith("/media/"):
        path = os.path.join(current_app.config["UPLOAD_DIR"], os.path.basename(url))
        if os.path.exists(path):
            os.remove(path)


# ------------------------------------------------------------------- gestão
@bp.before_request
def require_admin():
    if not request.path.startswith("/api/admin/"):
        return None
    token = current_app.config.get("ADMIN_TOKEN")
    if not token:
        fail("A gestão está desativada neste servidor (defina ANATOMILIBRAS_ADMIN_TOKEN).", 503)
    header = request.headers.get("Authorization", "")
    given = header[7:] if header.startswith("Bearer ") else ""
    if not hmac.compare_digest(given.encode(), token.encode()):
        fail("Token de gestão inválido.", 401)
    return None


def _json():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        fail("Envie um corpo JSON.", 400)
    return data


def _text(data, key, lo, hi, label):
    v = data.get(key)
    if not isinstance(v, str) or not (lo <= len(v.strip()) <= hi):
        fail(f"{label}: informe de {lo} a {hi} caracteres.", 422)
    return v.strip()


def _system_id(slug):
    row = dbm.get_db().execute("SELECT id FROM systems WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        fail("Sistema desconhecido.", 422)
    return row["id"]


def _validation_fields(data):
    by = data.get("validated_by")
    profile = data.get("validator_profile")
    if not isinstance(by, str) or not by.strip():
        fail("Para validar, informe o nome de quem validou (validated_by).", 422)
    if profile not in PROFILE_LABELS:
        fail("Para validar, informe o perfil do validador: pessoa_surda, especialista_libras ou ambos.", 422)
    return by.strip()[:120], profile


@bp.get("/api/admin/ping")
def ping():
    return jsonify(ok=True)


@bp.post("/api/admin/terms")
def create_term():
    data = _json()
    name = _text(data, "name", 2, 120, "Nome")
    definition = _text(data, "definition", 10, 1000, "Definição")
    system_id = _system_id(data.get("system"))
    slug = slugify(name)
    conn = dbm.get_db()
    if conn.execute("SELECT 1 FROM terms WHERE slug = ?", (slug,)).fetchone():
        fail("Já existe um termo com esse nome.", 409)
    cur = conn.execute(
        "INSERT INTO terms (slug, name_pt, definition, system_id, updated_at) VALUES (?,?,?,?,?)",
        (slug, name, definition, system_id, now()))
    _history(cur.lastrowid, "criado", f"Termo criado: {name}.")
    conn.commit()
    resp = jsonify(term_detail(slug))
    resp.status_code = 201
    return resp


@bp.put("/api/admin/terms/<slug>")
def update_term(slug):
    row = _term_row(slug)
    data = _json()
    conn = dbm.get_db()
    changes, sets, args = [], [], []
    if "name" in data:
        v = _text(data, "name", 2, 120, "Nome")
        sets.append("name_pt = ?"); args.append(v); changes.append("nome")
    if "definition" in data:
        v = _text(data, "definition", 10, 1000, "Definição")
        sets.append("definition = ?"); args.append(v); changes.append("definição")
    if "system" in data:
        sets.append("system_id = ?"); args.append(_system_id(data["system"])); changes.append("sistema")
    status = data.get("sign_status")
    if status is not None:
        if status not in ("provisorio", "validado"):
            fail("sign_status só aceita 'provisorio' ou 'validado'. Para remover o sinal, exclua o vídeo.", 422)
        if row["video_url"] is None or row["sign_status"] == "demonstracao":
            fail("Este termo não tem um vídeo de sinal real: envie o vídeo do sinal antes de alterar a situação.", 422)
        if status == "validado":
            by, profile = _validation_fields(data)
            sets += ["sign_status = ?", "validated_by = ?", "validator_profile = ?", "validated_at = ?"]
            args += ["validado", by, profile, now()]
            changes.append(f"sinal validado por {by} ({PROFILE_LABELS[profile]})")
        else:
            sets += ["sign_status = ?", "validated_by = NULL", "validator_profile = NULL", "validated_at = NULL"]
            args += ["provisorio"]
            changes.append("sinal marcado como provisório")
    if not sets:
        fail("Nenhuma alteração informada.", 400)
    sets.append("updated_at = ?"); args.append(now())
    conn.execute(f"UPDATE terms SET {', '.join(sets)} WHERE id = ?", args + [row["id"]])
    _history(row["id"], "editado", "Alterado: " + "; ".join(changes) + ".")
    conn.commit()
    return jsonify(term_detail(slug))


@bp.post("/api/admin/terms/<slug>/video")
def upload_video(slug):
    row = _term_row(slug)
    url = save_upload("video")
    old = row["video_url"]
    conn = dbm.get_db()
    conn.execute(
        """UPDATE terms SET video_url = ?, sign_status = 'provisorio', validated_by = NULL,
           validator_profile = NULL, validated_at = NULL, updated_at = ? WHERE id = ?""",
        (url, now(), row["id"]))
    _history(row["id"], "vídeo enviado",
             "Vídeo do sinal " + ("substituído" if old else "enviado") + "; situação: provisório (precisa de nova validação).")
    conn.commit()
    _remove_media(old)
    return jsonify(term_detail(slug))


@bp.delete("/api/admin/terms/<slug>/video")
def delete_video(slug):
    row = _term_row(slug)
    if row["video_url"] is None:
        fail("Este termo não tem vídeo.", 404)
    conn = dbm.get_db()
    conn.execute(
        """UPDATE terms SET video_url = NULL, sign_status = 'sem_video', validated_by = NULL,
           validator_profile = NULL, validated_at = NULL, updated_at = ? WHERE id = ?""", (now(), row["id"]))
    _history(row["id"], "vídeo removido", "Vídeo do sinal removido; situação: sem vídeo.")
    conn.commit()
    _remove_media(row["video_url"])
    return jsonify(term_detail(slug))


@bp.post("/api/admin/terms/<slug>/image")
def upload_image(slug):
    row = _term_row(slug)
    alt = (request.form.get("alt") or "").strip()
    if len(alt) < 5:
        fail("Descreva a imagem no texto alternativo (mínimo de 5 caracteres).", 422)
    url = save_upload("image")
    conn = dbm.get_db()
    conn.execute("UPDATE terms SET image_url = ?, image_alt = ?, updated_at = ? WHERE id = ?",
                 (url, alt[:300], now(), row["id"]))
    _history(row["id"], "imagem enviada", "Imagem ilustrativa " + ("substituída." if row["image_url"] else "enviada."))
    conn.commit()
    _remove_media(row["image_url"])
    return jsonify(term_detail(slug))


@bp.post("/api/admin/terms/<slug>/variants")
def add_variant(slug):
    row = _term_row(slug)
    region = (request.form.get("region") or "").strip()
    if not (2 <= len(region) <= 60):
        fail("Região: informe de 2 a 60 caracteres (ex.: Nordeste, Amazonas).", 422)
    conn = dbm.get_db()
    if conn.execute("SELECT 1 FROM sign_variants WHERE term_id = ? AND region = ?", (row["id"], region)).fetchone():
        fail("Já existe uma variante para essa região neste termo.", 409)
    url = save_upload("video")
    conn.execute("INSERT INTO sign_variants (term_id, region, video_url, notes) VALUES (?,?,?,?)",
                 (row["id"], region, url, (request.form.get("notes") or "").strip()[:500] or None))
    _history(row["id"], "variante criada", f"Variante regional adicionada: {region} (provisória).")
    conn.commit()
    resp = jsonify(term_detail(slug))
    resp.status_code = 201
    return resp


def _variant_row(slug, vid):
    term = _term_row(slug)
    v = dbm.get_db().execute("SELECT * FROM sign_variants WHERE id = ? AND term_id = ?", (vid, term["id"])).fetchone()
    if v is None:
        fail("Variante não encontrada.", 404)
    return term, v


@bp.put("/api/admin/terms/<slug>/variants/<int:vid>")
def update_variant(slug, vid):
    term, v = _variant_row(slug, vid)
    data = _json()
    conn = dbm.get_db()
    status = data.get("status")
    if status == "validado":
        by, profile = _validation_fields(data)
        conn.execute("UPDATE sign_variants SET status='validado', validated_by=?, validator_profile=?, validated_at=? WHERE id=?",
                     (by, profile, now(), vid))
        summary = f"Variante {v['region']} validada por {by} ({PROFILE_LABELS[profile]})."
    elif status == "provisorio":
        conn.execute("UPDATE sign_variants SET status='provisorio', validated_by=NULL, validator_profile=NULL, validated_at=NULL WHERE id=?", (vid,))
        summary = f"Variante {v['region']} marcada como provisória."
    else:
        fail("status deve ser 'provisorio' ou 'validado'.", 422)
    _history(term["id"], "variante editada", summary)
    conn.commit()
    return jsonify(term_detail(slug))


@bp.delete("/api/admin/terms/<slug>/variants/<int:vid>")
def delete_variant(slug, vid):
    term, v = _variant_row(slug, vid)
    conn = dbm.get_db()
    conn.execute("DELETE FROM sign_variants WHERE id = ?", (vid,))
    _history(term["id"], "variante removida", f"Variante regional removida: {v['region']}.")
    conn.commit()
    _remove_media(v["video_url"])
    return jsonify(term_detail(slug))


@bp.get("/api/admin/terms/<slug>/history")
def history(slug):
    term = _term_row(slug)
    rows = dbm.get_db().execute(
        "SELECT at, actor, action, summary FROM term_history WHERE term_id = ? ORDER BY id DESC", (term["id"],)).fetchall()
    return jsonify([dict(r) for r in rows])
