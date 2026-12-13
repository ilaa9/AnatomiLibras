import math

import pytest

from backend import atlas_data, db as dbm
from backend.app import create_app


@pytest.fixture()
def app(tmp_path):
    return create_app(str(tmp_path / "teste.db"))


@pytest.fixture()
def client(app):
    return app.test_client()


def test_health(client):
    assert client.get("/api/health").json == {"status": "ok"}


def test_systems_lists_eight_systems_and_flags_models(client):
    data = client.get("/api/systems").json
    assert [s["slug"] for s in data] == [s for s, _ in atlas_data.SYSTEMS]
    assert len(data) == 8
    with_model = {s["slug"] for s in data if s["has_model"]}
    assert with_model == {"esqueletico", "muscular", "cardiovascular"}


def test_atlas_returns_structures_geometry_and_license(client):
    data = client.get("/api/systems/esqueletico/atlas").json
    assert data["system"]["name"] == "Sistema esquelético"
    assert data["model"]["license"] and data["model"]["author"] and data["model"]["source"]
    assert len(data["structures"]) >= 20
    for s in data["structures"]:
        assert s["geometry"], s["slug"]
        assert s["name"] and s["description"] and s["term"]


def test_system_without_model_returns_notice(client):
    data = client.get("/api/systems/nervoso/atlas").json
    assert data["model"] is None
    assert data["structures"] == []
    assert "modelo 3D" in data["message"]


def test_unknown_system_and_structure_are_404(client):
    assert client.get("/api/systems/nao-existe/atlas").status_code == 404
    r = client.get("/api/structures/nao-existe")
    assert r.status_code == 404 and "error" in r.json


def test_structure_detail_links_term_without_video(client):
    data = client.get("/api/structures/femur-direito").json
    assert data["name"] == "Fêmur direito"
    assert data["system"]["slug"] == "esqueletico"
    term = data["term"]
    assert term["slug"] == "femur" and term["definition"]
    # nenhum sinal é inventado: o vídeo é só demonstração e o rótulo diz que não é um sinal em LIBRAS
    assert term["sign"]["status"] == "demonstracao"
    assert "não é um sinal em LIBRAS" in term["sign"]["label"]


def test_left_and_right_share_one_glossary_term(client):
    a = client.get("/api/structures/femur-direito").json["term"]["slug"]
    b = client.get("/api/structures/femur-esquerdo").json["term"]["slug"]
    assert a == b == "femur"
    assert client.get("/api/terms/femur").json["name"] == "Fêmur"


def test_term_with_video_exposes_status_and_url(app, client):
    conn = dbm.connect(app.config["DB_PATH"])
    conn.execute("UPDATE terms SET sign_status='provisorio', video_url='/static/media/demo.mp4' WHERE slug='femur'")
    conn.commit()
    conn.close()
    sign = client.get("/api/structures/femur-direito").json["term"]["sign"]
    assert sign["status"] == "provisorio"
    assert sign["video_url"] == "/static/media/demo.mp4"
    assert "provisório" in sign["label"]


def test_video_status_requires_video_url(app):
    conn = dbm.connect(app.config["DB_PATH"])
    with pytest.raises(Exception):
        conn.execute("UPDATE terms SET sign_status='validado', video_url=NULL WHERE slug='femur'")
    conn.close()


def test_search_is_accent_and_case_insensitive(client):
    names = [s["name"] for s in client.get("/api/structures?q=FEMUR").json]
    assert names == ["Fêmur direito", "Fêmur esquerdo"]
    only_muscles = client.get("/api/structures?system=muscular").json
    assert only_muscles and all(s["system"]["slug"] == "muscular" for s in only_muscles)


def test_credits_cover_every_model(client):
    credits = client.get("/api/credits").json
    assert {c["system"]["slug"] for c in credits} == {"esqueletico", "muscular", "cardiovascular"}
    for c in credits:
        assert c["license"] and c["author"] and c["source"] and c["structure_count"] > 0


@pytest.mark.parametrize("missing", ["author", "source", "license", "title"])
def test_model_registration_requires_license_fields(app, missing):
    conn = dbm.connect(app.config["DB_PATH"])
    meta = dict(system_slug="nervoso", title="T", author="A", source="S", license="CC0-1.0")
    meta[missing] = "   "
    with pytest.raises(ValueError):
        dbm.register_model(conn, **meta)
    conn.close()


def test_database_rejects_model_without_license(app):
    conn = dbm.connect(app.config["DB_PATH"])
    with pytest.raises(Exception):
        conn.execute(
            "INSERT INTO models (system_id, title, author, source, license) VALUES (1,'t','a','s','')")
    conn.close()


def test_every_structure_has_a_licensed_model(app):
    conn = dbm.connect(app.config["DB_PATH"])
    orphans = conn.execute(
        """SELECT st.slug FROM structures st LEFT JOIN models m ON m.id = st.model_id
           WHERE m.id IS NULL OR trim(m.license) = ''""").fetchall()
    conn.close()
    assert orphans == []


def test_geometry_is_finite_and_in_body_bounds():
    def nums(g):
        if g["type"] == "ellipsoid":
            yield from g["c"]; yield from g["r"]
        else:
            for p in g["pts"]:
                yield from p
            r = g["r"]
            yield from (r if isinstance(r, list) else [r])
    for s in atlas_data.STRUCTURES:
        for g in s["geometry"]:
            for v in nums(g):
                assert math.isfinite(v)
            if g["type"] == "tube":
                for p in g["pts"]:
                    assert -0.4 < p[0] < 0.4 and 0 <= p[1] <= 1.8 and -0.2 < p[2] < 0.2, s["slug"]


def test_right_structures_are_on_negative_x():
    """O lado direito do paciente aparece à esquerda da tela (x negativo) na vista frontal."""
    for s in atlas_data.STRUCTURES:
        if s["name"].endswith(("direito", "direita", "direitas")):
            xs = [p[0] for g in s["geometry"] if g["type"] == "tube" for p in g["pts"]] + \
                 [g["c"][0] for g in s["geometry"] if g["type"] == "ellipsoid"]
            assert sum(xs) / len(xs) < 0, s["slug"]


def test_index_and_security_headers(client):
    r = client.get("/")
    assert r.status_code == 200 and 'lang="pt-BR"' in r.get_data(as_text=True)
    assert "script-src 'self'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_static_assets_are_served(client):
    for path in ("/static/js/atlas.js", "/static/js/viewer.js", "/static/css/style.css"):
        assert client.get(path).status_code == 200
