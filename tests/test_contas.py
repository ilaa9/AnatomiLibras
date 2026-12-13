"""Sprint 5: contas, perfis, permissões, painéis, gestão institucional e feedback."""
import pytest

from backend import contas, db as dbm, demo
from backend.app import create_app

H = {"X-Requested-With": "anatomilibras"}
PW = "senha-forte-123"


@pytest.fixture
def app(tmp_path):
    contas.reset_limits()
    path = str(tmp_path / "t.db")
    app = create_app(path)
    app.config["TESTING"] = True
    with dbm.connect(path) as conn:
        app.ids = demo.build_demo(conn)
    return app


def client(app, email=None, senha=demo.DEMO_PASSWORD):
    c = app.test_client()
    if email:
        r = c.post("/api/conta/entrar", json={"email": email, "senha": senha}, headers=H)
        assert r.status_code == 200, r.json
    return c


def estudante(app):
    return client(app, "estudante@demo.invalid")


def professor(app):
    return client(app, "professor@demo.invalid")


def admin(app):
    return client(app, "admin@demo.invalid")


# ------------------------------------------------------------------ senhas e sessão
def test_password_hash_is_salted_and_verified():
    a, b = contas.hash_password(PW), contas.hash_password(PW)
    assert a != b and PW not in a and a.startswith("scrypt$")
    assert contas.check_password(PW, a) and not contas.check_password("outra-senha", a)
    assert not contas.check_password(PW, "lixo")


def test_me_without_login_is_not_an_error(app):
    r = app.test_client().get("/api/conta/eu")
    assert r.status_code == 200 and r.json == {"autenticado": False}


def test_login_logout_and_me(app):
    c = estudante(app)
    me = c.get("/api/conta/eu").json
    assert me["autenticado"] and me["perfil"] == "estudante" and "senha" not in me and "password_hash" not in me
    assert c.post("/api/conta/sair", headers=H).status_code == 200
    assert c.get("/api/conta/eu").json == {"autenticado": False}


def test_wrong_password_and_unknown_user_look_the_same(app):
    c = app.test_client()
    a = c.post("/api/conta/entrar", json={"email": "estudante@demo.invalid", "senha": "errada-errada"}, headers=H)
    b = c.post("/api/conta/entrar", json={"email": "ninguem@demo.invalid", "senha": "errada-errada"}, headers=H)
    assert a.status_code == b.status_code == 401 and a.json == b.json


def test_login_is_rate_limited(app):
    c = app.test_client()
    for _ in range(5):
        assert c.post("/api/conta/entrar", json={"email": "estudante@demo.invalid", "senha": "x" * 9}, headers=H).status_code == 401
    r = c.post("/api/conta/entrar", json={"email": "estudante@demo.invalid", "senha": demo.DEMO_PASSWORD}, headers=H)
    assert r.status_code == 429


def test_state_changing_requests_need_security_header(app):
    c = app.test_client()
    assert c.post("/api/conta/entrar", json={"email": "a@b.co", "senha": "x"}).status_code == 403
    assert c.post("/api/feedback", json={"tipo": "duvida", "mensagem": "olá, teste"}).status_code == 403
    r = c.post("/api/conta/entrar", json={"email": "a@b.co", "senha": "x"}, headers={**H, "Origin": "http://evil.example"})
    assert r.status_code == 403


def test_session_cookie_flags(app):
    c = app.test_client()
    r = c.post("/api/conta/entrar", json={"email": "estudante@demo.invalid", "senha": demo.DEMO_PASSWORD}, headers=H)
    cookie = r.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
    assert r.headers["Cache-Control"] == "no-store"


# ---------------------------------------------------------------------- cadastro
def test_register_with_class_code_joins_class_and_institution(app):
    c = app.test_client()
    r = c.post("/api/conta/cadastro", json={"nome": "Nova Pessoa", "email": "Nova@Teste.br", "senha": PW, "codigo": "turma-demo22", "aceite": True}, headers=H)
    assert r.status_code == 201 and r.json["perfil"] == "estudante" and "Turma A" in r.json["turma"]
    assert c.get("/api/conta/eu").json["email"] == "nova@teste.br"  # entra direto, e-mail normalizado


