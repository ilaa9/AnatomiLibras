"""Sprint 4: videoaulas, quizzes, progresso, gestão de conteúdo e acompanhamento da turma."""
import io
import os

import pytest

from backend import aulas, contas, db as dbm, demo
from backend.app import create_app

H = {"X-Requested-With": "anatomilibras"}
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64
VTT = "WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nOlá\n"


@pytest.fixture
def app(tmp_path):
    contas.reset_limits()
    path = str(tmp_path / "t.db")
    os.environ["ANATOMILIBRAS_UPLOADS"] = str(tmp_path / "up")
    app = create_app(path)
    app.config["TESTING"] = True
    with dbm.connect(path) as conn:
        app.ids = demo.build_demo(conn)
        # segunda instituição, para provar o isolamento
        stamp = contas.iso(contas.now())
        inst = conn.execute("INSERT INTO institutions (name, code, created_at) VALUES (?,?,?)", ("Outra instituição", "INST-OUTRA2", stamp)).lastrowid
        pw = contas.hash_password(demo.DEMO_PASSWORD)
        for name, email, role in (("Admin B", "admin-b@demo.invalid", "administrador"), ("Prof B", "prof-b@demo.invalid", "professor"),
                                  ("Aluno B", "aluno-b@demo.invalid", "estudante")):
            conn.execute("INSERT INTO users (name, email, password_hash, role, institution_id, consent_at, created_at) VALUES (?,?,?,?,?,?,?)",
                         (name, email, pw, role, inst, stamp, stamp))
        conn.commit()
    return app


def login(app, email=None):
    c = app.test_client()
    if email:
        r = c.post("/api/conta/entrar", json={"email": email, "senha": demo.DEMO_PASSWORD}, headers=H)
        assert r.status_code == 200, r.json
    return c


estudante = lambda app: login(app, "estudante@demo.invalid")  # noqa: E731
professor = lambda app: login(app, "professor@demo.invalid")  # noqa: E731
admin = lambda app: login(app, "admin@demo.invalid")  # noqa: E731
anonimo = lambda app: login(app)  # noqa: E731

LESSON = {
    "titulo": "Ossos da mão", "resumo": "Uma aula curta de teste sobre os ossos da mão.", "sistema": "esqueletico", "nivel": "introdutorio",
    "duracao_min": 4, "objetivos": ["Nomear os ossos da mão."], "termos": ["radio"], "publicada": True,
    "capitulos": [{"titulo": "Introdução", "texto": "Texto do primeiro capítulo.", "inicio_s": 0},
                  {"titulo": "Detalhes", "texto": "Texto do segundo capítulo.", "inicio_s": 20}],
}


def correct_answers(app, slug):
    """Respostas 100% certas, lidas direto do banco (a API pública nunca as mostra)."""
    with dbm.connect(app.config["DB_PATH"]) as conn:
        q = conn.execute("SELECT id FROM quizzes WHERE slug = ?", (slug,)).fetchone()["id"]
        out = {}
        for r in conn.execute("SELECT id FROM questions WHERE quiz_id = ?", (q,)).fetchall():
            out[str(r["id"])] = [o["id"] for o in conn.execute("SELECT id FROM options WHERE question_id = ? AND is_correct = 1", (r["id"],))]
        return out


# ------------------------------------------------------------- conteúdo inicial
def test_seed_has_six_lessons_and_quizzes_without_invented_signs(app):
    lessons = anonimo(app).get("/api/aulas").json
    assert len(lessons) == 6
    for l in lessons:
        assert l["video"]["status"] == "demonstracao" and "não é uma aula gravada" in l["video"]["label"]
        assert l["libras"]["status"] == "sem_video" and l["libras"]["video_url"] is None  # nenhum sinal inventado
        assert l["has_captions"] and l["quiz"] and l["chapters"] >= 4
    quizzes = anonimo(app).get("/api/quizzes").json
    assert len(quizzes) == 9 and all(q["question_count"] == (9 if q["slug"].startswith("sinais-") else 6) for q in quizzes)  # 6 das aulas + 3 de sinal, termo e 3D


def test_seed_questions_are_well_formed(app):
    with dbm.connect(app.config["DB_PATH"]) as conn:
        for q in conn.execute("SELECT id, kind FROM questions").fetchall():
            opts = conn.execute("SELECT is_correct FROM options WHERE question_id = ?", (q["id"],)).fetchall()
            right = sum(o["is_correct"] for o in opts)
            assert len(opts) >= 2
            if q["kind"] == "multipla":
                assert 1 <= right < len(opts)
            else:
                assert right == 1
        assert conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 63
        assert conn.execute("SELECT COUNT(*) FROM questions WHERE term_id IS NULL").fetchone()[0] < 10


def test_seed_is_idempotent(app):
    with dbm.connect(app.config["DB_PATH"]) as conn:
        aulas.seed_aulas(conn)
        assert conn.execute("SELECT COUNT(*) FROM lessons").fetchone()[0] == 6


def test_lesson_detail_has_chapters_terms_captions_and_quiz(app):
    d = anonimo(app).get("/api/aulas/esqueleto-axial").json
    assert [c["position"] for c in d["chapters"]] == [1, 2, 3, 4]
    assert d["chapters"][0]["start_s"] == 0 and d["chapters"][1]["start_s"] > 0
    assert d["chapters"][1]["start_label"].count(":") == 1
    assert d["video"]["captions_url"].endswith(".vtt") and d["objectives"] and d["transcript"]
    assert {t["slug"] for t in d["terms"]} >= {"cranio", "sacro"} and all(t["sign_label"] for t in d["terms"])
    assert d["quiz"]["slug"] == "esqueleto-axial-quiz"
    assert anonimo(app).get("/api/aulas/nao-existe").status_code == 404


def test_demo_media_files_exist_and_captions_are_webvtt(app):
    root = os.path.join(os.path.dirname(dbm.__file__), "static", "demo", "aulas")
    for l in anonimo(app).get("/api/aulas").json:
        assert os.path.exists(os.path.join(root, f"{l['slug']}.mp4"))
        assert open(os.path.join(root, f"{l['slug']}.vtt"), encoding="utf-8").read().startswith("WEBVTT")


# -------------------------------------------------------------------- quizzes
def test_quiz_for_taking_never_leaks_answers(app):
    d = anonimo(app).get("/api/quizzes/esqueleto-axial-quiz").json
    assert len(d["questions"]) == 6
    flat = str(d)
    for banned in ("correct", "explanation", "is_correct", "right"):
        assert banned not in flat
    assert all(len(q["options"]) >= 2 for q in d["questions"])


