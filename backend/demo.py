"""Dados FICTÍCIOS de demonstração para os painéis (Sprint 5).

Nunca são criados automaticamente. Servem para (1) testes, (2) a versão estática publicada no GitHub Pages
e (3) uso local: python -m backend.manage demo. Nomes, e-mails e resultados são inventados.
"""
import random
from datetime import datetime, timedelta, timezone

from . import contas

DEMO_PASSWORD = "demonstracao-123"
INSTITUTION = "Instituição de demonstração (dados fictícios)"
NAMES = ["Ana Demo", "Bruno Demo", "Carla Demo", "Davi Demo", "Elisa Demo", "Fábio Demo", "Gisele Demo",
         "Hugo Demo", "Iara Demo", "João Demo", "Karen Demo", "Lucas Demo"]


def build_demo(conn, now=None, seed=42):
    """Cria instituição, turmas, professor, administrador, 12 estudantes, acessos e resultados fictícios."""
    now = now or datetime.now(timezone.utc)
    rng = random.Random(seed)
    stamp = contas.iso(now)
    pw = contas.hash_password(DEMO_PASSWORD)
    inst = conn.execute("INSERT INTO institutions (name, code, created_at) VALUES (?,?,?)", (INSTITUTION, "INST-DEMO22", stamp)).lastrowid

    def user(name, email, role, class_id=None):
        return conn.execute(
            "INSERT INTO users (name, email, password_hash, role, institution_id, class_id, consent_at, created_at, last_login) VALUES (?,?,?,?,?,?,?,?,?)",
            (name, email, pw, role, inst, class_id, stamp, stamp, stamp)).lastrowid

    admin = user("Administradora Demo", "admin@demo.invalid", "administrador")
    teacher = user("Professor Demo", "professor@demo.invalid", "professor")
    turma_a = conn.execute("INSERT INTO classes (institution_id, name, code, teacher_id, created_at) VALUES (?,?,?,?,?)",
                           (inst, "Anatomia I — Turma A (demonstração)", "TURMA-DEMO22", teacher, stamp)).lastrowid
    conn.execute("INSERT INTO classes (institution_id, name, code, teacher_id, created_at) VALUES (?,?,?,?,?)",
                 (inst, "Anatomia I — Turma B (demonstração)", "TURMA-DEMO33", None, stamp))
    terms = [r["slug"] for r in conn.execute("SELECT slug FROM terms ORDER BY id")]
    structs = [r["slug"] for r in conn.execute("SELECT slug FROM structures ORDER BY id")]
    ids = []
    for i, name in enumerate(NAMES):
        email = "estudante@demo.invalid" if i == 0 else f"estudante{i + 1}@demo.invalid"
        uid = user(name, email, "estudante", turma_a)
        ids.append(uid)
        engagement = 0.3 + 0.7 * rng.random()
        for _ in range(int(40 * engagement)):
            at = now - timedelta(days=rng.random() * 14, hours=rng.random() * 10)
            kind, pool = ("termo", terms) if rng.random() < 0.6 else ("estrutura", structs)
            conn.execute("INSERT INTO events (user_id, kind, ref, at) VALUES (?,?,?,?)", (uid, kind, rng.choice(pool), contas.iso(at)))
    # os resultados de atividades vêm das tentativas nos quizzes reais (_learning)
    _learning(conn, rng, ids, now)
    conn.execute("INSERT INTO feedback (institution_id, kind, message, contact, created_at) VALUES (?,?,?,?,?)",
                 (inst, "sugestao", "Mensagem de demonstração: seria bom ter mais sinais do sistema muscular.", None, stamp))
    conn.execute("INSERT INTO feedback (institution_id, kind, message, status, reply, created_at, answered_at) VALUES (?,?,?,?,?,?,?)",
                 (inst, "duvida", "Mensagem de demonstração: como entro na minha turma?", "respondido",
                  "Use o código da turma na tela de cadastro.", stamp, stamp))
    conn.commit()
    return {"instituicao": inst, "admin": admin, "professor": teacher, "turma": turma_a, "estudantes": ids}


def _learning(conn, rng, student_ids, now):
    """Progresso em videoaulas e tentativas nos quizzes da plataforma (Sprint 4), também FICTÍCIOS.

    Cada pergunta tem uma facilidade própria, assim o painel do professor mostra perguntas que a turma mais erra.
    """
    import json
    lessons = [dict(r) for r in conn.execute("SELECT id, duration_min FROM lessons ORDER BY id")]
    for uid in student_ids:
        for lesson in lessons:
            roll = rng.random()
            if roll < 0.35:
                continue
            at = contas.iso(now - timedelta(days=rng.random() * 10))
            done = at if roll > 0.6 else None
            conn.execute("INSERT INTO lesson_progress (user_id, lesson_id, position_s, completed_at, updated_at) VALUES (?,?,?,?,?)",
                         (uid, lesson["id"], rng.randint(10, 40) if not done else 0, done, at))
    for quiz in conn.execute("SELECT q.id, q.title, s.slug AS theme, q.pass_percent FROM quizzes q JOIN systems s ON s.id = q.system_id ORDER BY q.id").fetchall():
        qids = [r["id"] for r in conn.execute("SELECT id FROM questions WHERE quiz_id = ? ORDER BY position", (quiz["id"],))]
        base = {"esqueletico": 0.9, "muscular": 0.75, "cardiovascular": 0.5}[quiz["theme"]]  # cada tema com uma dificuldade
        ease = {qid: max(0.1, base - 0.1 * (i % 3) - (0.15 if i == len(qids) - 1 else 0)) for i, qid in enumerate(qids)}
        for uid in student_ids:
            if rng.random() < 0.3:
                continue
            for _ in range(rng.randint(1, 2)):
                answers = [{"q": qid, "ok": rng.random() < ease[qid]} for qid in qids]
                score = sum(a["ok"] for a in answers)
                percent = round(100 * score / len(qids))
                at = contas.iso(now - timedelta(days=rng.random() * 9))
                conn.execute("INSERT INTO attempts (user_id, quiz_id, score, max_score, passed, answers, at) VALUES (?,?,?,?,?,?,?)",
                             (uid, quiz["id"], score, len(qids), int(percent >= quiz["pass_percent"]), json.dumps(answers, separators=(",", ":")), at))
                conn.execute("INSERT INTO results (user_id, activity, theme, score, max_score, at) VALUES (?,?,?,?,?,?)",
                             (uid, quiz["title"] + " (demonstração)", quiz["theme"], score, len(qids), at))
