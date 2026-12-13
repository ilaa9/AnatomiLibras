import io
import os
import time

import pytest

from backend import db as dbm
from backend import glossary
from backend.app import create_app

TOKEN = "token-de-teste"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
FAKE_MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 64
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


@pytest.fixture()
def app(tmp_path):
    app = create_app(str(tmp_path / "t.db"))
    app.config["ADMIN_TOKEN"] = TOKEN
    app.config["UPLOAD_DIR"] = str(tmp_path / "up")
    os.makedirs(app.config["UPLOAD_DIR"])
    return app


@pytest.fixture()
def client(app):
    return app.test_client()


def upload(client, path, data, name="sinal.mp4", content=FAKE_MP4, headers=AUTH):
    data = dict(data)
    data["file"] = (io.BytesIO(content), name)
    return client.post(path, data=data, headers=headers, content_type="multipart/form-data")


def files(app):
    return sorted(os.listdir(app.config["UPLOAD_DIR"]))


# ------------------------------------------------------------- consulta pública
def test_list_terms_returns_all_with_sign_labels(client):
    terms = client.get("/api/terms").json
    assert len(terms) == 28
    # o glossário traz só vídeos de DEMONSTRAÇÃO: nenhum termo vem com sinal provisório ou validado
    assert all(t["sign_status"] == "demonstracao" for t in terms)
    assert [t["name"] for t in terms][:2] == ["Aorta", "Artéria femoral"]


def test_search_prefix_first_and_accent_insensitive(client):
    names = [t["name"] for t in client.get("/api/terms?q=femur").json]
    assert names == ["Fêmur"]
    names = [t["name"] for t in client.get("/api/terms?q=ARTERIA").json]
    assert names == ["Artéria femoral", "Artérias ilíacas comuns"]
    # prefixo de palavra: "maior" encontra "Peitoral maior"; prefixo do nome vem antes
    ranked = [t["name"] for t in client.get("/api/terms?q=c").json]
    assert ranked[0].lower().startswith("c")
    assert "Peitoral maior" in [t["name"] for t in client.get("/api/terms?q=maior").json]


def test_filter_by_system(client):
    muscular = client.get("/api/terms?system=muscular").json
    assert len(muscular) == 6 and all(t["system"]["slug"] == "muscular" for t in muscular)
    assert client.get("/api/terms?system=nervoso").json == []
    both = client.get("/api/terms?system=cardiovascular&q=aorta").json
    assert [t["name"] for t in both] == ["Aorta"]


def test_search_is_fast_with_500_terms(app, client):
    conn = dbm.connect(app.config["DB_PATH"])
    for i in range(500):
        conn.execute("INSERT INTO terms (slug, name_pt, definition, system_id) VALUES (?,?,?,1)",
                     (f"termo-{i}", f"Termo de teste {i}", "Definição de teste."))
    conn.commit()
    conn.close()
    t0 = time.perf_counter()
    r = client.get("/api/terms?q=teste 4&system=esqueletico")
    elapsed = time.perf_counter() - t0
    assert r.status_code == 200 and len(r.json) >= 10
    assert elapsed < 1.0


def test_term_detail_has_structures_and_empty_media(client):
    t = client.get("/api/terms/femur").json
    assert t["name"] == "Fêmur" and t["definition"]
    assert t["sign"]["status"] == "demonstracao" and "não é um sinal" in t["sign"]["label"]
    assert t["sign"]["video_url"] == "/static/demo/femur.mp4" and t["sign"]["validated_by"] is None
    assert t["image"]["url"] == "/static/demo/femur.jpg" and len(t["image"]["alt"]) > 10
    assert t["variants"] == []
    assert [s["slug"] for s in t["structures"]] == ["femur-direito", "femur-esquerdo"]
    assert client.get("/api/terms/nao-existe").status_code == 404


def test_public_api_is_read_only(client):
    assert client.post("/api/terms", json={"name": "X"}).status_code == 405
    assert client.put("/api/terms/femur", json={"name": "X"}).status_code in (401, 405, 503)


# ------------------------------------------------------------------- acesso
def test_admin_disabled_without_token(tmp_path):
    app = create_app(str(tmp_path / "t.db"))
    app.config["ADMIN_TOKEN"] = None
    r = app.test_client().post("/api/admin/terms", json={})
    assert r.status_code == 503 and "desativada" in r.json["error"]


def test_admin_rejects_missing_or_wrong_token(client):
    assert client.get("/api/admin/ping").status_code == 401
    assert client.get("/api/admin/ping", headers={"Authorization": "Bearer errado"}).status_code == 401
    assert client.get("/api/admin/ping", headers=AUTH).json == {"ok": True}