def test_grading_all_correct_and_all_wrong(app):
    c = anonimo(app)
    ok = c.post("/api/quizzes/esqueleto-axial-quiz/responder", json={"respostas": correct_answers(app, "esqueleto-axial-quiz")}, headers=H).json
    assert ok["summary"]["score"] == 6 and ok["summary"]["percent"] == 100 and ok["summary"]["passed"] is True
    assert all(q["correct"] and q["explanation"] for q in ok["questions"])
    assert ok["summary"]["saved"] is False and "conta" in ok["summary"]["not_saved_reason"]
    blank = c.post("/api/quizzes/esqueleto-axial-quiz/responder", json={"respostas": {}}, headers=H).json
    assert blank["summary"]["score"] == 0 and blank["summary"]["passed"] is False and all(q["blank"] for q in blank["questions"])


def test_multiple_choice_is_all_or_nothing(app):
    answers = correct_answers(app, "esqueleto-axial-quiz")
    with dbm.connect(app.config["DB_PATH"]) as conn:
        qid = conn.execute("SELECT id FROM questions WHERE kind = 'multipla' AND quiz_id = (SELECT id FROM quizzes WHERE slug = 'esqueleto-axial-quiz')").fetchone()["id"]
    assert len(answers[str(qid)]) == 2
    answers[str(qid)] = answers[str(qid)][:1]  # só metade das corretas
    r = anonimo(app).post("/api/quizzes/esqueleto-axial-quiz/responder", json={"respostas": answers}, headers=H).json
    assert r["summary"]["score"] == 5
    wrong = next(q for q in r["questions"] if q["id"] == qid)
    assert wrong["correct"] is False and len(wrong["right"]) == 2 and wrong["term"]["slug"]


def test_grading_rejects_forged_answers(app):
    c, url = anonimo(app), "/api/quizzes/esqueleto-axial-quiz/responder"
    other = correct_answers(app, "musculos-membros-quiz")
    assert c.post(url, json={"respostas": other}, headers=H).status_code == 422          # perguntas de outro quiz
    qid = next(iter(correct_answers(app, "esqueleto-axial-quiz")))
    assert c.post(url, json={"respostas": {qid: [999999]}}, headers=H).status_code == 422  # opção que não existe
    assert c.post(url, json={"respostas": {qid: "a"}}, headers=H).status_code == 422
    assert c.post(url, json={"respostas": {qid: [True]}}, headers=H).status_code == 422
    assert c.post(url, json={"respostas": [1]}, headers=H).status_code == 422
    two = correct_answers(app, "esqueleto-axial-quiz")[qid] * 2 + [next(iter(correct_answers(app, "musculos-membros-quiz").values()))[0]]
    assert c.post(url, json={"respostas": {qid: two}}, headers=H).status_code == 422
    assert c.post(url, json={"respostas": {}}).status_code == 403                          # sem o cabeçalho anti-CSRF


def test_single_choice_rejects_two_options(app):
    with dbm.connect(app.config["DB_PATH"]) as conn:
        q = conn.execute("SELECT id FROM questions WHERE kind = 'unica' ORDER BY id LIMIT 1").fetchone()["id"]
        qz = conn.execute("SELECT slug FROM quizzes WHERE id = (SELECT quiz_id FROM questions WHERE id = ?)", (q,)).fetchone()["slug"]
        ids = [o["id"] for o in conn.execute("SELECT id FROM options WHERE question_id = ?", (q,))][:2]
    r = anonimo(app).post(f"/api/quizzes/{qz}/responder", json={"respostas": {str(q): ids}}, headers=H)
    assert r.status_code == 422


def test_student_attempt_is_saved_and_feeds_results(app):
    c = estudante(app)
    with dbm.connect(app.config["DB_PATH"]) as conn:
        before = conn.execute("SELECT COUNT(*) FROM results WHERE user_id = ?", (app.ids["estudantes"][0],)).fetchone()[0]
    r = c.post("/api/quizzes/esqueleto-axial-quiz/responder", json={"respostas": correct_answers(app, "esqueleto-axial-quiz")}, headers=H).json
    assert r["summary"]["saved"] is True
    hist = c.get("/api/quizzes/esqueleto-axial-quiz/tentativas").json
    assert hist[0]["percent"] == 100 and hist[0]["passed"] is True
    with dbm.connect(app.config["DB_PATH"]) as conn:
        assert conn.execute("SELECT COUNT(*) FROM results WHERE user_id = ?", (app.ids["estudantes"][0],)).fetchone()[0] == before + 1
        last = conn.execute("SELECT activity, theme, score, max_score FROM results WHERE user_id = ? ORDER BY id DESC LIMIT 1", (app.ids["estudantes"][0],)).fetchone()
    assert (last["activity"], last["theme"], last["score"], last["max_score"]) == ("Quiz: esqueleto axial", "esqueletico", 6, 6)
    mine = next(q for q in c.get("/api/quizzes").json if q["slug"] == "esqueleto-axial-quiz")["mine"]
    assert mine["best_percent"] == 100 and mine["passed"] is True and mine["attempts"] >= 1
    assert estudante(app).get("/api/painel/estudante").json["aprendizagem"]["tentativas"] >= 1


def test_staff_attempt_is_a_preview_and_not_saved(app):
    r = professor(app).post("/api/quizzes/esqueleto-axial-quiz/responder", json={"respostas": {}}, headers=H).json
    assert r["summary"]["saved"] is False and "pré-visualização" in r["summary"]["not_saved_reason"]
    assert professor(app).get("/api/quizzes/esqueleto-axial-quiz/tentativas").status_code == 403
    assert anonimo(app).get("/api/quizzes/esqueleto-axial-quiz/tentativas").status_code == 401


