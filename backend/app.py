"""API e servidor do AnatomiLibras (Sprint 3: atlas 3D · Sprint 2: glossário em LIBRAS).

Execução local:  python -m backend.app
"""
import json
import os
import unicodedata

from flask import Flask, abort, g, jsonify, request, send_from_directory

from . import db as dbm
from . import aulas, contas, glossary

CSP = (
    "default-src 'self'; img-src 'self' data:; media-src 'self'; style-src 'self'; font-src 'self'; "
    "script-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
)


def _norm(text):
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def _term_payload(row):
    if row is None or row["term_slug"] is None:
        return None
    return {
        "slug": row["term_slug"],
        "name": row["term_name"],
        "definition": row["term_definition"],
        "sign": glossary.sign_payload(row),
    }


def create_app(db_path=None):
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    app.json.ensure_ascii = False
    app.config["DB_PATH"] = db_path or os.environ.get("ANATOMILIBRAS_DB", "anatomilibras.db")
    app.config["UPLOAD_DIR"] = os.path.abspath(os.environ.get("ANATOMILIBRAS_UPLOADS", "uploads"))
    app.config["ADMIN_TOKEN"] = os.environ.get("ANATOMILIBRAS_ADMIN_TOKEN") or None
    app.config["MAX_CONTENT_LENGTH"] = 101 * 1024 * 1024  # vídeos de até 100 MB + campos do formulário
    os.makedirs(app.config["UPLOAD_DIR"], exist_ok=True)
    app.register_blueprint(glossary.bp)
    app.register_blueprint(contas.bp)
    app.register_blueprint(aulas.bp)
    secret = os.environ.get("ANATOMILIBRAS_SECRET")
    if not secret:
        import secrets as _secrets
        secret = _secrets.token_hex(32)  # sem segredo fixo, as sessões se perdem a cada reinício
    app.config.update(SECRET_KEY=secret, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                      SESSION_COOKIE_SECURE=os.environ.get("ANATOMILIBRAS_HTTPS") == "1")

    with dbm.connect(app.config["DB_PATH"]) as conn:
        dbm.init_db(conn)
        dbm.seed(conn)
        aulas.seed_aulas(conn)

    def get_db():
        if "db" not in g:
            g.db = dbm.connect(app.config["DB_PATH"])
        return g.db

    @app.teardown_appcontext
    def close_db(_exc):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    @app.after_request
    def security_headers(resp):
        resp.headers["Content-Security-Policy"] = CSP
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "same-origin"
        if request.path.startswith(("/api/conta", "/api/painel", "/api/gestao", "/api/aulas", "/api/quizzes", "/api/conteudo")):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/")
    @app.get("/index.html")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/atlas.html")
    @app.get("/privacidade.html")
    def paginas_publicas():
        return send_from_directory(app.static_folder, request.path.lstrip("/"))

    @app.get("/glossario.html")
    def glossario_page():
        return send_from_directory(app.static_folder, "glossario.html")

    @app.get("/entrar.html")
    @app.get("/painel.html")
    @app.get("/aulas.html")
    @app.get("/quizzes.html")
    @app.get("/conteudo.html")
    @app.get("/suporte.html")
    def conta_pages():
        return send_from_directory(app.static_folder, request.path.lstrip("/"))

    @app.get("/admin.html")
    def admin_page():
        return send_from_directory(app.static_folder, "admin.html")

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    @app.get("/api/systems")
    def systems():
        rows = get_db().execute(
            """SELECT s.slug, s.name_pt AS name,
                      (SELECT COUNT(*) FROM structures st WHERE st.system_id = s.id) AS structure_count
               FROM systems s ORDER BY s.position"""
        ).fetchall()
        return jsonify([
            {"slug": r["slug"], "name": r["name"], "structure_count": r["structure_count"],
             "has_model": r["structure_count"] > 0}
            for r in rows
        ])

    @app.get("/api/systems/<slug>/atlas")
    def atlas(slug):
        conn = get_db()
        system = conn.execute("SELECT id, slug, name_pt FROM systems WHERE slug = ?", (slug,)).fetchone()
        if system is None:
            abort(404, description="Sistema não encontrado.")
        head = {"slug": system["slug"], "name": system["name_pt"]}
        model = conn.execute(
            "SELECT title, author, source, license, license_url FROM models WHERE system_id = ? ORDER BY id LIMIT 1",
            (system["id"],),
        ).fetchone()
        if model is None:
            return jsonify(system=head, model=None, structures=[],
                           message="Ainda não há modelo 3D licenciado para este sistema.")
        rows = conn.execute(
            """SELECT st.slug, st.name_pt AS name, st.description, st.color, st.geometry,
                      t.slug AS term_slug, t.sign_status
               FROM structures st LEFT JOIN terms t ON t.id = st.term_id
               WHERE st.system_id = ? ORDER BY st.position""",
            (system["id"],),
        ).fetchall()
        return jsonify(
            system=head,
            model=dict(model),
            structures=[
                {"slug": r["slug"], "name": r["name"], "description": r["description"], "color": r["color"],
                 "term": r["term_slug"], "sign_status": r["sign_status"],
                 "geometry": json.loads(r["geometry"])}
                for r in rows
            ],
        )

    @app.get("/api/structures")
    def structures():
        q = _norm(request.args.get("q", "").strip())
        system = request.args.get("system")
        sql = """SELECT st.slug, st.name_pt AS name, s.slug AS system_slug, s.name_pt AS system_name
                 FROM structures st JOIN systems s ON s.id = st.system_id"""
        args = []
        if system:
            sql += " WHERE s.slug = ?"
            args.append(system)
        sql += " ORDER BY st.position"
        rows = get_db().execute(sql, args).fetchall()
        return jsonify([
            {"slug": r["slug"], "name": r["name"], "system": {"slug": r["system_slug"], "name": r["system_name"]}}
            for r in rows if not q or q in _norm(r["name"])
        ])

    @app.get("/api/structures/<slug>")
    def structure(slug):
        row = get_db().execute(
            """SELECT st.slug, st.name_pt AS name, st.description,
                      s.slug AS system_slug, s.name_pt AS system_name,
                      t.slug AS term_slug, t.name_pt AS term_name, t.definition AS term_definition,
                      t.sign_status, t.video_url, t.validated_by, t.validator_profile, t.validated_at
               FROM structures st
               JOIN systems s ON s.id = st.system_id
               LEFT JOIN terms t ON t.id = st.term_id
               WHERE st.slug = ?""",
            (slug,),
        ).fetchone()
        if row is None:
            abort(404, description="Estrutura não encontrada.")
        return jsonify(
            slug=row["slug"], name=row["name"], description=row["description"],
            system={"slug": row["system_slug"], "name": row["system_name"]},
            term=_term_payload(row),
        )

    @app.get("/api/credits")
    def credits():
        rows = get_db().execute(
            """SELECT m.title, m.author, m.source, m.license, m.license_url,
                      s.slug AS system_slug, s.name_pt AS system_name,
                      (SELECT COUNT(*) FROM structures st WHERE st.model_id = m.id) AS structure_count
               FROM models m JOIN systems s ON s.id = m.system_id ORDER BY s.position, m.id"""
        ).fetchall()
        return jsonify([
            {"title": r["title"], "author": r["author"], "source": r["source"], "license": r["license"],
             "license_url": r["license_url"], "structure_count": r["structure_count"],
             "system": {"slug": r["system_slug"], "name": r["system_name"]}}
            for r in rows
        ])

    @app.errorhandler(413)
    def too_large(_err):
        return jsonify(error="O envio é maior que o limite permitido (vídeos: 100 MB; imagens: 5 MB)."), 413

    @app.errorhandler(404)
    def not_found(err):
        if request.path.startswith("/api/"):
            return jsonify(error=getattr(err, "description", "Não encontrado.")), 404
        return err

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")))