# ------------------------------------------------------------ cadastro e edição
def test_create_and_edit_term_with_history(client):
    body = {"name": "Úmero proximal", "definition": "Extremidade superior do úmero.", "system": "esqueletico"}
    r = client.post("/api/admin/terms", json=body, headers=AUTH)
    assert r.status_code == 201 and r.json["slug"] == "umero-proximal"
    assert r.json["sign"]["status"] == "sem_video"
    assert client.post("/api/admin/terms", json=body, headers=AUTH).status_code == 409

    r = client.put("/api/admin/terms/umero-proximal", json={"definition": "Parte superior do osso do braço."}, headers=AUTH)
    assert r.status_code == 200 and r.json["definition"].startswith("Parte superior")
    hist = client.get("/api/admin/terms/umero-proximal/history", headers=AUTH).json
    assert [h["action"] for h in hist] == ["editado", "criado"]
    assert client.get("/api/admin/terms/umero-proximal/history").status_code == 401


@pytest.mark.parametrize("body", [
    {"name": "A", "definition": "Definição válida de teste.", "system": "esqueletico"},
    {"name": "Nome ok", "definition": "curta", "system": "esqueletico"},
    {"name": "Nome ok", "definition": "Definição válida de teste.", "system": "inexistente"},
    {},
])
def test_create_term_validates_input(client, body):
    assert client.post("/api/admin/terms", json=body, headers=AUTH).status_code == 422


# ----------------------------------------------------------------- vídeo/validação
def test_video_upload_enters_as_provisional_and_validation_needs_validator(app, client):
    r = upload(client, "/api/admin/terms/femur/video", {})
    assert r.status_code == 200
    sign = r.json["sign"]
    assert sign["status"] == "provisorio" and sign["video_url"].startswith("/media/")
    assert client.get(sign["video_url"]).status_code == 200
    assert len(files(app)) == 1

    bad = client.put("/api/admin/terms/femur", json={"sign_status": "validado"}, headers=AUTH)
    assert bad.status_code == 422
    bad = client.put("/api/admin/terms/femur", json={"sign_status": "validado", "validated_by": "Ana"}, headers=AUTH)
    assert bad.status_code == 422  # falta o perfil

    ok = client.put("/api/admin/terms/femur", headers=AUTH,
                    json={"sign_status": "validado", "validated_by": "Ana Souza", "validator_profile": "pessoa_surda"})
    assert ok.status_code == 200
    s = ok.json["sign"]
    assert s["status"] == "validado" and s["validated_by"] == "Ana Souza"
    assert s["validator_label"] == "pessoa surda" and s["validated_at"]
    # o painel do atlas passa a receber a situação validada
    assert client.get("/api/structures/femur-direito").json["term"]["sign"]["status"] == "validado"

    # trocar o vídeo derruba a validação e apaga o arquivo antigo
    old = os.path.basename(s["video_url"])
    r = upload(client, "/api/admin/terms/femur/video", {})
    assert r.json["sign"]["status"] == "provisorio" and r.json["sign"]["validated_by"] is None
    assert old not in files(app) and len(files(app)) == 1


def test_cannot_change_status_without_real_video(client):
    # vídeo de demonstração nunca vira "provisório" ou "validado" sem o envio do vídeo real
    r = client.put("/api/admin/terms/femur", json={"sign_status": "validado", "validated_by": "A", "validator_profile": "ambos"}, headers=AUTH)
    assert r.status_code == 422 and "vídeo" in r.json["error"]
    r = client.put("/api/admin/terms/femur", json={"sign_status": "provisorio"}, headers=AUTH)
    assert r.status_code == 422
    r = client.put("/api/admin/terms/femur", json={"sign_status": "sem_video"}, headers=AUTH)
    assert r.status_code == 422
    # termo novo, sem nenhum vídeo
    client.post("/api/admin/terms", json={"name": "Termo teste", "definition": "Definição de teste.", "system": "esqueletico"}, headers=AUTH)
    r = client.put("/api/admin/terms/termo-teste", json={"sign_status": "provisorio"}, headers=AUTH)
    assert r.status_code == 422 and "vídeo" in r.json["error"]


def test_delete_video_returns_to_no_video(app, client):
    upload(client, "/api/admin/terms/femur/video", {})
    r = client.delete("/api/admin/terms/femur/video", headers=AUTH)
    assert r.json["sign"]["status"] == "sem_video" and r.json["sign"]["video_url"] is None
    assert files(app) == []
    assert os.path.exists(os.path.join(os.path.dirname(dbm.__file__), "static", "demo", "femur.mp4"))  # demonstração do repositório é preservada
    assert client.delete("/api/admin/terms/femur/video", headers=AUTH).status_code == 404