def test_register_with_institution_code_has_no_class(app):
    r = app.test_client().post("/api/conta/cadastro", json={"nome": "Sem Turma", "email": "s@teste.br", "senha": PW, "codigo": "INST-DEMO22", "aceite": True}, headers=H)
    assert r.status_code == 201 and r.json["turma"] is None


@pytest.mark.parametrize("patch,status", [
    ({"aceite": False}, 400), ({"senha": "curta"}, 400), ({"email": "invalido"}, 400),
    ({"codigo": "NAO-EXISTE"}, 404), ({"email": "estudante@demo.invalid"}, 409), ({"nome": "x"}, 400),
])
def test_register_validations(app, patch, status):
    body = {"nome": "Pessoa Teste", "email": "p@teste.br", "senha": PW, "codigo": "TURMA-DEMO22", "aceite": True, **patch}
    assert app.test_client().post("/api/conta/cadastro", json=body, headers=H).status_code == status


def test_register_cannot_choose_role(app):
    body = {"nome": "Esperta Pessoa", "email": "e@teste.br", "senha": PW, "codigo": "TURMA-DEMO22", "aceite": True, "perfil": "administrador"}
    r = app.test_client().post("/api/conta/cadastro", json=body, headers=H)
    assert r.status_code == 201 and r.json["perfil"] == "estudante"


def test_inactive_user_cannot_login(app):
    a = admin(app)
    uid = [u for u in a.get("/api/gestao/usuarios").json if u["email"] == "estudante2@demo.invalid"][0]["id"]
    assert a.put(f"/api/gestao/usuarios/{uid}", json={"ativo": False}, headers=H).status_code == 200
    r = app.test_client().post("/api/conta/entrar", json={"email": "estudante2@demo.invalid", "senha": demo.DEMO_PASSWORD}, headers=H)
    assert r.status_code == 401


# ------------------------------------------------------------- permissões por perfil
def test_panels_require_login(app):
    c = app.test_client()
    for url in ("/api/painel/estudante", "/api/painel/professor", "/api/painel/administrador", "/api/gestao/usuarios", "/api/gestao/feedback"):
        assert c.get(url).status_code == 401, url


def test_permission_matrix(app):
    e, p, a = estudante(app), professor(app), admin(app)
    assert e.get("/api/painel/estudante").status_code == 200
    assert e.get("/api/painel/professor").status_code == 403
    assert e.get("/api/painel/administrador").status_code == 403
    assert e.get("/api/gestao/usuarios").status_code == 403
    assert p.get("/api/painel/professor").status_code == 200
    assert p.get("/api/painel/estudante").status_code == 403
    assert p.get("/api/painel/administrador").status_code == 403
    assert p.post("/api/gestao/usuarios", json={}, headers=H).status_code == 403
    assert a.get("/api/painel/administrador").status_code == 200
    assert a.get("/api/painel/estudante").status_code == 403


def test_teacher_sees_only_own_classes_and_students(app):
    a = admin(app)
    other = a.post("/api/gestao/turmas", json={"nome": "Turma sem professor"}, headers=H).json
    p = professor(app)
    panel = p.get("/api/painel/professor").json
    assert [t["nome"] for t in panel["turmas"]] == ["Anatomia I — Turma A (demonstração)"]
    assert len(panel["estudantes"]) == 12 and panel["resumo"]["estudantes"] == 12
    assert p.get(f"/api/painel/professor?turma={other['id']}").status_code == 404


def test_teacher_panel_flags_theme_needing_reinforcement(app):
    r = professor(app).get("/api/painel/professor").json["reforco"]
    assert r[0]["slug"] == "cardiovascular" and r[0]["precisa_reforco"] is True  # a menor média vem primeiro
    assert r[0]["media"] < 60 <= r[-1]["media"] and r[-1]["precisa_reforco"] is False