# ------------------------------------------------------------------- progresso
def test_progress_resume_complete_and_undo(app):
    c = estudante(app)
    url = "/api/aulas/esqueleto-axial/progresso"
    assert c.post(url, json={"posicao_s": 37}, headers=H).json == {"posicao_s": 37, "concluida": False, "concluida_em": None}
    assert c.get("/api/aulas/esqueleto-axial").json["progress"]["posicao_s"] == 37
    done = c.post(url, json={"posicao_s": 0, "concluida": True}, headers=H).json
    assert done["concluida"] is True and done["concluida_em"]
    again = c.post(url, json={"posicao_s": 12}, headers=H).json
    assert again["concluida"] is True and again["concluida_em"] == done["concluida_em"]  # continua concluída
    assert c.post(url, json={"posicao_s": 0, "concluida": False}, headers=H).json["concluida"] is False
    assert c.post(url, json={"posicao_s": -3}, headers=H).status_code == 400
    assert c.post(url, json={"posicao_s": 1}).status_code == 403


def test_progress_requires_a_student(app):
    url = "/api/aulas/esqueleto-axial/progresso"
    assert anonimo(app).post(url, json={"posicao_s": 1}, headers=H).status_code == 401
    assert professor(app).post(url, json={"posicao_s": 1}, headers=H).status_code == 403
    assert anonimo(app).get("/api/aulas/esqueleto-axial").json["progress"] is None


# ----------------------------------------------------------- gestão de aulas
def test_students_and_visitors_cannot_manage_content(app):
    for c in (anonimo(app), estudante(app)):
        assert c.get("/api/conteudo/aulas").status_code in (401, 403)
        assert c.post("/api/conteudo/aulas", json=LESSON, headers=H).status_code in (401, 403)
        assert c.post("/api/conteudo/quizzes", json={}, headers=H).status_code in (401, 403)


def test_professor_creates_lesson_draft_then_publishes(app):
    p = professor(app)
    draft = {**LESSON, "publicada": False}
    r = p.post("/api/conteudo/aulas", json=draft, headers=H)
    assert r.status_code == 201
    slug = r.json["slug"]
    assert r.json["published"] is False and r.json["origin"] == "instituicao" and r.json["can_edit"] is True
    assert r.json["transcript"].startswith("Introdução")  # transcrição automática a partir dos capítulos
    assert [t["slug"] for t in r.json["terms"]] == ["radio"]
    # rascunho: ninguém de fora vê
    assert estudante(app).get(f"/api/aulas/{slug}").status_code == 404
    assert slug not in [l["slug"] for l in estudante(app).get("/api/aulas").json]
    assert p.put(f"/api/conteudo/aulas/{slug}", json=LESSON, headers=H).status_code == 200
    # publicada: o estudante da mesma instituição vê; visitante e outra instituição, não
    assert estudante(app).get(f"/api/aulas/{slug}").status_code == 200
    assert anonimo(app).get(f"/api/aulas/{slug}").status_code == 404
    assert login(app, "aluno-b@demo.invalid").get(f"/api/aulas/{slug}").status_code == 404
    assert login(app, "prof-b@demo.invalid").get(f"/api/conteudo/aulas/{slug}").status_code == 404


def test_lesson_validation(app):
    p = professor(app)
    bad = lambda **kw: p.post("/api/conteudo/aulas", json={**LESSON, **kw}, headers=H).status_code  # noqa: E731
    assert bad(titulo="ab") == 400
    assert bad(sistema="inexistente") == 422
    assert bad(nivel="mestre") == 422
    assert bad(objetivos=[]) == 400
    assert bad(capitulos=[]) == 400
    assert bad(capitulos=[{"titulo": "A1", "texto": "Texto válido aqui.", "inicio_s": 30}, {"titulo": "B1", "texto": "Outro texto válido.", "inicio_s": 10}]) == 422
    assert bad(termos=["termo-que-nao-existe"]) == 422
    assert bad(duracao_min=0) == 400
    assert bad(publicada="sim") == 400


def test_edit_permissions_between_professors_and_admin(app):
    slug = professor(app).post("/api/conteudo/aulas", json=LESSON, headers=H).json["slug"]
    pb, ab = login(app, "prof-b@demo.invalid"), login(app, "admin-b@demo.invalid")
    assert pb.put(f"/api/conteudo/aulas/{slug}", json=LESSON, headers=H).status_code == 404   # outra instituição nem enxerga
    assert ab.delete(f"/api/conteudo/aulas/{slug}", headers=H).status_code == 404
    assert admin(app).put(f"/api/conteudo/aulas/{slug}", json={**LESSON, "titulo": "Editada pelo admin"}, headers=H).status_code == 200
    # outro professor da mesma instituição, mas que não é o autor
    with dbm.connect(app.config["DB_PATH"]) as conn:
        inst = conn.execute("SELECT id FROM institutions WHERE code = 'INST-DEMO22'").fetchone()["id"]
        stamp = contas.iso(contas.now())
        conn.execute("INSERT INTO users (name, email, password_hash, role, institution_id, consent_at, created_at) VALUES (?,?,?,?,?,?,?)",
                     ("Prof C", "prof-c@demo.invalid", contas.hash_password(demo.DEMO_PASSWORD), "professor", inst, stamp, stamp))
        conn.commit()
    pc = login(app, "prof-c@demo.invalid")
    assert pc.put(f"/api/conteudo/aulas/{slug}", json=LESSON, headers=H).status_code == 403
    assert pc.get(f"/api/conteudo/aulas/{slug}").json["can_edit"] is False
    assert admin(app).delete(f"/api/conteudo/aulas/{slug}", headers=H).status_code == 200
    assert professor(app).get(f"/api/conteudo/aulas/{slug}").status_code == 404


def test_platform_content_is_read_only(app):
    for c in (professor(app), admin(app)):
        assert c.put("/api/conteudo/aulas/esqueleto-axial", json=LESSON, headers=H).status_code == 403
        assert c.delete("/api/conteudo/aulas/esqueleto-axial", headers=H).status_code == 403
        assert c.post("/api/conteudo/quizzes/esqueleto-axial-quiz/perguntas", json={}, headers=H).status_code == 403
    listed = {l["slug"]: l for l in professor(app).get("/api/conteudo/aulas").json}
    assert listed["esqueleto-axial"]["can_edit"] is False and listed["esqueleto-axial"]["origin"] == "plataforma"


