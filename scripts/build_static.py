"""Gera a versão estática do atlas (para GitHub Pages) em site/.

Uso:  python scripts/build_static.py [pasta_de_saida]

Os dados da API são exportados como arquivos .json; a página funciona em qualquer
subcaminho (ex.: https://usuario.github.io/AnatomiLibras/). É uma demonstração somente leitura.
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.app import create_app  # noqa: E402


def write_json(out, rel, payload):
    path = out / f"{rel}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def export_demo(app, db_path, out):
    """Painéis de exemplo (Sprint 5) com dados FICTÍCIOS gerados por backend.demo."""
    from backend import db as dbm, demo
    with dbm.connect(db_path) as conn:
        demo.build_demo(conn)
    h = {"X-Requested-With": "anatomilibras"}
    for email, perfil, saidas in (
        ("estudante@demo.invalid", "estudante", [("/api/painel/estudante", "painel-estudante")]),
        ("professor@demo.invalid", "professor", [("/api/painel/professor", "painel-professor"),
                                                 ("/api/painel/professor/atividades", "painel-professor-atividades")]),
        ("admin@demo.invalid", "administrador", [
            ("/api/painel/administrador", "painel-administrador"), ("/api/gestao/usuarios", "usuarios"),
            ("/api/gestao/turmas", "turmas"), ("/api/gestao/feedback", "mensagens")]),
    ):
        c = app.test_client()
        r = c.post("/api/conta/entrar", json={"email": email, "senha": demo.DEMO_PASSWORD}, headers=h)
        assert r.status_code == 200, r.get_json()
        for url, nome in saidas:
            write_json(out, f"api/demo/{nome}", c.get(url).get_json())


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "site"
    if out.exists():
        shutil.rmtree(out)
    (out / "static").mkdir(parents=True)
    for sub in ("css", "js", "demo", "fonts", "img"):
        shutil.copytree(ROOT / "backend" / "static" / sub, out / "static" / sub)

    for page in ("index.html", "atlas.html", "glossario.html", "aulas.html", "quizzes.html", "conteudo.html", "admin.html", "entrar.html", "painel.html", "suporte.html", "privacidade.html"):
        html = (ROOT / "backend" / "static" / page).read_text(encoding="utf-8")
        html = html.replace('<meta charset="utf-8">',
                            '<meta charset="utf-8">\n  <meta name="anatomilibras-modo" content="estatico">', 1)
        (out / page).write_text(html, encoding="utf-8")
    (out / ".nojekyll").write_text("")

    with tempfile.TemporaryDirectory() as tmp:
        db_path = str(Path(tmp) / "build.db")
        app = create_app(db_path)
        client = app.test_client()
        get = lambda url: client.get(url).get_json()  # noqa: E731
        systems = get("/api/systems")
        write_json(out, "api/systems", systems)
        write_json(out, "api/credits", get("/api/credits"))
        term_list = get("/api/terms")
        write_json(out, "api/terms", term_list)
        terms = {t["slug"] for t in term_list}
        for s in systems:
            atlas = get(f"/api/systems/{s['slug']}/atlas")
            write_json(out, f"api/systems/{s['slug']}/atlas", atlas)
            for st in atlas["structures"]:
                detail = get(f"/api/structures/{st['slug']}")
                write_json(out, f"api/structures/{st['slug']}", detail)
        for t in terms:
            write_json(out, f"api/terms/{t}", get(f"/api/terms/{t}"))
        from backend import aulas, db as dbm
        with dbm.connect(db_path) as conn:
            for rel, payload in aulas.export_static(conn).items():
                write_json(out, rel, payload)
        export_demo(app, db_path, out)
    print(f"Site estático gerado em {out}")


if __name__ == "__main__":
    main()