def test_admin_is_scoped_to_own_institution(app):
    path = app.config["DB_PATH"]
    with dbm.connect(path) as conn:
        conn.execute("INSERT INTO institutions (name, code, created_at) VALUES ('Outra instituição', 'INST-OUTRA2', '2026-01-01T00:00:00Z')")
        iid = conn.execute("SELECT id FROM institutions WHERE code='INST-OUTRA2'").fetchone()[0]
        conn.execute("INSERT INTO users (name,email,password_hash,role,institution_id,created_at) VALUES ('Fora','fora@x.br',?,'estudante',?,'2026-01-01T00:00:00Z')", (contas.hash_password(PW), iid))
        conn.commit()
        fora = conn.execute("SELECT id FROM users WHERE email='fora@x.br'").fetchone()[0]
    a = admin(app)
    assert "fora@x.br" not in str(a.get("/api/gestao/usuarios").json)
    assert a.put(f"/api/gestao/usuarios/{fora}", json={"ativo": False}, headers=H).status_code == 404
    assert a.post(f"/api/gestao/usuarios/{fora}/senha-temporaria", json={}, headers=H).status_code == 404


# ---------------------------------------------------------------- acessos e resultados
def test_events_are_recorded_validated_and_deduplicated(app):
    c = app.test_client()
    assert c.post("/api/eventos", json={"tipo": "termo", "ref": "femur"}, headers=H).status_code == 401
    r = c.post("/api/conta/cadastro", json={"nome": "Nova Pessoa", "email": "n@teste.br", "senha": PW, "codigo": "TURMA-DEMO22", "aceite": True}, headers=H)
    assert r.status_code == 201
    assert c.post("/api/eventos", json={"tipo": "termo", "ref": "femur"}, headers=H).status_code == 201
    assert c.post("/api/eventos", json={"tipo": "termo", "ref": "femur"}, headers=H).status_code == 201  # repetido em 30 s: ignorado
    assert c.post("/api/eventos", json={"tipo": "estrutura", "ref": "femur-direito"}, headers=H).status_code == 201
    assert c.post("/api/eventos", json={"tipo": "termo", "ref": "nao-existe"}, headers=H).status_code == 404
    assert c.post("/api/eventos", json={"tipo": "video", "ref": "femur"}, headers=H).status_code == 400
    s = c.get("/api/painel/estudante").json
    assert s["resumo"]["acessos"] == 2 and s["resumo"]["termos"] == 1 and s["resumo"]["estruturas"] == 1
    assert [x["nome"] for x in s["recentes"]] == ["Fêmur direito", "Fêmur"]
    assert s["recentes"][1]["link"] == "glossario.html#/termo/femur"
    assert s["resumo"]["media"] is None and s["evolucao"] == []  # sem resultados: vazio, não zero


@pytest.mark.parametrize("body", [
    {"atividade": "Quiz", "tema": "esqueletico", "pontos": 11, "maximo": 10},
    {"atividade": "Quiz", "tema": "esqueletico", "pontos": -1, "maximo": 10},
    {"atividade": "Quiz", "tema": "esqueletico", "pontos": 1, "maximo": 0},
    {"atividade": "Quiz", "tema": "inexistente", "pontos": 1, "maximo": 10},
    {"atividade": "Quiz", "tema": "esqueletico", "pontos": "7", "maximo": 10},
    {"atividade": "Quiz", "tema": "esqueletico", "pontos": True, "maximo": 10},
])
def test_result_validation(app, body):
    assert estudante(app).post("/api/resultados", json=body, headers=H).status_code == 400


def test_result_updates_student_average(app):
    c = estudante(app)
    before = c.get("/api/painel/estudante").json["resumo"]["atividades"]
    assert c.post("/api/resultados", json={"atividade": "Quiz de teste", "tema": "muscular", "pontos": 7, "maximo": 10}, headers=H).status_code == 201
    s = c.get("/api/painel/estudante").json
    assert s["resumo"]["atividades"] == before + 1 and s["atividades"][0]["percentual"] == 70 and s["evolucao"][-1] == 70
    assert professor(app).post("/api/resultados", json={"atividade": "Quiz", "tema": "muscular", "pontos": 1, "maximo": 2}, headers=H).status_code == 403