# ------------------------------------------------------------------ mídia
def test_video_captions_and_libras_uploads(app):
    p, a = professor(app), admin(app)
    slug = p.post("/api/conteudo/aulas", json=LESSON, headers=H).json["slug"]
    up = lambda c, kind, data, name, **form: c.post(f"/api/conteudo/aulas/{slug}/{kind}", headers=H, content_type="multipart/form-data",  # noqa: E731
                                                       data={"file": (io.BytesIO(data), name), **form})
    # legenda exige vídeo
    assert up(p, "legendas", VTT.encode(), "a.vtt").status_code == 409
    assert up(p, "video", b"nao e video", "a.mp4").status_code == 415
    r = up(p, "video", MP4, "a.mp4")
    assert r.status_code == 200 and r.json["video"]["status"] == "publicado" and r.json["video"]["video_url"].startswith("/media/")
    assert up(p, "legendas", b"nao e vtt", "a.vtt").status_code == 415
    assert up(p, "legendas", b"WEBVTT sem tempos", "a.vtt").status_code == 415
    assert up(p, "legendas", "WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nÉ".encode("latin-1"), "a.vtt").status_code == 415
    r = up(p, "legendas", VTT.encode(), "a.vtt")
    assert r.status_code == 200 and r.json["video"]["captions_url"].endswith(".vtt")
    assert os.path.exists(os.path.join(app.config["UPLOAD_DIR"], r.json["video"]["captions_url"].split("/")[-1]))
    media = anonimo(app).get(r.json["video"]["captions_url"])
    assert media.status_code == 200 and media.data.decode().startswith("WEBVTT")
    # janela de LIBRAS: professor só envia como provisória
    r = up(p, "libras", MP4, "l.mp4")
    assert r.json["libras"]["status"] == "provisorio" and "aguardando validação" in r.json["libras"]["label"]
    assert up(p, "libras", MP4, "l.mp4", estado="validado", validado_por="Maria", perfil_validador="pessoa_surda").status_code == 403
    # administrador valida, mas precisa informar quem validou e o perfil
    assert a.put(f"/api/conteudo/aulas/{slug}/libras", json={"estado": "validado"}, headers=H).status_code == 400
    assert a.put(f"/api/conteudo/aulas/{slug}/libras", json={"estado": "validado", "validado_por": "Maria"}, headers=H).status_code == 422
    r = a.put(f"/api/conteudo/aulas/{slug}/libras", json={"estado": "validado", "validado_por": "Maria Souza", "perfil_validador": "ambos"}, headers=H)
    assert r.status_code == 200 and r.json["libras"]["status"] == "validado" and r.json["libras"]["validator_label"]
    assert a.put(f"/api/conteudo/aulas/{slug}/libras", json={"estado": "provisorio"}, headers=H).json["libras"]["validated_by"] is None
    # remover o vídeo remove também as legendas
    r = p.delete(f"/api/conteudo/aulas/{slug}/video", headers=H)
    assert r.json["video"]["status"] == "sem_video" and r.json["video"]["captions_url"] is None
    assert p.delete(f"/api/conteudo/aulas/{slug}/libras", headers=H).json["libras"]["status"] == "sem_video"
    assert p.put(f"/api/conteudo/aulas/{slug}/libras", json={"estado": "provisorio"}, headers=H).status_code == 409


def test_deleting_a_lesson_removes_its_media(app):
    p = professor(app)
    slug = p.post("/api/conteudo/aulas", json=LESSON, headers=H).json["slug"]
    url = p.post(f"/api/conteudo/aulas/{slug}/video", headers=H, content_type="multipart/form-data", data={"file": (io.BytesIO(MP4), "a.mp4")}).json["video"]["video_url"]
    path = os.path.join(app.config["UPLOAD_DIR"], url.split("/")[-1])
    assert os.path.exists(path)
    assert p.delete(f"/api/conteudo/aulas/{slug}", headers=H).status_code == 200
    assert not os.path.exists(path)


# ----------------------------------------------------------- gestão de quizzes
QUIZ = {"titulo": "Quiz da turma", "descricao": "Quiz de teste criado pelo professor.", "sistema": "esqueletico", "aprovacao": 70, "embaralhar": False}


def question(**kw):
    base = {"tipo": "unica", "enunciado": "Qual osso fica na coxa?", "explicacao": "O fêmur é o osso da coxa.", "termo": "femur",
            "opcoes": [{"texto": "Fêmur", "correta": True}, {"texto": "Úmero", "correta": False}]}
    return {**base, **kw}


def test_quiz_authoring_flow(app):
    p = professor(app)
    r = p.post("/api/conteudo/quizzes", json=QUIZ, headers=H)
    assert r.status_code == 201 and r.json["published"] is False and r.json["questions"] == []
    slug = r.json["slug"]
    assert p.put(f"/api/conteudo/quizzes/{slug}", json={**QUIZ, "publicado": True}, headers=H).status_code == 409   # sem perguntas
    assert p.post("/api/conteudo/quizzes", json={**QUIZ, "publicado": True}, headers=H).status_code == 409
    add = lambda q: p.post(f"/api/conteudo/quizzes/{slug}/perguntas", json=q, headers=H)  # noqa: E731
    assert add(question()).status_code == 201
    assert add(question(tipo="multipla", opcoes=[{"texto": "A", "correta": True}, {"texto": "B", "correta": True}, {"texto": "C", "correta": False}])).status_code == 201
    r = add({"tipo": "verdadeiro_falso", "enunciado": "O fêmur fica na coxa.", "explicacao": "Verdadeiro, é o osso da coxa.", "verdadeiro": True})
    assert r.status_code == 201
    vf = r.json["questions"][-1]
    assert [o["text"] for o in vf["options"]] == ["Verdadeiro", "Falso"] and vf["correct"] == [vf["options"][0]["id"]]
    assert r.json["questions"][0]["term"]["slug"] == "femur"
    # regras de cada tipo de pergunta
    assert add(question(opcoes=[{"texto": "A", "correta": True}, {"texto": "B", "correta": True}])).status_code == 422   # única com 2 corretas
    assert add(question(opcoes=[{"texto": "A", "correta": False}, {"texto": "B", "correta": False}])).status_code == 422
    assert add(question(opcoes=[{"texto": "A", "correta": True}])).status_code == 422
    assert add(question(opcoes=[{"texto": "A", "correta": True}, {"texto": "a", "correta": False}])).status_code == 422  # repetidas
    assert add(question(tipo="multipla", opcoes=[{"texto": "A", "correta": True}, {"texto": "B", "correta": True}])).status_code == 422  # todas corretas
    assert add(question(tipo="outro")).status_code == 422
    assert add(question(enunciado="oi")).status_code == 400
    assert add(question(termo="nao-existe")).status_code == 422
    assert add({"tipo": "verdadeiro_falso", "enunciado": "Sem gabarito aqui.", "explicacao": "Falta o campo."}).status_code == 422
    # publicar e o estudante responder
    assert p.put(f"/api/conteudo/quizzes/{slug}", json={**QUIZ, "publicado": True}, headers=H).json["published"] is True
    e = estudante(app)
    public = e.get(f"/api/quizzes/{slug}").json
    assert len(public["questions"]) == 3 and "correct" not in str(public)
    assert anonimo(app).get(f"/api/quizzes/{slug}").status_code == 404
    answers = {str(q["id"]): q["correct"] for q in p.get(f"/api/conteudo/quizzes/{slug}").json["questions"]}
    r = e.post(f"/api/quizzes/{slug}/responder", json={"respostas": answers}, headers=H).json
    assert r["summary"]["percent"] == 100 and r["summary"]["pass_percent"] == 70 and r["summary"]["saved"] is True


