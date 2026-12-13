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


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "site"
    if out.exists():
        shutil.rmtree(out)
    (out / "static").mkdir(parents=True)
    for sub in ("css", "js", "demo"):
        shutil.copytree(ROOT / "backend" / "static" / sub, out / "static" / sub)

    for page in ("index.html", "glossario.html", "admin.html"):
        html = (ROOT / "backend" / "static" / page).read_text(encoding="utf-8")
        html = html.replace('<meta charset="utf-8">',
                            '<meta charset="utf-8">\n  <meta name="anatomilibras-modo" content="estatico">', 1)
        (out / page).write_text(html, encoding="utf-8")
    (out / ".nojekyll").write_text("")

    with tempfile.TemporaryDirectory() as tmp:
        client = create_app(str(Path(tmp) / "build.db")).test_client()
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
    print(f"Site estático gerado em {out}")


if __name__ == "__main__":
    main()