# ------------------------------------------------------------------- gestão
def test_admin_creates_user_with_temporary_password_that_must_change(app):
    a = admin(app)
    r = a.post("/api/gestao/usuarios", json={"nome": "Nova Professora", "email": "prof2@teste.br", "perfil": "professor"}, headers=H)
    assert r.status_code == 201 and len(r.json["senha_temporaria"]) == 12
    c = app.test_client()
    assert c.post("/api/conta/entrar", json={"email": "prof2@teste.br", "senha": r.json["senha_temporaria"]}, headers=H).status_code == 200
    assert c.get("/api/conta/eu").json["trocar_senha"] is True
    assert c.get("/api/painel/professor").status_code == 403  # bloqueado até trocar a senha
    assert c.post("/api/conta/senha", json={"atual": r.json["senha_temporaria"], "nova": "curta"}, headers=H).status_code == 400
    assert c.post("/api/conta/senha", json={"atual": r.json["senha_temporaria"], "nova": PW}, headers=H).status_code == 200
    assert c.get("/api/painel/professor").status_code == 200


def test_admin_user_validation_and_duplicates(app):
    a = admin(app)
    base = {"nome": "Fulana de Tal", "email": "f@teste.br", "perfil": "estudante"}
    assert a.post("/api/gestao/usuarios", json={**base, "perfil": "dono"}, headers=H).status_code == 400
    assert a.post("/api/gestao/usuarios", json={**base, "turma_id": 9999}, headers=H).status_code == 404
    assert a.post("/api/gestao/usuarios", json={**base, "email": "admin@demo.invalid"}, headers=H).status_code == 409
    assert a.post("/api/gestao/usuarios", json={**base, "perfil": "professor", "turma_id": app.ids["turma"]}, headers=H).status_code == 400


def test_admin_cannot_lock_self_out(app):
    a = admin(app)
    me = a.get("/api/conta/eu").json["id"]
    assert a.put(f"/api/gestao/usuarios/{me}", json={"ativo": False}, headers=H).status_code == 409
    assert a.put(f"/api/gestao/usuarios/{me}", json={"perfil": "estudante"}, headers=H).status_code == 409


def test_admin_changes_student_class_and_teacher(app):
    a = admin(app)
    nova = a.post("/api/gestao/turmas", json={"nome": "Turma C", "professor_id": app.ids["professor"]}, headers=H).json
    assert nova["codigo"].startswith("TURMA-") and a.post("/api/gestao/turmas", json={"nome": "Turma D", "professor_id": 99999}, headers=H).status_code == 404
    est = [u for u in a.get("/api/gestao/usuarios?perfil=estudante").json if u["email"] == "estudante3@demo.invalid"][0]
    r = a.put(f"/api/gestao/usuarios/{est['id']}", json={"turma_id": nova["id"]}, headers=H)
    assert r.status_code == 200 and r.json["turma"] == "Turma C"
    assert len(professor(app).get(f"/api/painel/professor?turma={nova['id']}").json["estudantes"]) == 1
    assert a.put(f"/api/gestao/turmas/{nova['id']}", json={"ativa": False}, headers=H).json["ativa"] is False


def test_user_search_and_role_filter(app):
    a = admin(app)
    assert len(a.get("/api/gestao/usuarios?perfil=professor").json) == 1
    assert [u["nome"] for u in a.get("/api/gestao/usuarios?q=bruno").json] == ["Bruno Demo"]


def test_admin_dashboard_indicators(app):
    d = admin(app).get("/api/painel/administrador").json
    assert d["usuarios"]["estudantes"] == 12 and d["usuarios"]["professores"] == 1 and d["usuarios"]["administradores"] == 1
    assert len(d["acessos_por_dia"]) == 14 and d["total_acessos"] == sum(x["acessos"] for x in d["acessos_por_dia"]) > 0
    assert d["mais_acessados"][0]["acessos"] >= d["mais_acessados"][-1]["acessos"]
    assert d["conteudo"]["termos"] == 28 and d["conteudo"]["com_sinal_validado"] == 0  # nada validado é mostrado como validado
    assert d["instituicao"]["codigo"] == "INST-DEMO22" and d["feedback_pendente"] == 1