def test_question_edit_delete_and_unpublish_when_empty(app):
    p = professor(app)
    slug = p.post("/api/conteudo/quizzes", json=QUIZ, headers=H).json["slug"]
    qid = p.post(f"/api/conteudo/quizzes/{slug}/perguntas", json=question(), headers=H).json["questions"][0]["id"]
    p.put(f"/api/conteudo/quizzes/{slug}", json={**QUIZ, "publicado": True}, headers=H)
    r = p.put(f"/api/conteudo/quizzes/{slug}/perguntas/{qid}", json=question(enunciado="Qual osso forma a coxa?", opcoes=[{"texto": "Tíbia", "correta": False}, {"texto": "Fêmur", "correta": True}]), headers=H)
    assert r.status_code == 200 and r.json["questions"][0]["prompt"] == "Qual osso forma a coxa?" and len(r.json["questions"][0]["options"]) == 2
    assert p.put(f"/api/conteudo/quizzes/{slug}/perguntas/99999", json=question(), headers=H).status_code == 404
    r = p.delete(f"/api/conteudo/quizzes/{slug}/perguntas/{qid}", headers=H)
    assert r.json["questions"] == [] and r.json["published"] is False  # sem perguntas, volta a rascunho
    assert estudante(app).get(f"/api/quizzes/{slug}").status_code == 404


def test_quiz_can_link_to_visible_lesson_only(app):
    p = professor(app)
    assert p.post("/api/conteudo/quizzes", json={**QUIZ, "aula": "esqueleto-axial"}, headers=H).json["lesson"]["slug"] == "esqueleto-axial"
    assert p.post("/api/conteudo/quizzes", json={**QUIZ, "aula": "nao-existe"}, headers=H).status_code == 422
    other = login(app, "prof-b@demo.invalid").post("/api/conteudo/aulas", json=LESSON, headers=H).json["slug"]
    assert p.post("/api/conteudo/quizzes", json={**QUIZ, "aula": other}, headers=H).status_code == 422  # aula de outra instituição


def test_quiz_permissions(app):
    slug = professor(app).post("/api/conteudo/quizzes", json=QUIZ, headers=H).json["slug"]
    assert login(app, "prof-b@demo.invalid").post(f"/api/conteudo/quizzes/{slug}/perguntas", json=question(), headers=H).status_code == 404
    assert admin(app).post(f"/api/conteudo/quizzes/{slug}/perguntas", json=question(), headers=H).status_code == 201
    assert admin(app).delete(f"/api/conteudo/quizzes/{slug}", headers=H).status_code == 200
    assert professor(app).get(f"/api/conteudo/quizzes/{slug}").status_code == 404


# ------------------------------------------------------------- acompanhamento
def test_teacher_sees_hardest_questions_and_lesson_completion(app):
    d = professor(app).get("/api/painel/professor/atividades").json
    assert d["turma"]["nome"].startswith("Anatomia I") and d["estudantes"] == 12
    assert len(d["quizzes"]) == 9 and len(d["aulas"]) == 6
    assert all(0 <= q["media"] <= 100 for q in d["quizzes"] if q["media"] is not None)
    cardio = next(q for q in d["quizzes"] if q["slug"] == "coracao-grandes-vasos-quiz")
    scores = [p["acertos"] for p in cardio["perguntas"] if p["acertos"] is not None]
    assert scores == sorted(scores) and cardio["tentativas"] > 0 and cardio["estudantes"] <= 12   # pior pergunta primeiro
    assert any(a["concluida"] for a in d["aulas"])
    assert professor(app).get("/api/painel/professor/atividades?turma=999999").status_code == 404
    assert estudante(app).get("/api/painel/professor/atividades").status_code == 403
    assert login(app, "prof-b@demo.invalid").get("/api/painel/professor/atividades").json["turma"] is None


def test_teacher_cannot_read_another_teachers_class_activity(app):
    cid = professor(app).get("/api/painel/professor/atividades").json["turma"]["id"]
    assert login(app, "prof-b@demo.invalid").get(f"/api/painel/professor/atividades?turma={cid}").status_code == 404


def test_student_panel_shows_learning_summary(app):
    e = estudante(app)
    e.post("/api/aulas/esqueleto-axial/progresso", json={"posicao_s": 25}, headers=H)
    a = e.get("/api/painel/estudante").json["aprendizagem"]
    assert a["aulas_total"] == 6 and a["quizzes_total"] == 9
    assert any(x["slug"] == "esqueleto-axial" and x["posicao_label"] == "0:25" for x in a["continuar"])
    links = {s["nome"]: s["link"] for s in e.get("/api/painel/estudante").json["atalhos"]}
    assert links["Videoaulas"] == "aulas.html" and links["Quizzes"] == "quizzes.html"
    assert "Sprint 4" not in str(links)


def test_data_export_and_account_deletion_include_learning(app):
    e = estudante(app)
    e.post("/api/aulas/esqueleto-axial/progresso", json={"posicao_s": 5, "concluida": True}, headers=H)
    e.post("/api/quizzes/esqueleto-axial-quiz/responder", json={"respostas": {}}, headers=H)
    d = e.get("/api/conta/meus-dados").json
    assert any(x["aula"] == "esqueleto-axial" and x["concluida_em"] for x in d["aulas"])
    assert any(x["quiz"] == "esqueleto-axial-quiz" for x in d["tentativas_de_quiz"])
    uid = app.ids["estudantes"][0]
    assert e.delete("/api/conta", json={"senha": demo.DEMO_PASSWORD}, headers=H).status_code == 200
    with dbm.connect(app.config["DB_PATH"]) as conn:
        for table in ("attempts", "lesson_progress", "results"):
            assert conn.execute(f"SELECT COUNT(*) FROM {table} WHERE user_id = ?", (uid,)).fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM quizzes").fetchone()[0] == 9  # o conteúdo continua