def test_upload_rejects_wrong_format_and_oversize(app, client, monkeypatch):
    r = upload(client, "/api/admin/terms/femur/video", {}, name="x.mp4", content=b"isto nao e um video" * 4)
    assert r.status_code == 415
    r = upload(client, "/api/admin/terms/femur/video", {}, name="x.exe", content=b"MZ" + b"\x00" * 40)
    assert r.status_code == 415
    monkeypatch.setattr(glossary, "MAX_VIDEO", 100)
    r = upload(client, "/api/admin/terms/femur/video", {}, content=FAKE_MP4 + b"\x00" * 200)
    assert r.status_code == 413
    assert files(app) == []
    assert client.post("/api/admin/terms/femur/video", headers=AUTH).status_code == 400


def test_upload_requires_token(client):
    assert upload(client, "/api/admin/terms/femur/video", {}, headers={}).status_code == 401


def test_image_requires_alt_text(app, client):
    r = upload(client, "/api/admin/terms/femur/image", {"alt": ""}, name="a.png", content=PNG)
    assert r.status_code == 422
    r = upload(client, "/api/admin/terms/femur/image", {"alt": "Desenho do fêmur em vista frontal"}, name="a.png", content=PNG)
    assert r.status_code == 200
    img = r.json["image"]
    assert img["alt"].startswith("Desenho") and img["url"].endswith(".png")
    r = upload(client, "/api/admin/terms/femur/image", {"alt": "Texto alternativo ok"}, name="a.svg", content=b"<svg/>")
    assert r.status_code == 415


# ---------------------------------------------------------------- variantes
def test_regional_variants_lifecycle(app, client):
    r = upload(client, "/api/admin/terms/femur/variants", {"region": "Nordeste", "notes": "Usado em Recife"})
    assert r.status_code == 201
    v = r.json["variants"][0]
    assert v["region"] == "Nordeste" and v["sign"]["status"] == "provisorio" and v["sign"]["video_url"]
    assert upload(client, "/api/admin/terms/femur/variants", {"region": "Nordeste"}).status_code == 409
    assert upload(client, "/api/admin/terms/femur/variants", {"region": "x"}).status_code == 422

    vid = v["id"]
    assert client.put(f"/api/admin/terms/femur/variants/{vid}", json={"status": "validado"}, headers=AUTH).status_code == 422
    r = client.put(f"/api/admin/terms/femur/variants/{vid}", headers=AUTH,
                   json={"status": "validado", "validated_by": "Prof. Lima", "validator_profile": "especialista_libras"})
    assert r.json["variants"][0]["sign"]["validator_label"] == "especialista em LIBRAS"
    assert client.get("/api/terms").json[0]["variant_count"] >= 0
    assert any(t["variant_count"] == 1 for t in client.get("/api/terms").json)

    r = client.delete(f"/api/admin/terms/femur/variants/{vid}", headers=AUTH)
    assert r.json["variants"] == [] and files(app) == []
    assert client.delete(f"/api/admin/terms/femur/variants/{vid}", headers=AUTH).status_code == 404


def test_history_records_every_change(client):
    upload(client, "/api/admin/terms/aorta/video", {})
    client.put("/api/admin/terms/aorta", headers=AUTH,
               json={"sign_status": "validado", "validated_by": "Ana", "validator_profile": "ambos"})
    upload(client, "/api/admin/terms/aorta/variants", {"region": "Sul"})
    hist = client.get("/api/admin/terms/aorta/history", headers=AUTH).json
    assert [h["action"] for h in hist] == ["variante criada", "editado", "vídeo enviado"]
    assert all(h["actor"] and h["at"] for h in hist)


# ------------------------------------------------------------ integridade no banco
def test_database_blocks_validated_without_validator(app):
    conn = dbm.connect(app.config["DB_PATH"])
    conn.execute("UPDATE terms SET sign_status='provisorio', video_url='/media/x.mp4' WHERE slug='femur'")
    with pytest.raises(Exception):
        conn.execute("UPDATE terms SET sign_status='validado' WHERE slug='femur'")
    with pytest.raises(Exception):
        conn.execute("UPDATE terms SET image_url='/media/a.png', image_alt=NULL WHERE slug='femur'")  # sem texto alternativo
    conn.close()


def test_media_route_blocks_path_traversal(client):
    assert client.get("/media/../backend/app.py").status_code == 404
    assert client.get("/media/..%2f..%2fetc%2fpasswd").status_code == 404