# ----------------------------------------------------------------- feedback
def test_feedback_anonymous_and_answer_flow(app):
    c = app.test_client()
    assert c.post("/api/feedback", json={"tipo": "comunidade_surda", "mensagem": "O sinal de fêmur varia na minha região.", "contato": "pessoa@exemplo.br"}, headers=H).status_code == 201
    assert c.post("/api/feedback", json={"tipo": "xis", "mensagem": "mensagem válida"}, headers=H).status_code == 400
    assert c.post("/api/feedback", json={"tipo": "duvida", "mensagem": "oi"}, headers=H).status_code == 400
    a = admin(app)
    msgs = a.get("/api/gestao/feedback").json
    nova = [m for m in msgs if m["tipo"] == "comunidade_surda"][0]
    assert nova["autor"] is None and nova["status"] == "aberto"
    r = a.put(f"/api/gestao/feedback/{nova['id']}", json={"status": "respondido", "resposta": "Obrigado! Vamos incluir a variação."}, headers=H)
    assert r.status_code == 200 and r.json["status"] == "respondido" and r.json["resposta"].startswith("Obrigado")
    assert a.put(f"/api/gestao/feedback/{nova['id']}", json={"status": "feito"}, headers=H).status_code == 400
    assert estudante(app).get("/api/gestao/feedback").status_code == 403


def test_feedback_from_logged_user_records_author(app):
    estudante(app).post("/api/feedback", json={"tipo": "problema", "mensagem": "O botão de girar não responde."}, headers=H)
    assert any(m["autor"] == "Ana Demo" for m in admin(app).get("/api/gestao/feedback").json)


def test_feedback_is_rate_limited(app):
    c = app.test_client()
    for _ in range(5):
        assert c.post("/api/feedback", json={"tipo": "duvida", "mensagem": "mensagem de teste"}, headers=H).status_code == 201
    assert c.post("/api/feedback", json={"tipo": "duvida", "mensagem": "mensagem de teste"}, headers=H).status_code == 429


# ------------------------------------------------------------ LGPD: exclusão
def test_account_deletion_removes_history(app):
    c = estudante(app)
    uid = c.get("/api/conta/eu").json["id"]
    assert c.delete("/api/conta", json={"senha": "errada-errada"}, headers=H).status_code == 403
    assert c.delete("/api/conta", json={"senha": demo.DEMO_PASSWORD}, headers=H).status_code == 200
    assert c.get("/api/conta/eu").json == {"autenticado": False}
    with dbm.connect(app.config["DB_PATH"]) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events WHERE user_id = ?", (uid,)).fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM results WHERE user_id = ?", (uid,)).fetchone()[0] == 0


def test_last_admin_cannot_delete_account(app):
    assert admin(app).delete("/api/conta", json={"senha": demo.DEMO_PASSWORD}, headers=H).status_code == 409


def test_change_password_requires_current(app):
    c = estudante(app)
    assert c.post("/api/conta/senha", json={"atual": "errada-errada", "nova": PW}, headers=H).status_code == 403
    assert c.post("/api/conta/senha", json={"atual": demo.DEMO_PASSWORD, "nova": PW}, headers=H).status_code == 200
    assert app.test_client().post("/api/conta/entrar", json={"email": "estudante@demo.invalid", "senha": PW}, headers=H).status_code == 200


def test_manage_cli_creates_institution_and_admin(tmp_path, monkeypatch, capsys):
    from backend import manage
    monkeypatch.setenv("ANATOMILIBRAS_DB", str(tmp_path / "m.db"))
    manage.main(["instituicao", "Universidade de Teste"])
    assert "INST-" in capsys.readouterr().out
    monkeypatch.setenv("ANATOMILIBRAS_NOVA_SENHA", PW)
    manage.main(["admin", "--instituicao", "1", "--nome", "Admin Teste", "--email", "ADM@teste.br"])
    c = create_app(str(tmp_path / "m.db")).test_client()
    assert c.post("/api/conta/entrar", json={"email": "adm@teste.br", "senha": PW}, headers=H).status_code == 200


# ------------------------------------------- Sprint 1: perfil, dados, recuperação
def token_from(caminho):
    return caminho.split("/redefinir/")[1]


def test_update_profile_name(app):
    c = estudante(app)
    assert c.put("/api/conta", json={"nome": "Ana Renomeada"}, headers=H).json["nome"] == "Ana Renomeada"
    assert c.put("/api/conta", json={"nome": "x"}, headers=H).status_code == 400
    assert app.test_client().put("/api/conta", json={"nome": "Alguém"}, headers=H).status_code == 401