def test_user_deletion_keeps_authored_content_without_author(app):
    p = professor(app)
    slug = p.post("/api/conteudo/aulas", json=LESSON, headers=H).json["slug"]
    assert p.delete("/api/conta", json={"senha": demo.DEMO_PASSWORD}, headers=H).status_code == 200
    d = admin(app).get(f"/api/conteudo/aulas/{slug}")
    assert d.status_code == 200 and d.json["can_edit"] is True  # o administrador segue podendo editar


def test_static_export_has_answers_only_for_platform_content(app):
    with dbm.connect(app.config["DB_PATH"]) as conn:
        professor(app).post("/api/conteudo/aulas", json=LESSON, headers=H)
        files = aulas.export_static(conn)
    assert {"api/aulas", "api/quizzes", "api/aulas/esqueleto-axial", "api/quizzes/esqueleto-axial-quiz"} <= set(files)
    assert len(files["api/aulas"]) == 6 and all(not k.endswith("ossos-da-mao") for k in files)
    q = files["api/quizzes/esqueleto-axial-quiz"]["questions"][0]
    assert q["correct"] and q["explanation"]


# ------------------------------------------------------------ LIBRAS nos quizzes
def _quiz_with_question(app, **kw):
    p = professor(app)
    slug = p.post("/api/conteudo/quizzes", json=QUIZ, headers=H).json["slug"]
    r = p.post(f"/api/conteudo/quizzes/{slug}/perguntas", json=question(**kw), headers=H)
    assert r.status_code == 201, r.json
    return p, slug, r.json["questions"][0]["id"]


def _upload_q(c, slug, qid, **form):
    return c.post(f"/api/conteudo/quizzes/{slug}/perguntas/{qid}/libras", headers=H, content_type="multipart/form-data",
                  data={"file": (io.BytesIO(MP4), "p.mp4"), **form})


def test_every_question_exposes_libras_state_and_never_invents_signs(app):
    q = estudante(app).get("/api/quizzes/esqueleto-axial-quiz").json
    assert all(x["libras"]["status"] == "sem_video" and x["libras"]["video_url"] is None for x in q["questions"])
    assert all("ainda não foi gravada em LIBRAS" in x["libras"]["label"] for x in q["questions"])


def test_correction_shows_the_glossary_sign_of_the_term_with_its_status(app):
    e = estudante(app)
    quiz = e.get("/api/quizzes/esqueleto-axial-quiz").json
    r = e.post("/api/quizzes/esqueleto-axial-quiz/responder", json={"respostas": {}}, headers=H).json
    signs = [d["sign"] for d in r["questions"] if d["term"]]
    assert signs and all(s["status"] == "demonstracao" and "não é um sinal em LIBRAS" in s["label"] for s in signs)
    assert quiz["questions"]


def test_professor_uploads_question_in_libras_as_provisional_and_only_admin_validates(app):
    p, slug, qid = _quiz_with_question(app)
    a = admin(app)
    r = _upload_q(p, slug, qid)
    lib = r.json["questions"][0]["libras"]
    assert r.status_code == 200 and lib["status"] == "provisorio" and lib["video_url"].startswith("/media/")
    assert _upload_q(p, slug, qid, estado="validado", validado_por="Maria", perfil_validador="ambos").status_code == 403
    assert a.put(f"/api/conteudo/quizzes/{slug}/perguntas/{qid}/libras", json={"estado": "validado"}, headers=H).status_code == 400
    r = a.put(f"/api/conteudo/quizzes/{slug}/perguntas/{qid}/libras",
              json={"estado": "validado", "validado_por": "Maria Souza", "perfil_validador": "pessoa_surda"}, headers=H)
    lib = r.json["questions"][0]["libras"]
    assert lib["status"] == "validado" and lib["validated_by"] == "Maria Souza" and lib["validator_label"] == "pessoa surda"
    assert not _upload_q(a, slug, qid, estado="validado").status_code == 200   # admin também precisa informar quem validou
    path = os.path.join(app.config["UPLOAD_DIR"], lib["video_url"].split("/")[-1])
    assert os.path.exists(path)
    r = p.delete(f"/api/conteudo/quizzes/{slug}/perguntas/{qid}/libras", headers=H)
    assert r.json["questions"][0]["libras"]["status"] == "sem_video" and not os.path.exists(path)
    assert p.put(f"/api/conteudo/quizzes/{slug}/perguntas/{qid}/libras", json={"estado": "provisorio"}, headers=H).status_code == 409


def test_question_libras_rejects_bad_files_and_outsiders(app):
    p, slug, qid = _quiz_with_question(app)
    bad = p.post(f"/api/conteudo/quizzes/{slug}/perguntas/{qid}/libras", headers=H, content_type="multipart/form-data",
                 data={"file": (io.BytesIO(b"nao e video"), "p.mp4")})
    assert bad.status_code == 415
    other = login(app, "prof-b@demo.invalid")
    assert _upload_q(other, slug, qid).status_code == 404
    assert _upload_q(estudante(app), slug, qid).status_code == 403
    assert _upload_q(anonimo(app), slug, qid).status_code in (401, 403)


def test_deleting_question_or_quiz_removes_libras_media(app):
    p, slug, qid = _quiz_with_question(app)
    url = _upload_q(p, slug, qid).json["questions"][0]["libras"]["video_url"]
    path = os.path.join(app.config["UPLOAD_DIR"], url.split("/")[-1])
    assert os.path.exists(path)
    p.delete(f"/api/conteudo/quizzes/{slug}", headers=H)
    assert not os.path.exists(path)


def _give_provisional_sign(app, term="femur"):
    with dbm.connect(app.config["DB_PATH"]) as conn:
        conn.execute("UPDATE terms SET sign_status = 'provisorio', video_url = '/static/demo/aorta.mp4' WHERE slug = ?", (term,))
        conn.commit()


def test_recognize_the_sign_question_needs_a_real_sign_and_hides_the_term(app):
    p = professor(app)
    slug = p.post("/api/conteudo/quizzes", json=QUIZ, headers=H).json["slug"]
    add = lambda **kw: p.post(f"/api/conteudo/quizzes/{slug}/perguntas", json=question(mostrar_sinal=True, **kw), headers=H)  # noqa: E731
    assert add().status_code == 422                       # o termo só tem vídeo de demonstração
    assert add(termo=None).status_code == 422             # sem termo
    _give_provisional_sign(app)
    r = add(enunciado="Qual termo este sinal representa?")
    assert r.status_code == 201 and r.json["questions"][0]["show_sign"] is True
    qid = r.json["questions"][0]["id"]
    p.put(f"/api/conteudo/quizzes/{slug}", json={**QUIZ, "publicado": True}, headers=H)
    e = estudante(app)
    pub = e.get(f"/api/quizzes/{slug}").json["questions"][0]
    assert pub["sign_prompt"]["video_url"] == f"api/quizzes/{slug}/perguntas/{qid}/sinal"   # endereço não revela o termo
    assert "femur" not in str(pub) and "aorta" not in str(pub)
    v = e.get(f"/api/quizzes/{slug}/perguntas/{qid}/sinal")
    assert v.status_code == 200 and v.headers["Cache-Control"] == "no-store"
    assert anonimo(app).get(f"/api/quizzes/{slug}/perguntas/{qid}/sinal").status_code == 404   # quiz de outra instituição
    assert e.get(f"/api/quizzes/{slug}/perguntas/999999/sinal").status_code == 404


# ------------------------------------------------ associação entre sinal em LIBRAS e imagem
def test_sign_term_3d_quizzes_are_seeded_with_all_six_modes_and_do_not_leak(app):
    quizzes = {q["slug"]: q for q in anonimo(app).get("/api/quizzes").json}
    assert {"sinais-termos-esqueleto", "sinais-termos-musculos", "sinais-termos-coracao-vasos"} <= set(quizzes)
    assert "sinais-imagens-esqueleto" not in quizzes   # versão anterior substituída
    q = anonimo(app).get("/api/quizzes/sinais-termos-esqueleto").json
    by = {x["media_mode"]: x for x in q["questions"]}
    assert set(by) == {"sinal_termo", "termo_sinal", "modelo_termo", "modelo_sinal", "sinal_imagem", "imagem_sinal", "avatar_termo", "avatar_modelo", "modelo_avatar"}
    assert all(len(x["options"]) == 4 for x in q["questions"])
    # sinal -> termo: enunciado em vídeo, alternativas em texto
    assert by["sinal_termo"]["prompt_media"]["type"] == "video" and by["sinal_termo"]["prompt_media"]["url"].endswith("/midia")
    assert all(o["media"] is None for o in by["sinal_termo"]["options"])
    # termo -> sinal: alternativas em vídeo; o enunciado já traz o termo
    assert by["termo_sinal"]["prompt_media"] is None and all(o["media"]["type"] == "video" for o in by["termo_sinal"]["options"])
    # modelo 3D
    assert by["modelo_termo"]["prompt_media"]["type"] == "modelo" and by["modelo_termo"]["prompt_media"]["url"].endswith("/modelo")
    assert all(o["media"]["type"] == "video" and o["media"]["url"].endswith("/midia") for o in by["modelo_sinal"]["options"])
    for x in q["questions"]:
        urls = [o["media"]["url"] for o in x["options"] if o["media"]] + ([x["prompt_media"]["url"]] if x["prompt_media"] else [])
        assert not any(w in u for u in urls for w in ("cranio", "femur", "aorta", "umero"))
        if x["media_mode"] != "termo_sinal":
            assert "correct" not in str(x)
    for x in (by["sinal_imagem"], by["imagem_sinal"], by["termo_sinal"], by["modelo_sinal"]):
        assert all(o["text"].startswith("Opção ") for o in x["options"])


def test_avatar_questions_correlate_the_generic_animation_with_the_3d_models(app):
    c = anonimo(app)
    q = c.get("/api/quizzes/sinais-termos-esqueleto").json["questions"]
    by = {x["media_mode"]: x for x in q}
    # avatar -> termo: o enunciado é a animação do avatar; alternativas em texto
    a = by["avatar_termo"]
    assert a["prompt_media"]["type"] == "avatar" and a["prompt_media"]["url"].endswith("/avatar") and all(o["media"] is None for o in a["options"])
    r = c.get("/" + a["prompt_media"]["url"])
    anim = r.json
    assert r.headers["Cache-Control"] == "no-store" and anim["nao_e_sinal"] is True and "NÃO é um sinal em LIBRAS" in anim["aviso"]
    assert len(anim["quadros"]) >= 5 and set(anim["canais"]) <= set(anim["quadros"][1])
    assert "Crânio" not in r.get_data(as_text=True)
    # avatar -> modelo 3D: cada alternativa é um modelo 3D com outra estrutura destacada
    m = by["avatar_modelo"]
    assert all(o["media"]["type"] == "modelo" and o["media"]["url"].endswith("/modelo") for o in m["options"])
    targets = {c.get("/" + o["media"]["url"]).json["target"] for o in m["options"]}
    assert len(targets) == 4   # cada opção destaca uma estrutura diferente
    # modelo 3D -> avatar: cada alternativa é uma animação diferente
    v = by["modelo_avatar"]
    assert all(o["media"]["type"] == "avatar" for o in v["options"])
    anims = {str(c.get("/" + o["media"]["url"]).json["quadros"][2]) for o in v["options"]}
    assert len(anims) >= 3   # termos diferentes levam a poses diferentes
    # a pose depende do termo: cabeça e coxa não são iguais
    with dbm.connect(app.config["DB_PATH"]) as conn:
        ids = {r["slug"]: r["id"] for r in conn.execute("SELECT id, slug FROM terms")}
        assert aulas._avatar_anim(conn, ids["cranio"])["quadros"][2] != aulas._avatar_anim(conn, ids["femur"])["quadros"][2]
    assert c.get("/" + a["prompt_media"]["url"].replace("/avatar", "/modelo")).status_code == 404   # só o tipo certo da pergunta