def test_export_my_data_has_only_own_records(app):
    c = estudante(app)
    r = c.get("/api/conta/meus-dados")
    assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"]
    d = r.json
    assert d["conta"]["email"] == "estudante@demo.invalid" and len(d["acessos"]) > 0 and len(d["resultados"]) > 0
    assert "password" not in str(d).lower() and "hash" not in str(d).lower()
    assert app.test_client().get("/api/conta/meus-dados").status_code == 401


def test_recovery_response_is_identical_for_unknown_email(app):
    c = app.test_client()
    a = c.post("/api/conta/recuperar", json={"email": "estudante@demo.invalid"}, headers=H)
    b = c.post("/api/conta/recuperar", json={"email": "ninguem@demo.invalid"}, headers=H)
    assert a.status_code == b.status_code == 200 and a.json == b.json


def test_recovery_flow_through_institution_admin(app):
    c = app.test_client()
    c.post("/api/conta/recuperar", json={"email": "Estudante4@demo.invalid"}, headers=H)
    c.post("/api/conta/recuperar", json={"email": "estudante4@demo.invalid"}, headers=H)  # repetido: um pedido só
    a = admin(app)
    pend = a.get("/api/gestao/recuperacoes").json
    assert [p["email"] for p in pend] == ["estudante4@demo.invalid"]
    link = a.post(f"/api/gestao/recuperacoes/{pend[0]['id']}/link", json={}, headers=H).json
    token = token_from(link["caminho"])
    assert a.get("/api/gestao/recuperacoes").json == []
    assert c.post("/api/conta/redefinir", json={"token": token, "nova": "curta"}, headers=H).status_code == 400
    assert c.post("/api/conta/redefinir", json={"token": token, "nova": PW}, headers=H).status_code == 200
    assert c.post("/api/conta/entrar", json={"email": "estudante4@demo.invalid", "senha": PW}, headers=H).status_code == 200
    # uso único
    assert c.post("/api/conta/redefinir", json={"token": token, "nova": PW + "x"}, headers=H).status_code == 400
    # o token nunca fica guardado em claro
    import sqlite3
    with sqlite3.connect(app.config["DB_PATH"]) as conn:
        assert token not in str(conn.execute("SELECT * FROM password_resets").fetchall())


def test_recovery_token_expires_and_garbage_is_rejected(app):
    with dbm.connect(app.config["DB_PATH"]) as conn:
        uid = conn.execute("SELECT id FROM users WHERE email='estudante5@demo.invalid'").fetchone()[0]
        token = contas.issue_reset_token(conn, uid)
        conn.execute("UPDATE password_resets SET expires_at = '2020-01-01T00:00:00Z'")
        conn.commit()
    c = app.test_client()
    assert c.post("/api/conta/redefinir", json={"token": token, "nova": PW}, headers=H).status_code == 400
    assert c.post("/api/conta/redefinir", json={"token": "lixo", "nova": PW}, headers=H).status_code == 400
    assert c.post("/api/conta/redefinir", json={"nova": PW}, headers=H).status_code == 400


def test_new_recovery_link_invalidates_previous_one(app):
    with dbm.connect(app.config["DB_PATH"]) as conn:
        uid = conn.execute("SELECT id FROM users WHERE email='estudante6@demo.invalid'").fetchone()[0]
        t1 = contas.issue_reset_token(conn, uid)
        t2 = contas.issue_reset_token(conn, uid)
    c = app.test_client()
    assert c.post("/api/conta/redefinir", json={"token": t1, "nova": PW}, headers=H).status_code == 400
    assert c.post("/api/conta/redefinir", json={"token": t2, "nova": PW}, headers=H).status_code == 200


def test_recovery_requests_are_scoped_to_institution(app):
    with dbm.connect(app.config["DB_PATH"]) as conn:
        conn.execute("INSERT INTO institutions (name, code, created_at) VALUES ('Outra', 'INST-OUTRA3', '2026-01-01T00:00:00Z')")
        iid = conn.execute("SELECT id FROM institutions WHERE code='INST-OUTRA3'").fetchone()[0]
        conn.execute("INSERT INTO users (name,email,password_hash,role,institution_id,created_at) VALUES ('Fora','fora2@x.br',?,'estudante',?,'2026-01-01T00:00:00Z')", (contas.hash_password(PW), iid))
        conn.commit()
    c = app.test_client()
    c.post("/api/conta/recuperar", json={"email": "fora2@x.br"}, headers=H)
    a = admin(app)
    assert a.get("/api/gestao/recuperacoes").json == []
    with dbm.connect(app.config["DB_PATH"]) as conn:
        rid = conn.execute("SELECT id FROM password_resets").fetchone()[0]
    assert a.post(f"/api/gestao/recuperacoes/{rid}/link", json={}, headers=H).status_code == 404
    assert estudante(app).get("/api/gestao/recuperacoes").status_code == 403


def test_recovery_by_email_when_smtp_configured(app, monkeypatch):
    sent = []
    monkeypatch.setenv("ANATOMILIBRAS_SMTP_HOST", "smtp.exemplo.br")
    monkeypatch.setenv("ANATOMILIBRAS_SMTP_FROM", "nao-responda@exemplo.br")
    monkeypatch.setenv("ANATOMILIBRAS_PUBLIC_URL", "https://anatomilibras.exemplo.br/")
    monkeypatch.setattr(contas, "send_mail", lambda to, subject, body: sent.append((to, body)))
    c = app.test_client()
    r = c.post("/api/conta/recuperar", json={"email": "estudante7@demo.invalid"}, headers=H)
    assert "enviamos" in r.json["mensagem"] and len(sent) == 1
    to, body_ = sent[0]
    assert to == "estudante7@demo.invalid" and "https://anatomilibras.exemplo.br/entrar.html#/redefinir/" in body_
    token = body_.split("/redefinir/")[1].split()[0]
    assert c.post("/api/conta/redefinir", json={"token": token, "nova": PW}, headers=H).status_code == 200
    assert admin(app).get("/api/gestao/recuperacoes").json == []  # não vira pedido para o administrador


def test_recovery_falls_back_to_admin_when_smtp_fails(app, monkeypatch):
    monkeypatch.setenv("ANATOMILIBRAS_SMTP_HOST", "smtp.exemplo.br")
    monkeypatch.setenv("ANATOMILIBRAS_SMTP_FROM", "nao-responda@exemplo.br")
    monkeypatch.setenv("ANATOMILIBRAS_PUBLIC_URL", "https://anatomilibras.exemplo.br")

    def boom(*a):
        raise OSError("sem rede")
    monkeypatch.setattr(contas, "send_mail", boom)
    app.test_client().post("/api/conta/recuperar", json={"email": "estudante8@demo.invalid"}, headers=H)
    assert [p["email"] for p in admin(app).get("/api/gestao/recuperacoes").json] == ["estudante8@demo.invalid"]


def test_recovery_is_rate_limited(app):
    c = app.test_client()
    for _ in range(5):
        assert c.post("/api/conta/recuperar", json={"email": "a@b.co"}, headers=H).status_code == 200
    assert c.post("/api/conta/recuperar", json={"email": "a@b.co"}, headers=H).status_code == 429


def test_manage_senha_command_issues_link(tmp_path, monkeypatch, capsys):
    from backend import manage
    monkeypatch.setenv("ANATOMILIBRAS_DB", str(tmp_path / "m.db"))
    manage.main(["instituicao", "Universidade de Teste"])
    monkeypatch.setenv("ANATOMILIBRAS_NOVA_SENHA", PW)
    manage.main(["admin", "--instituicao", "1", "--nome", "Admin Teste", "--email", "adm@teste.br"])
    capsys.readouterr()
    manage.main(["senha", "--email", "adm@teste.br"])
    token = token_from(capsys.readouterr().out.splitlines()[0])
    c = create_app(str(tmp_path / "m.db")).test_client()
    assert c.post("/api/conta/redefinir", json={"token": token, "nova": "outra-senha-forte"}, headers=H).status_code == 200
    assert c.post("/api/conta/entrar", json={"email": "adm@teste.br", "senha": "outra-senha-forte"}, headers=H).status_code == 200