def test_3d_model_endpoint_is_anonymous_and_highlights_a_structure(app):
    c = anonimo(app)
    q = c.get("/api/quizzes/sinais-termos-esqueleto").json["questions"]
    m = next(x for x in q if x["media_mode"] == "modelo_termo")
    r = c.get("/" + m["prompt_media"]["url"])
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    data = r.json
    assert data["target"] in {s["slug"] for s in data["structures"]} and len(data["structures"]) > 5
    assert all(s["name"] == "Estrutura" and s["slug"].startswith("e") and s["geometry"] for s in data["structures"])
    assert "Crânio" not in r.get_data(as_text=True) and "femur" not in r.get_data(as_text=True)
    sinal = next(x for x in q if x["media_mode"] == "sinal_termo")
    assert c.get("/" + sinal["prompt_media"]["url"].replace("/midia", "/modelo")).status_code == 404   # só perguntas com modelo
    assert c.get("/api/quizzes/sinais-termos-esqueleto/perguntas/999999/modelo").status_code == 404


def test_professor_creates_sign_term_and_3d_questions(app):
    p = professor(app)
    slug = p.post("/api/conteudo/quizzes", json=QUIZ, headers=H).json["slug"]
    base = {"tipo": "unica", "enunciado": "Pergunta de teste sobre o termo.", "explicacao": "Veja o termo no glossário.", "termo": "femur", "distratores": ["umero", "tibia"]}
    for mode in ("sinal_termo", "termo_sinal", "modelo_termo", "modelo_sinal"):
        r = p.post(f"/api/conteudo/quizzes/{slug}/perguntas", json={**base, "midia": mode}, headers=H)
        assert r.status_code == 201, (mode, r.json)
        assert r.json["questions"][-1]["media_mode"] == mode
    with dbm.connect(app.config["DB_PATH"]) as conn:   # termo sem estrutura no atlas não serve para pergunta em 3D
        conn.execute("UPDATE structures SET term_id = NULL WHERE term_id = (SELECT id FROM terms WHERE slug = 'tibia')")
        conn.commit()
    assert p.post(f"/api/conteudo/quizzes/{slug}/perguntas", json={**base, "midia": "sinal_termo", "distratores": ["umero", "tibia"]}, headers=H).status_code == 201  # termos em texto não exigem 3D
    assert p.post(f"/api/conteudo/quizzes/{slug}/perguntas", json={**base, "midia": "modelo_termo", "termo": "tibia", "distratores": ["umero"]}, headers=H).status_code == 422


def test_association_media_routes_serve_files_and_hide_nothing_else(app):
    c = anonimo(app)
    q = c.get("/api/quizzes/sinais-termos-esqueleto").json["questions"]
    sinal = next(x for x in q if x["media_mode"] == "sinal_imagem")
    imagem = next(x for x in q if x["media_mode"] == "imagem_sinal")
    r = c.get("/" + sinal["prompt_media"]["url"])
    assert r.status_code == 200 and r.mimetype == "video/mp4" and r.headers["Cache-Control"] == "no-store"
    assert c.get("/" + sinal["options"][0]["media"]["url"]).mimetype in ("image/jpeg", "image/png")
    assert c.get("/" + imagem["prompt_media"]["url"]).mimetype in ("image/jpeg", "image/png")
    assert c.get("/" + imagem["options"][0]["media"]["url"]).mimetype == "video/mp4"
    assert c.get("/api/quizzes/sinais-termos-esqueleto/perguntas/999999/midia").status_code == 404
    assert c.get(f"/api/quizzes/sinais-termos-esqueleto/perguntas/{sinal['id']}/opcoes/999999/midia").status_code == 404
    other = q[0]["id"] if q[0]["media_mode"] else None
    assert other


def test_association_grading_and_correction_names_the_term(app):
    e = estudante(app)
    q = e.get("/api/quizzes/sinais-termos-esqueleto").json
    right = {str(x["id"]): correct_for(app, x["id"]) for x in q["questions"]}
    r = e.post("/api/quizzes/sinais-termos-esqueleto/responder", json={"respostas": right}, headers=H).json
    assert r["summary"]["percent"] == 100
    d = r["questions"][0]
    assert d["sign"]["status"] == "demonstracao" and d["image"]["alt"] and d["option_names"]
    wrong = {str(x["id"]): [o["id"] for o in x["options"] if o["id"] not in correct_for(app, x["id"])][:1] for x in q["questions"]}
    r = e.post("/api/quizzes/sinais-termos-esqueleto/responder", json={"respostas": wrong}, headers=H).json
    assert r["summary"]["score"] == 0
    positions = set()
    for x in q["questions"]:
        positions.add([o["id"] for o in x["options"]].index(correct_for(app, x["id"])[0]))
    assert len(positions) > 1   # a posição da resposta certa varia


def correct_for(app, qid):
    with dbm.connect(app.config["DB_PATH"]) as conn:
        return [o["id"] for o in conn.execute("SELECT id FROM options WHERE question_id = ? AND is_correct = 1", (qid,))]


def test_professor_creates_association_question_and_validation_rules(app):
    p = professor(app)
    slug = p.post("/api/conteudo/quizzes", json=QUIZ, headers=H).json["slug"]
    add = lambda **kw: p.post(f"/api/conteudo/quizzes/{slug}/perguntas", headers=H, json={  # noqa: E731
        "midia": "sinal_imagem", "tipo": "unica", "enunciado": "Qual imagem combina com o sinal?", "explicacao": "Veja o termo no glossário.",
        "termo": "femur", "distratores": ["umero", "tibia"], **kw})
    r = add()
    assert r.status_code == 201
    qq = r.json["questions"][0]
    assert qq["media_mode"] == "sinal_imagem" and len(qq["options"]) == 3 and sorted(qq["option_names"].values()) == ["Fêmur", "Tíbia", "Úmero"]
    assert add(distratores=["femur"]).status_code == 422          # o certo não pode ser distrator
    assert add(distratores=[]).status_code == 422
    assert add(distratores=["umero", "umero"]).status_code == 422
    assert add(distratores=["nao-existe"]).status_code == 422
    assert add(termo=None).status_code == 422
    assert add(midia="outro").status_code == 422
    assert p.put(f"/api/conteudo/quizzes/{slug}/perguntas/{qq['id']}", headers=H, json={
        "midia": "imagem_sinal", "tipo": "unica", "enunciado": "Qual sinal combina com a imagem?", "explicacao": "Veja o termo no glossário.",
        "termo": "femur", "distratores": ["umero"]}).json["questions"][0]["media_mode"] == "imagem_sinal"
    with dbm.connect(app.config["DB_PATH"]) as conn:   # termo sem imagem não entra
        conn.execute("UPDATE terms SET image_url = NULL, image_alt = NULL WHERE slug = 'tibia'")
        conn.commit()
    assert add().status_code == 422
